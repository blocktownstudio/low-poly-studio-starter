"""Low Poly Studio: shots.json -> rendered frames.
  blender -b --python kit/build.py -- episodes/<name> [--only 3,4] [--still] [--blend]
Reads episodes/<name>/shots.json (+ timing.json from voice.py, which sets each shot's length from its spoken line),
builds each shot (set, cast, motion, props, camera), renders 360x640 PNGs to episodes/<name>/frames/sNN/0001.png ...
--still renders the middle frame of each shot only (fast look-dev). --blend also saves each shot's scene as
episodes/<name>/blend/sNN.blend, to open in Blender and look around. See course/SHOTS.md for the format.
"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector as V
from bpy_extras.object_utils import world_to_camera_view
import lp, sets, motions, cuts

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
EP = os.path.abspath(argv[0]); ONLY = None; STILL = "--still" in argv; BLEND = "--blend" in argv
if "--only" in argv: ONLY = {int(x) for x in argv[argv.index("--only") + 1].split(",")}
spec = json.load(open(os.path.join(EP, "shots.json"), encoding="utf-8"))
FPS = spec.get("fps", 30); W, H = spec.get("render", [360, 640])
timing = json.load(open(os.path.join(EP, "timing.json"))) if os.path.exists(os.path.join(EP, "timing.json")) else None

# camera presets: target joint, distance (m), height offset from target (m), vertical FOV (deg), for a 1.8 m person;
# distance and height scale with the person's size, so a kid in a close-up fills the frame like an adult does
# lenses follow the reference channel (measured, course/03): wide 65-75 deg, medium 55-65, close-ups 45-60
SHOTS = {
    "extreme": ("head", 0.76, 0.0, 50), "close": ("head", 0.96, 0.02, 55), "medium": ("neck", 1.2, 0.04, 60),
    "full": ("hips", 1.86, 0.3, 66), "wide": ("hips", 3.6, 0.8, 72), "low": ("head", 1.3, -1.25, 82),
    "high": ("hips", 1.92, 3.1, 68), "top": ("hips", 0.4, 5.5, 60), "ots": ("head", 1.18, 0.15, 60),
}
ANGLES = ("eye", "low", "high", "ground")                # "angle" on any person shot: where the camera sits
MOVES = ("static", "push", "pull", "orbit", "rise", "follow", "shake", "drift")


def spot(info, at):
    if isinstance(at, (list, tuple)): return tuple(at[:2])
    return info["spots"].get(at or "center", (0, 0))


def joint_world(J, name):
    return J[name].matrix_world.translation.copy()


def add_prop(p):
    kind = p.get("kind", "box"); mat = lp.tex_mat(p["tex"], tuple(p.get("uv", (1, 1))), p.get("emit", 0.0)) if "tex" in p else lp.col_mat(p.get("color", "#cccccc"), emit=p.get("emit", 0.0))
    at = tuple(p.get("at", (0, 0, 0))) + (0,) * (3 - len(p.get("at", (0, 0, 0)))); rot = tuple(math.radians(a) for a in p.get("rot", (0, 0, 0)))
    if kind == "box": ob = lp.box(p.get("name", "prop"), tuple(p.get("size", (1, 1, 1))), mat, at, rot)
    elif kind == "cyl": ob = lp.cyl(p.get("name", "prop"), p.get("r", 0.3), p.get("h", 1.0), mat, p.get("seg", 8), at, rot, p.get("r2"))
    elif kind == "ball": ob = lp.ico(p.get("name", "prop"), p.get("r", 0.3), mat, p.get("sub", 1), at, tuple(p.get("scale", (1, 1, 1))))
    elif kind == "card": ob = lp.plane(p.get("name", "prop"), p.get("w", 1), p.get("h", 1), mat, at, rot)
    elif kind == "bolt":                                 # lightning: strikes `at` (its tip) at time t, flickers for dur seconds
        mat = lp.col_mat(p.get("color", "#eef3ff"), emit=p.get("emit", 12.0))
        far = "screen" in p                              # a background bolt is bigger and thicker than one striking a spot nearby
        ob = lp.bolt(p.get("name", "bolt"), p.get("h", 14.0 if far else 8.0), mat, at, p.get("r", 0.08 if far else 0.045), p.get("seed", 1),
                     p.get("segs", 14 if far else 9), p.get("branches", 2))
        ob["bolt"] = (p.get("t", 0.3), p.get("dur", 0.4))
        if "screen" in p: ob["screen"] = p["screen"]                   # [x across the frame -1..1, metres from the camera]: placed after the camera
        ld = bpy.data.lights.new("bolt_light", "POINT"); ld.color = (0.85, 0.9, 1.0); ld.shadow_soft_size = 0.5
        lt = bpy.data.objects.new("bolt_light", ld); bpy.context.collection.objects.link(lt)
        lt.location = V(at) + V((0, 0, 2.0)); lt["bolt_light"] = (p.get("t", 0.3), p.get("dur", 0.4), p.get("light", 250.0))
        return ob
    else:
        try: import things_pro
        except ImportError: things_pro = None
        if things_pro is None or kind not in things_pro.KINDS:
            have = "box, cyl, ball, card, bolt" + (", " + ", ".join(things_pro.KINDS) if things_pro else "")
            raise SystemExit(f"prop kind '{kind}' isn't in this kit. Kinds here: {have}" + ("" if things_pro else
                             ". The full Low Poly Studio kit adds trucks, cars, houses, a lookout tower and animals (bear, dog, deer)."))
        ob = things_pro.make(kind, p, at, math.radians(p.get("yaw", 0))); ob["thing"] = True; return ob
    if "spin" in p: ob.rotation_mode = "XYZ"; ob["spin"] = p["spin"]          # deg/s around Z, keyed below
    if "move" in p: ob["move"] = p["move"]                                      # [dx, dy, dz] over the shot
    return ob


FLICKER = (1, 1, 0, 1, 1, 1, 0, 0, 1, 1)               # on/off per frame while a bolt is out: two strokes, like real strikes


def place_bolts(cam):
    """bolts with "screen": stand them in the background where the camera looks at the strike, so the whole bolt is in
    frame wherever the camera is; their light goes just in front of the people, so faces flash too"""
    s = bpy.context.scene; bolts = [o for o in bpy.data.objects if "bolt" in o]; lights = [o for o in bpy.data.objects if "bolt_light" in o]
    for ob, lt in zip(bolts, lights):
        s.frame_set(1 + round(ob["bolt"][0] * FPS)); m = cam.matrix_world; q = m.to_quaternion()
        fwd = q @ V((0, 0, -1)); fwd.z = 0; fwd.normalize(); right = V((fwd.y, -fwd.x, 0))
        if "screen" in ob:
            x, d = ob["screen"]; half = math.tan(cam.data.angle_y / 2) * W / H
            ob.location = m.translation + fwd * d + right * (x * d * half); ob.location.z = 0
        hit = s.ray_cast(bpy.context.evaluated_depsgraph_get(), m.translation, q @ V((0, 0, -1)))   # how far away the subject is
        dist = max(0.6, min(6.0, (hit[1] - m.translation).length)) if hit[0] else 3.0
        lt.location = m.translation + V((0, 0, 0.4)); lt["bolt_light"] = (*lt["bolt_light"][:2], lt["bolt_light"][2] * dist ** 2)


def cutaway(cam, n, keep, actors=()):
    """a wall, door or shelf between the camera and what it looks at is hidden from the camera (it still lights the scene),
    the way a game cuts away the near wall of a room. keep = objects that are never hidden (the people and the props)"""
    s = bpy.context.scene; hidden = set()
    for f in sorted({1, max(1, n // 2), n}):
        s.frame_set(f); m = cam.matrix_world; c0 = m.translation.copy(); d = (m.to_quaternion() @ V((0, 0, -1))).normalized()
        # only what stands in front of the subject: the person, or the point an env/insert camera looks at (its back wall stays)
        reach = (V(cam["look"]) - c0).length if "look" in cam else min([(joint_world(A, "chest") - c0).length for A in actors] or [6.0])
        for off in (V((0, 0, 0)), V((0.25, 0, 0)), V((-0.25, 0, 0))):  # the centre ray and two beside it
            o = c0 + (m.to_quaternion() @ off)
            for _ in range(6):
                hit, loc, nrm, idx, ob, mtx = s.ray_cast(bpy.context.evaluated_depsgraph_get(), o, d, distance=60)
                if not hit or ob.name in keep or (loc - c0).length > 12: break
                if (loc - c0).length > reach - 0.4: break
                if ob.name in hidden or ((loc - c0).length < 6.0 and abs(nrm.z) < 0.5): hidden.add(ob.name); ob.visible_camera = False   # walls, not floors
                else: break
                o = loc + d * 0.01
    return hidden


def key_props(n):
    for ob in list(bpy.data.objects):                    # bolts: hidden, then on/off frames from t, then gone
        if "bolt" not in ob and "bolt_light" not in ob: continue
        t, dur = ob.get("bolt", ob.get("bolt_light"))[:2]; f0 = 1 + round(t * FPS); nf = max(2, round(dur * FPS))
        for f in range(1, n + 1):
            k = f - f0; on = 0 <= k < nf and FLICKER[k % len(FLICKER)]
            if "bolt" in ob:
                ob.hide_render = ob.hide_viewport = not on; ob.keyframe_insert("hide_render", frame=f); ob.keyframe_insert("hide_viewport", frame=f)
            else:
                ob.data.energy = ob["bolt_light"][2] * on; ob.data.keyframe_insert("energy", frame=f)
    for ob in bpy.data.objects:
        if "spin" not in ob and "move" not in ob: continue
        l0 = ob.location.copy(); r0 = ob.rotation_euler.z
        for f in (1, n):
            u = (f - 1) / max(1, n - 1)
            if "spin" in ob: ob.rotation_euler.z = r0 + math.radians(ob["spin"]) * (f - 1) / FPS; ob.keyframe_insert("rotation_euler", frame=f)
            if "move" in ob: ob.location = l0 + V(ob["move"]) * u; ob.keyframe_insert("location", frame=f)
        if ob.animation_data and ob.animation_data.action:
            for fc in motions._fcurves(ob.animation_data.action):
                for kp in fc.keyframe_points: kp.interpolation = "LINEAR"


def bbox_world(ob):
    """min/max corners of an object and everything parented under it"""
    pts = []
    def walk(o):
        if o.type == "MESH" and not o.get("bolt"): pts.extend(o.matrix_world @ V(c) for c in o.bound_box)
        for ch in o.children: walk(ch)
    walk(ob)
    if not pts: p = ob.matrix_world.translation; return p - V((0.2, 0.2, 0.2)), p + V((0.2, 0.2, 0.2))
    return V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))), V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))


def shoot(cam_spec, actors, n, props=()):
    """keys the camera for frames 1..n from a preset relative to the actor's facing at frame 1"""
    s = bpy.context.scene; c = dict(cam_spec); move = c.get("move", "drift"); shot = c.get("shot", "medium")
    cam = lp.camera((0, -3, 1.6), (0, 0, 1.4), c.get("fov", 70)); rnd = __import__("random").Random(c.get("seed", 1))
    if shot == "insert":                                 # a close look at a thing: frame prop number `prop` (or the point `look`)
        s.frame_set(min(n, 1 + round(0.5 * FPS)))
        if "prop" in c:
            if c["prop"] >= len(props): raise SystemExit(f"insert shot: there's no prop number {c['prop']} (this shot has {len(props)})")
            lo, hi = bbox_world(props[c["prop"]]); look = (lo + hi) / 2; size = max((hi - lo).length, 0.15)
        else: look = V(c.get("look", (0, 0, 1))); size = c.get("size", 0.6)
        fov = c.get("fov", 45); hf = 2 * math.atan(math.tan(math.radians(fov) / 2) * W / H)
        d = c.get("dist", size / 0.75 / (2 * math.tan(hf / 2))) * c.get("dist_mul", 1.0); yaw = math.radians(c.get("side", 0)); el = math.radians(c.get("tilt", 22))
        c["at"] = tuple(look + V((math.sin(yaw) * math.cos(el), -math.cos(yaw) * math.cos(el), math.sin(el))) * d); c["look"] = tuple(look)
        c["fov"] = fov; c.setdefault("amount", d * 0.25 if move in ("push", "pull") else 20); shot = "env"
    if shot == "env" or not actors:
        p0 = V(c.get("at", (0, -3, 1.6))); look = V(c.get("look", (0, 0, 1.4)))
        for f in range(1, n + 1):
            u = (f - 1) / max(1, n - 1); u = u * u * (3 - 2 * u); d = (look - p0).normalized(); p = p0.copy()   # eased in and out
            if move == "push": p = p0 + d * c.get("amount", 1.2) * u
            elif move == "pull": p = p0 - d * c.get("amount", 1.2) * u
            elif move == "rise": p = p0 + V((0, 0, c.get("amount", 0.8) * u))
            elif move in ("drift", "static", "follow", "shake"): p = p0 + d.cross(V((0, 0, 1))) * 0.25 * u * (move in ("drift", "follow"))
            elif move == "orbit":
                a = math.radians(c.get("amount", 25) * (u - 0.5)); r = p0 - look; p = look + V((r.x * math.cos(a) - r.y * math.sin(a), r.x * math.sin(a) + r.y * math.cos(a), r.z))
            if move == "shake": p = p + V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.012
            cam.location = p; lp.aim(cam, look, c.get("roll", 0)); cam.data.angle_y = math.radians(c.get("fov", 72)); cam["look"] = tuple(look)
            cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_quaternion", frame=f)
        return cam
    J = actors[c.get("on", 0)]; tj, dist, dh, fov = SHOTS[shot]; fov = c.get("fov", fov); kk = J["_k"]; dist *= kk; dh *= kk
    s.frame_set(1); yaw = J["root"].rotation_euler.z + math.radians(c.get("side", 0))
    s.frame_set(min(n, 1 + round(0.5 * FPS)))                            # aim at the settled pose (cower, scared, sit lean in during the first 0.3-0.4 s)
    fwd = V((math.sin(yaw), -math.cos(yaw), 0))                          # the actor's facing (toward the camera at side 0)
    base_t = joint_world(J, tj)
    if c.get("group") and len(actors) > 1:                               # frame everyone: aim at the middle, back off until all fit
        pts = [joint_world(A, tj) for A in actors]; base_t = sum(pts, V((0, 0, 0))) / len(pts)
        side = V((-fwd.y, fwd.x, 0)); spread = max(p.dot(side) for p in pts) - min(p.dot(side) for p in pts)
        dist = max(dist, (spread + 1.3) / (2 * math.tan(math.radians(fov) / 2) * 9 / 16))
    fit = shot in ("medium", "full", "wide", "high") and not c.get("dist_mul")   # these shots keep the top of the head
    for _try in range(6):                                                # (and, wider than medium, raised hands) in frame
        key_cam(cam, c, actors, J, shot, move, fov, tj, dist, dh, base_t, fwd, rnd, n)
        if not fit: break
        top = 0.0
        for f in range(1, n + 1, 3):
            s.frame_set(f); pts = [J["head"].matrix_world @ V((0, 0, 0.34 * kk))]
            if shot != "medium": pts += [J["hand_L"].matrix_world @ V((0, 0, -0.1 * kk)), J["hand_R"].matrix_world @ V((0, 0, -0.1 * kk))]
            top = max(top, max(world_to_camera_view(s, cam, p).y for p in pts))
        if top <= 0.95: break
        dist *= 1.1
    return cam


def key_cam(cam, c, actors, J, shot, move, fov, tj, dist, dh, base_t, fwd, rnd, n):
    s = bpy.context.scene; rnd.seed(c.get("seed", 1))
    for f in range(1, n + 1):
        u = (f - 1) / max(1, n - 1); s.frame_set(f)
        if move in ("push", "pull", "orbit", "rise"): u = u * u * (3 - 2 * u)   # moves ease in and out, like the reference
        t = joint_world(J, tj) if move == "follow" else base_t.copy()
        if move == "follow": t.z = base_t.z                              # follow sideways/forward, not every bob
        k = {"push": 1.0 - 0.24 * u, "pull": 0.76 + 0.24 * u, "drift": 1.0 - 0.05 * u}.get(move, 1.0) * c.get("dist_mul", 1.0)
        a = math.radians(c.get("amount", 30) * (u - 0.5)) if move == "orbit" else 0.0
        dirv = V((fwd.x * math.cos(a) - fwd.y * math.sin(a), fwd.x * math.sin(a) + fwd.y * math.cos(a), 0))
        if shot == "ots": dirv = -dirv; t = t + dirv * 0.0
        p = t + dirv * dist * k + V((0, 0, dh + (0.35 * u if move == "rise" else 0)))
        if shot == "ots": p += V((-dirv.y, dirv.x, 0)) * 0.28
        look = t.copy()
        if shot == "ots" and len(actors) > 1: look = joint_world(actors[c.get("look_at", 1)], "head")
        if shot == "top": p = t + V((0.001, -0.25, dh * k))                 # push/pull move the overhead camera down/up
        ang = c.get("angle", "eye"); ground = J["root"].matrix_world.translation.z; hd = (p - t).xy.length
        if ang == "low": p.z = ground + 0.45 * J["_k"]                  # under the eyes, looking up: big and heroic, shows the sky
        elif ang == "ground": p.z = ground + 0.12
        elif ang == "high": p.z = t.z + hd * 0.8                         # about 40 degrees down: shows the floor and the set
        if move == "shake": p += V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.012
        cam.location = p; lp.aim(cam, look, c.get("roll", 0)); cam.data.angle_y = math.radians(fov)
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_quaternion", frame=f)


def build_shot(i, sh, n):
    lp.reset(); s = bpy.context.scene; s.render.fps = FPS; s.frame_start, s.frame_end = 1, n
    info = sets.get(sh.get("set", "room"))(**sh.get("set_opts", {}))
    actors = []
    for j, a in enumerate(sh.get("cast", [])):
        x, y = spot(info, a.get("at")); z = a.get("z", 0.0)
        J = lp.person(f"p{j}", a.get("who", "hero"), (x, y, z), a.get("yaw", 0), a.get("expr", "neutral"), a.get("outfit"))
        motions.animate(J, a.get("do", "idle"), n, FPS, **a.get("opt", {})); actors.append(J)
    props = []
    for p in sh.get("props", []):                                        # "on": [person, joint] carries a prop (fire on a head, a stick in a hand)
        ob = add_prop(p)
        if "on" in p:
            j, joint = p["on"]
            if j >= len(actors) or joint not in actors[j]: raise SystemExit(f"prop 'on': no person {j} with a joint '{joint}' (joints: head, chest, hips, hand_L, hand_R)")
            ob.parent = actors[j][joint]; ob.location = V(tuple(p.get("at", (0, 0, 0))) + (0,) * (3 - len(p.get("at", (0, 0, 0)))))
        props.append(ob)
    for ob in props:                                                     # animals and vehicles move before the camera frames them
        if ob.get("thing"): import things_pro; things_pro.animate(ob, n, FPS)
    cam = shoot(sh.get("cam", {}), actors, n, props); place_bolts(cam)
    if info.get("inside"):
        keep = {o.name for o in bpy.data.objects if any(o.name.startswith(f"p{j}_") or o.name == f"p{j}" for j in range(len(actors)))}
        for pr in props:
            stack = [pr]
            while stack: o = stack.pop(); keep.add(o.name); stack.extend(o.children)
        cutaway(cam, n, keep, actors)
    key_props(n); lp.setup_render(W, H, spec.get("samples", 8))
    return actors


def main():
    est = [dict(start=0, dur=max(1.6, len(s.get("line", "").split()) / 3.5 + 0.2)) for s in spec["shots"]]   # no voice yet: a guess
    shots, tims = cuts.expand(spec["shots"], timing["shots"] if timing else est, FPS)   # "cuts": several shots on one line
    out = os.path.join(EP, "frames"); t0 = time.time(); total = 0
    lp.LOOK.update(shadows=bool(spec.get("look", {}).get("shadows", False)))
    if os.path.isdir(os.path.join(EP, "faces")): lp.FACE_DIRS.insert(0, os.path.join(EP, "faces"))   # this episode's own faces win
    pj = os.path.join(EP, "people.json")                                 # this episode's own people (faces: python kit/faces.py --episode)
    if os.path.exists(pj):
        for n, p in json.load(open(pj, encoding="utf-8")).items():
            lp.CAST[n] = dict(face=n, outfit=p.get("outfit", "casual"), hair=p.get("hair"), height=p.get("height", 1.75), head=p.get("head", 0.155), long=p.get("long", False))
    ext = os.path.join(EP, "ext.py")                                     # this episode's own sets / people (see course/06)
    if os.path.exists(ext): exec(compile(open(ext, encoding="utf-8").read(), ext, "exec"), dict(lp=lp, sets=sets, motions=motions, __file__=ext))
    for i, sh in enumerate(shots):
        if ONLY and i not in ONLY: continue
        dur = tims[i]["dur"]
        n = max(2, round(dur * FPS)); build_shot(i, sh, n)
        folder = os.path.join(out, f"s{i:02d}")
        if BLEND:                                                        # keep the scene to open in Blender (to look at or show)
            os.makedirs(os.path.join(EP, "blend"), exist_ok=True)
            sc = bpy.context.scene; sc.frame_set(1)                      # open at the shot's first frame, looking through its camera, in colour
            cm = sc.camera.matrix_world; fwd = cm.to_quaternion() @ V((0, 0, -1)); d = 5.0
            hit = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), cm.translation, fwd)   # orbit pivot: what's in the middle of the shot
            if hit[0]: d = max(1.5, min(15.0, (hit[1] - cm.translation).length))
            for scr in bpy.data.screens:
                for area in scr.areas:
                    if area.type != "VIEW_3D": continue
                    for sp in area.spaces:
                        if sp.type != "VIEW_3D": continue
                        sp.shading.type = "MATERIAL"; sp.overlay.show_overlays = False; r3 = sp.region_3d
                        r3.view_rotation = cm.to_quaternion(); r3.view_distance = d; r3.view_location = cm.translation + fwd * d
                        r3.view_perspective = "CAMERA"; sp.lens = sc.camera.data.lens
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(EP, "blend", f"s{i:02d}.blend"), copy=True, compress=True)
        if STILL:
            bolts = [p.get("t", 0.3) for p in sh.get("props", []) if p.get("kind") == "bolt"]   # a bolt shot: show the strike
            bpy.context.scene.frame_set(min(n, 1 + round(bolts[0] * FPS)) if bolts else n // 2); lp.render_still(os.path.join(EP, "stills", f"s{i:02d}.png"))
        else:
            os.makedirs(folder, exist_ok=True)
            for old in os.listdir(folder): os.remove(os.path.join(folder, old))
            lp.render_frames(1, n, folder); total += n
        print(f"[build] shot {i:02d} {sh.get('set')} {n} frames  t={time.time() - t0:.0f}s", flush=True)
    print(f"[build] done: {'stills' if STILL else str(total) + ' frames'} in {time.time() - t0:.0f}s", flush=True)


main()
