"""Low Poly Studio: Blender helpers (bpy). Runs inside Blender 4.2+ (tested on 5.3): `blender -b --python ...`.
The look (STYLE notes in course/): PS1-era low-poly meshes, FLAT shading, small textures sampled with Closest, bright soft
light with weak/no shadows, wide lens, saturated sky, no DOF, no motion blur, Standard view transform.
Coordinates: Blender native, Z up, metres. A character stands at the origin facing -Y (toward a camera at negative Y).
"""
import bpy, bmesh, math, os, time
from mathutils import Vector, Matrix

V = Vector
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, "assets", "tex"); FACES = os.path.join(ROOT, "assets", "faces")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
    s = bpy.context.scene; s.render.fps = 30
    return s


def srgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ---------------- materials ----------------
_MATS = {}


def _img(path):
    return bpy.data.images.load(path, check_existing=True)


def tex_mat(img, scale=(1, 1), emit=0.0, closest=True, path=None, tint=None, diffuse=1.0):
    """Image-textured material from assets/tex/<img>.png. scale = UV repeat; Closest keeps the texels visible.
    diffuse < 1 dims how much the scene's lights add (used for pictures that already have their light painted in)."""
    key = (img, tuple(scale), emit, path, tint, diffuse)
    if key in _MATS: return _MATS[key]
    m = bpy.data.materials.new(img); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = 0.9; b.inputs["Specular IOR Level"].default_value = 0.1
    ti = nt.nodes.new("ShaderNodeTexImage"); ti.image = _img(path or os.path.join(TEX, img + ".png"))
    ti.interpolation = "Closest" if closest else "Linear"
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale[0], scale[1], 1)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
    col = ti.outputs["Color"]
    if tint:
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1.0
        nt.links.new(col, mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1); col = mx.outputs[2]
    if diffuse != 1.0:
        dm = nt.nodes.new("ShaderNodeMix"); dm.data_type = "RGBA"; dm.blend_type = "MULTIPLY"; dm.inputs["Factor"].default_value = 1.0
        nt.links.new(col, dm.inputs[6]); dm.inputs[7].default_value = (diffuse, diffuse, diffuse, 1); nt.links.new(dm.outputs[2], b.inputs["Base Color"])
    else:
        nt.links.new(col, b.inputs["Base Color"])
    if emit: nt.links.new(col, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = emit
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"]); _MATS[key] = m; return m


def col_mat(rgb, rough=0.85, emit=0.0, metal=0.0, name=None, diffuse=1.0):
    rgb = srgb(rgb) if isinstance(rgb, str) else rgb
    key = ("col", tuple(rgb), rough, emit, metal, diffuse)
    if key in _MATS: return _MATS[key]
    m = bpy.data.materials.new(name or "col"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*(c * diffuse for c in rgb), 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = 0.15
    if emit: b.inputs["Emission Color"].default_value = (*rgb, 1); b.inputs["Emission Strength"].default_value = emit
    _MATS[key] = m; return m


FACE_CLOSEST = os.environ.get("LPS_FACE_LINEAR") is None   # hard texels on faces, like the reference
# Faces carry their own painted light, so the scene's lights must not wash them out: mostly self-lit, a little scene light
# (enough to darken in a dark set and pick up a coloured set's tint). Skin on the head's sides, neck and hands uses the same mix.
FACE_DIFFUSE, FACE_EMIT = 0.32, 0.58


FACE_DIRS = []      # extra face folders searched before assets/faces (build.py adds episodes/<name>/faces)


def face_file(cast, expr):
    for d in FACE_DIRS + [FACES]:
        p = os.path.join(d, cast, expr + ".png")
        if os.path.exists(p): return p
    have = sorted(f[:-4] for d in FACE_DIRS + [FACES] if os.path.isdir(os.path.join(d, cast))
                  for f in os.listdir(os.path.join(d, cast)) if f.endswith(".png"))
    if not have:
        raise SystemExit(f"'{cast}' has no faces in this kit. People here: {', '.join(people())}" + _FULL_NOTE("10 people and a face maker"))
    raise SystemExit(f"'{cast}' has no '{expr}' face in this kit. Faces here: {', '.join(have)}" + _FULL_NOTE("10 faces each"))


def _FULL_NOTE(what):
    return "" if os.path.exists(os.path.join(ROOT, "kit", "faces.py")) else f". The full Low Poly Studio kit has {what}."


def people():
    """the cast names whose faces are actually on disk (the free starter ships fewer than the full kit)"""
    dirs = FACE_DIRS + [FACES]
    return [n for n, c in CAST.items() if any(os.path.exists(os.path.join(d, c["face"], "neutral.png")) for d in dirs)]


def face_mat(cast, expr):
    """the face picture: hard texels, mostly self-lit (its light is painted in), a little scene light on top"""
    return tex_mat(f"face_{cast}_{expr}", closest=FACE_CLOSEST, path=face_file(cast, expr), emit=FACE_EMIT, diffuse=FACE_DIFFUSE)


# ---------------- meshes (flat shaded, box-projected UVs in metres so textures tile at a fixed texel density) ----------------
def _finish(name, bm, mat, loc, rot, uv_m=1.0):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / uv_m, l.vert.co[b] / uv_m)
        f.smooth = False
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    if mat: ob.data.materials.append(mat)
    ob.location = loc; ob.rotation_euler = rot; return ob


def box(name, size, mat, loc=(0, 0, 0), rot=(0, 0, 0), uv_m=1.0, origin="bottom"):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = V((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2] + (size[2] / 2 if origin == "bottom" else 0)))
    return _finish(name, bm, mat, loc, rot, uv_m)


def bolt(name, h, mat, loc=(0, 0, 0), r=0.045, seed=1, segs=9, branches=2):
    """a jagged lightning bolt from h metres up down to loc (its tip): square tubes along a random zigzag, plus short forks"""
    import random; rnd = random.Random(seed); bm = bmesh.new()
    def tube(a, b, w):
        d = (b - a); n = d.normalized(); s = n.cross(V((0, 0, 1)) if abs(n.z) < 0.9 else V((1, 0, 0))).normalized() * w; t = n.cross(s).normalized() * w
        vs = [bm.verts.new(p + o) for p in (a, b) for o in (s + t, s - t, -s - t, -s + t)]
        for i in range(4):
            j = (i + 1) % 4; bm.faces.new((vs[i], vs[j], vs[4 + j], vs[4 + i]))
    step = h / segs; pts = [V((0, 0, h))]
    for i in range(1, segs + 1):
        z = h - i * step; j = 0 if i == segs else step * 0.55
        pts.append(V((rnd.uniform(-j, j), rnd.uniform(-j * 0.5, j * 0.5), z)))
    for a, b in zip(pts, pts[1:]): tube(a, b, r)
    for k in range(branches):                         # forks off the upper half, thinner, angling down and out
        p = pts[rnd.randint(1, max(1, segs // 2))]; side = rnd.choice((-1, 1)); q = p
        for _ in range(3):
            nq = q + V((side * rnd.uniform(0.3, 0.6) * step, rnd.uniform(-0.2, 0.2) * step, -rnd.uniform(0.6, 1.0) * step)); tube(q, nq, r * 0.55); q = nq
    return _finish(name, bm, mat, loc, (0, 0, 0))


def cyl(name, r, h, mat, seg=8, loc=(0, 0, 0), rot=(0, 0, 0), r2=None, uv_m=1.0):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    for v in bm.verts: v.co.z += h / 2
    return _finish(name, bm, mat, loc, rot, uv_m)


def ico(name, r, mat, sub=1, loc=(0, 0, 0), scale=(1, 1, 1), uv_m=1.0):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    for v in bm.verts: v.co = V((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return _finish(name, bm, mat, loc, (0, 0, 0), uv_m)


def plane(name, w, h, mat, loc=(0, 0, 0), rot=(0, 0, 0), full_uv=True):
    """a w x h card in the XZ plane facing -Y (a picture, a sign, a backdrop); full_uv maps the whole image once"""
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    for v in bm.verts: v.co = V((v.co.x * w, 0, v.co.y * h))
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.smooth = False
        for l in f.loops: l[uv].uv = ((l.vert.co.x / w + 0.5), (l.vert.co.z / h + 0.5)) if full_uv else (l.vert.co.x, l.vert.co.z)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob); ob.data.materials.append(mat); ob.location = loc; ob.rotation_euler = rot; return ob


def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(e); e.location = loc
    if parent: e.parent = parent
    return e


def attach(ob, pa):
    ob.parent = pa; return ob


# ---------------- characters: PS1-style low-poly people (~1,100 tris) ----------------
# Realistic proportions, tapered 6-8-sided limbs, a low-poly head whose FRONT carries the face picture (no face rig:
# swap the picture to change the expression). Joints are empties you rotate: root hips chest neck head sh_* el_* hip_* kn_*.
OUTFITS = {
    "hero":      dict(top="jacket", shirt="tee", pants="denim", shoes="shoe", open_top=True),
    "suit":      dict(top="suit", shirt="whitecoat", pants="suit", shoes="shoe", open_top=True),
    "labcoat":   dict(top="whitecoat", shirt="tee", pants="suit", shoes="shoe", open_top=True),
    "casual":    dict(top="hoodie", shirt="hoodie", pants="denim", shoes="shoe", open_top=False),
    "dress":     dict(top="dress", shirt="dress", pants="SKIN", shoes="shoe", open_top=False),          # bare legs under the dress
    "scrubs":    dict(top="scrubs", shirt="scrubs", pants="scrubs", shoes="plastic", open_top=False),
    "hazmat":    dict(top="yellowsuit", shirt="yellowsuit", pants="yellowsuit", shoes="leatherblack", open_top=False),
}
# who: face set, outfit, hair texture (None = bald), height, head size
CAST = {
    "hero":      dict(face="hero", outfit="hero", hair=None, height=1.8, head=0.17),
    "woman":     dict(face="woman", outfit="dress", hair="#5c3a22", height=1.68, head=0.15, long=True),
    "youngman":  dict(face="youngman", outfit="casual", hair="#281c14", height=1.78, head=0.15),
    "scientist": dict(face="scientist", outfit="labcoat", hair="#aaa8a0", height=1.75, head=0.155),
    "oldwoman":  dict(face="oldwoman", outfit="casual", hair="#dcdad6", height=1.6, head=0.15, long=True),
    "kid":       dict(face="kid", outfit="casual", hair="#aa6e32", height=1.25, head=0.16),
    "girl":      dict(face="girl", outfit="dress", hair="#120c09", height=1.58, head=0.15, long=True),
    "darkwoman": dict(face="darkwoman", outfit="dress", hair="#1a1410", height=1.66, head=0.15, long=True),
    "darkman":   dict(face="darkman", outfit="suit", hair="#140e0a", height=1.82, head=0.155),
    "agent":     dict(face="darkman", outfit="suit", hair="#140e0a", height=1.82, head=0.155),
}


CLOTH_UV = 2.5      # cloth textures repeat every 0.4 m: fine PS1 texels, not big checks


def head_mesh(name, fmat, smat, hmat, k, bald, hz, long=False):
    """a rounded box (PS1 game head): 2x2 subdivided cube pushed 35% toward a sphere, a flat-ish front that carries
    the whole face picture, a narrower jaw, a slightly flat crown"""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    W, D, H = 0.112 * k, 0.12 * k, hz * 0.98 * k
    for v in bm.verts:
        c = v.co.copy(); sp = c.normalized() * 1.25; c = c.lerp(sp, 0.35)
        if c.z < -0.2: c.x *= 0.86 + 0.14 * (1 + c.z) ; c.y *= 0.92                  # jaw narrows toward the chin
        if c.z > 0.25: c.x *= 1 - 0.32 * (c.z - 0.25); c.y *= 1 - 0.12 * (c.z - 0.25)     # crown tapers, like old game heads
        if c.y < -0.6: c.y = -0.6 - (c.y + 0.6) * 0.3                               # flatten the face plane
        v.co = V((c.x * W, c.y * D, c.z * H))
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        cz = f.calc_center_median().z; f.smooth = False
        if f.normal.y < -0.55: f.material_index = 0                                 # front -> face picture
        elif not bald and cz > 0.35 * H and f.normal.y > -0.55: f.material_index = 2
        elif long and f.normal.y > -0.3 and cz > -0.75 * H: f.material_index = 2                # long hair: sides and back too
        else: f.material_index = 1
        for l in f.loops:
            p = l.vert.co; l[uv].uv = (p.x / (2.05 * W) + 0.5, p.z / (2.05 * H) + 0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for m in (fmat, smat, hmat): me.materials.append(m)
    return ob


def person(name, who="hero", loc=(0, 0, 0), yaw=0.0, expr="neutral", outfit=None):
    if who not in CAST: raise SystemExit(f"no person called '{who}'. People here: {', '.join(people())}")
    C = CAST[who]; O = OUTFITS[outfit or C["outfit"]]; k = C["height"] / 1.8
    skin = col_mat(_skin_from_face(C["face"]), 0.8, emit=FACE_EMIT, diffuse=FACE_DIFFUSE)
    def cloth(v):                       # a texture name, or "#rrggbb": the pale whitecoat weave dyed that colour
        if v == "SKIN": return skin
        if v.startswith("#"): return tex_mat("whitecoat", (CLOTH_UV, CLOTH_UV), tint=tuple(srgb(v)))
        return tex_mat(v, (CLOTH_UV, CLOTH_UV))
    M = {n: cloth(O[n]) for n in ("top", "shirt", "pants", "shoes")}; hair = col_mat(C["hair"], 0.9) if C["hair"] else skin
    J = {"_who": who, "_k": k}; skirt = O["pants"] == "SKIN"           # a dress: skirt over hips and thighs, bare shins
    root = empty(name, loc); root.rotation_euler = (0, 0, math.radians(yaw)); J["root"] = root
    def piv(n, pa, p): J[n] = empty(f"{name}_{n}", p, pa); return J[n]
    hips = piv("hips", root, (0, 0, 0.95 * k)); chest = piv("chest", hips, (0, 0, 0.16 * k)); neck = piv("neck", chest, (0, 0, 0.40 * k))
    head = piv("head", neck, (0, 0, 0.08 * k))
    attach(cyl(f"{name}_pelvis", (0.2 if skirt else 0.17) * k, 0.24 * k, M["top"] if skirt else M["pants"], 8, (0, 0, -0.14 * k), r2=0.16 * k), hips).scale = (1, 0.78 if skirt else 0.7, 1)
    if skirt:                            # one flared piece from the waist to the knee, so the legs read as a dress, not shorts
        attach(cyl(f"{name}_skirt", 0.25 * k, 0.5 * k, M["top"], 8, (0, 0, -0.6 * k), r2=0.19 * k), hips).scale = (1, 0.85, 1)
    attach(cyl(f"{name}_torso", 0.165 * k, 0.48 * k, M["top"], 8, (0, 0, -0.06 * k), r2=0.195 * k), chest).scale = (1, 0.62, 1)
    if O["open_top"]: attach(box(f"{name}_shirt", (0.2 * k, 0.02 * k, 0.44 * k), M["shirt"], (0, -0.125 * k, -0.04 * k)), chest)
    attach(cyl(f"{name}_shoulders", 0.07 * k, 0.5 * k, M["top"], 6, (-0.25 * k, 0, 0.36 * k), (0, math.radians(90), 0)), chest)
    attach(cyl(f"{name}_neckm", 0.066 * k, 0.17 * k, skin, 6, (0, 0, -0.03 * k)), neck)
    hm = head_mesh(f"{name}_head", face_mat(C["face"], expr), skin, hair, k, C["hair"] is None, C["head"], C.get("long", False)); hm.location = (0, -0.01 * k, 0.12 * k); hm.parent = head
    J["_headmesh"] = hm; J["_face"] = C["face"]
    for s, sx in (("L", 1), ("R", -1)):
        sh = piv("sh_" + s, chest, (sx * 0.24 * k, 0, 0.36 * k))
        attach(cyl(f"{name}_uarm{s}", 0.058 * k, 0.29 * k, M["top"], 8, (0, 0, -0.29 * k), r2=0.065 * k), sh)
        el = piv("el_" + s, sh, (0, 0, -0.29 * k))
        attach(cyl(f"{name}_farm{s}", 0.042 * k, 0.26 * k, M["top"], 8, (0, 0, -0.26 * k), r2=0.055 * k), el)
        attach(box(f"{name}_hand{s}", (0.05 * k, 0.09 * k, 0.15 * k), skin, (0, 0, -0.41 * k)), el)
        attach(box(f"{name}_thumb{s}", (0.03 * k, 0.03 * k, 0.07 * k), skin, (0, -0.05 * k, -0.33 * k), (0.4, 0, 0)), el)
        J["hand_" + s] = piv("hand_" + s, el, (0, 0, -0.4 * k))
        hp = piv("hip_" + s, hips, (sx * 0.095 * k, 0, -0.1 * k))
        attach(cyl(f"{name}_thigh{s}", (0.095 if skirt else 0.065) * k, 0.43 * k, M["top"] if skirt else M["pants"], 8, (0, 0, -0.43 * k), r2=(0.1 if skirt else 0.085) * k), hp)
        kn = piv("kn_" + s, hp, (0, 0, -0.43 * k))
        attach(cyl(f"{name}_shin{s}", 0.05 * k, 0.4 * k, M["pants"], 8, (0, 0, -0.4 * k), r2=0.065 * k), kn)
        attach(box(f"{name}_shoe{s}", (0.1 * k, 0.26 * k, 0.08 * k), M["shoes"], (0, -0.05 * k, -0.44 * k)), kn)
    return J


def _skin_from_face(face):
    """skin for the head's sides/neck/hands = the face picture's own skin (cheeks + forehead), so the head isn't a mask"""
    im = _img(face_file(face, "neutral")); w, h = im.size; px = im.pixels[:]; acc = [0, 0, 0]
    pts = [(0.19, 0.35), (0.81, 0.35), (0.5, 0.58), (0.3, 0.55), (0.7, 0.55)]          # (x, y from the bottom)
    for fx, fy in pts:
        i = (int(fy * h) * w + int(fx * w)) * 4
        for c in range(3): acc[c] += px[i + c] / len(pts)
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in acc)


def _skin(face):
    from_face = {"hero": "#e2b296", "woman": "#eec4aa", "youngman": "#c89670", "scientist": "#e8bea0", "oldwoman": "#ecc8b6", "kid": "#f4ceb2", "darkman": "#78503a"}
    return from_face.get(face, "#e2b296").replace(" ", "")


def set_face(J, expr):
    """swap the face picture (keyframe-free: build one person per shot, or call per frame from a handler)"""
    J["_headmesh"].data.materials[0] = face_mat(J["_face"], expr)


JOINTS = ("hips", "chest", "neck", "head", "sh_L", "sh_R", "el_L", "el_R", "hip_L", "hip_R", "kn_L", "kn_R")


def pose(J, **rots):
    """pose(J, sh_L=(x, y, z) degrees, ...); joints not named are left as they are"""
    for k, r in rots.items(): J[k].rotation_euler = tuple(math.radians(a) for a in r)


def rest(J):
    for k in JOINTS: J[k].rotation_euler = (0, 0, 0)
    J["hips"].location = (0, 0, 0.95 * J["_k"])


def key_person(J, f):
    for k in JOINTS: J[k].keyframe_insert("rotation_euler", frame=f)
    J["hips"].keyframe_insert("location", frame=f)
    J["root"].keyframe_insert("location", frame=f); J["root"].keyframe_insert("rotation_euler", frame=f)


# ---------------- camera / world / light / render ----------------
def camera(loc, target, vfov=62, roll=0.0, name="Cam"):
    s = bpy.context.scene; cd = bpy.data.cameras.new(name); cam = bpy.data.objects.new(name, cd); s.collection.objects.link(cam)
    cd.sensor_fit = "VERTICAL"; cd.angle_y = math.radians(vfov); cd.clip_start = 0.03; cd.clip_end = 3000
    cam.location = loc; aim(cam, target, roll); s.camera = cam; return cam


def aim(cam, target, roll=0.0):
    d = V(target) - cam.location; q = d.to_track_quat("-Z", "Y"); cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = q @ Matrix.Rotation(math.radians(roll), 4, "Z").to_quaternion()


def world(img=None, strength=1.0, flat=None):
    w = bpy.data.worlds.new("W"); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree
    bg = nt.nodes["Background"]; bg.inputs["Strength"].default_value = strength
    if flat is not None: bg.inputs["Color"].default_value = (*(srgb(flat) if isinstance(flat, str) else flat), 1); return w
    env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = _img(os.path.join(TEX, img + ".png")); env.projection = "EQUIRECTANGULAR"
    nt.links.new(env.outputs["Color"], bg.inputs["Color"]); return w


LOOK = dict(shadows=False)          # shots.json "look": {"shadows": true} turns on soft sun shadows (the reference has none)


def sun(energy=3.0, rot=(50, 0, 30), shadow=False, color=(1, 0.97, 0.92)):
    ld = bpy.data.lights.new("Sun", "SUN"); ld.energy = energy; ld.angle = math.radians(10); ld.color = color; ld.use_shadow = shadow or LOOK["shadows"]
    ob = bpy.data.objects.new("Sun", ld); bpy.context.scene.collection.objects.link(ob); ob.rotation_euler = tuple(math.radians(a) for a in rot); return ob


def area(loc, energy, size=4.0, rot=(0, 0, 0), color=(1, 1, 1), shadow=False):
    ld = bpy.data.lights.new("Area", "AREA"); ld.energy = energy; ld.size = size; ld.color = color; ld.use_shadow = shadow
    ob = bpy.data.objects.new("Area", ld); bpy.context.scene.collection.objects.link(ob); ob.location = loc; ob.rotation_euler = tuple(math.radians(a) for a in rot); return ob


def setup_render(w=360, h=640, samples=8):
    s = bpy.context.scene; r = s.render; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.image_settings.file_format = "PNG"; r.film_transparent = False; r.engine = "BLENDER_EEVEE"
    s.eevee.taa_render_samples = samples
    try: s.view_settings.view_transform = "Standard"
    except Exception as e: print("view transform not set:", e)
    for attr in ("use_shadows", "use_raytracing"):
        if hasattr(s.eevee, attr): setattr(s.eevee, attr, attr == "use_shadows")


def render_still(path):
    path = os.path.abspath(path); s = bpy.context.scene; s.render.filepath = path; t = time.time()
    bpy.ops.render.render(write_still=True); return time.time() - t


def render_frames(a, b, folder):
    s = bpy.context.scene; s.frame_start, s.frame_end = a, b; s.render.filepath = os.path.join(os.path.abspath(folder), "")
    t = time.time(); bpy.ops.render.render(animation=True); return time.time() - t
