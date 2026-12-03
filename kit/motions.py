"""Low Poly Studio: procedural motion (no GPU, no mocap; runs anywhere Blender runs).
animate(J, do, n, fps, **opt) keys a person for frames 1..n. Angle conventions (character faces -Y):
  sh_* X -90 = arm straight forward, X -180 = arm up; sh_L Y -90 / sh_R Y +90 = arm out to the side
  el_* X negative = forearm bends forward/up; hip_* X -90 = thigh forward (sitting); kn_* X +90 = shin bends back
Moves here: idle, talk, walk, point, shrug, think, cower, scared, nod. The full kit's motions_pro.py adds run, wave,
       scream, fall_back, slip, sit, lie, jump, look_around, facepalm, celebrate, tremble, push, reach, dead, laugh
"""
import math
import lp

S, Cc, R = math.sin, math.cos, math.radians


def _ease(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


def _base(t, k=1.0):
    """always-alive layer: breathing + tiny sway, so no frame is ever frozen"""
    return dict(chest=(1.2 * S(t * 2.1) * k, 0, 0.8 * S(t * 0.7) * k), head=(1.5 * S(t * 1.3 + 1) * k, 0, 2.0 * S(t * 0.5) * k),
                sh_L=(0, -6, 0), sh_R=(0, 6, 0), el_L=(-8, 0, 0), el_R=(-8, 0, 0))


def _gait(P, t, opt, run):
    """walk / run cycle (keys legs, arms, chest into P); returns (dz, forward metres)"""
    f = (2.6 if run else 1.8) * opt.get("speed_mul", 1.0); ph = t * f * 2 * math.pi
    a = 42 if run else 26; P["hip_L"] = (-a * S(ph), 0, 0); P["hip_R"] = (a * S(ph), 0, 0)
    P["kn_L"] = (max(0, (70 if run else 35) * S(ph + 1.4)), 0, 0); P["kn_R"] = (max(0, (70 if run else 35) * S(ph + 1.4 + math.pi)), 0, 0)
    P["sh_L"] = (a * 0.9 * S(ph), -6, 0); P["sh_R"] = (-a * 0.9 * S(ph), 6, 0)
    P["el_L"] = (-(60 if run else 18), 0, 0); P["el_R"] = (-(60 if run else 18), 0, 0)
    P["chest"] = ((12 if run else 3), 0, 4 * S(ph)); dz = -abs(S(ph)) * (0.05 if run else 0.025) + (0.02 if run else 0.0)
    fwd = t * (3.6 if run else 1.35) * opt.get("speed_mul", 1.0)
    return dz, fwd


def _pose_at(do, t, u, opt):
    """returns ({joint: (x,y,z) deg}, hips_dz, forward_metres, root_extra_rot_deg) at time t (s), u = 0..1 through the shot"""
    P = _base(t); dz = 0.0; fwd = 0.0; rx = 0.0
    if do in ("idle", None): pass
    elif do == "talk":
        P["head"] = (4 * S(t * 7) - 3, 0, 4 * S(t * 2.3)); P["el_R"] = (-35 - 15 * S(t * 4), 0, 0); P["sh_R"] = (-20 - 10 * S(t * 4), 8, 0)
    elif do == "walk":
        dz, fwd = _gait(P, t, opt, False)
    elif do == "point":
        e = _ease(t / 0.35); P["sh_R"] = (-88 * e, 10 * (1 - e), 0); P["el_R"] = (-5, 0, 0); P["head"] = (-2, 0, 6)
    elif do == "shrug":
        e = _ease(t / 0.3) * (1 - _ease((t - 1.2) / 0.4)); P["sh_L"] = (-25 * e, -30 * e, 0); P["sh_R"] = (-25 * e, 30 * e, 0)
        P["el_L"] = (-80 * e, 0, -40 * e); P["el_R"] = (-80 * e, 0, 40 * e); P["head"] = (0, 10 * e, 0)
    elif do == "think":
        e = _ease(t / 0.4); P["sh_R"] = (-40 * e, 15 * e, 0); P["el_R"] = (-135 * e, 0, 0); P["head"] = (6 * e, 0, 8 * e + 2 * S(t))
        P["sh_L"] = (-10 * e, -5, 0); P["el_L"] = (-80 * e, 0, 0)
    elif do in ("cower", "scared"):
        e = _ease(t / 0.3); j = 1.5 * S(t * 35)
        P["sh_L"] = (-120 * e, 20 * e, 0); P["sh_R"] = (-120 * e, -20 * e, 0); P["el_L"] = (-120 * e, 0, 0); P["el_R"] = (-120 * e, 0, 0)
        P["chest"] = (25 * e + j, 0, 0); P["head"] = (15 * e, 0, 0)
        if do == "cower": P["hip_L"] = (-55 * e, 0, 0); P["hip_R"] = (-55 * e, 0, 0); P["kn_L"] = (100 * e, 0, 0); P["kn_R"] = (100 * e, 0, 0); dz = -0.35 * e
    elif do == "nod":
        P["head"] = (10 * max(0, S(t * 8)), 0, 0)
    else:
        try: import motions_pro                     # the full kit's extra moves
        except ImportError: motions_pro = None
        got = motions_pro.pose(do, t, u, opt, P) if motions_pro else None
        if got is None:
            raise SystemExit(f"move '{do}' isn't in this kit. Moves here: {', '.join(MOVES)}"
                             + ("" if motions_pro else ". The full Low Poly Studio kit has 25."))
        return got
    return P, dz, fwd, rx


def animate(J, do, n, fps=30, **opt):
    """key the person for frames 1..n. opt: speed_mul, travel (False = walk in place), turn (deg over the shot)"""
    k = J["_k"]; root = J["root"]; x0, y0, z0 = root.location; yaw0 = root.rotation_euler.z
    for f in range(1, n + 1):
        t = (f - 1) / fps; u = (f - 1) / max(1, n - 1)
        P, dz, fwd, rx = _pose_at(do, t, u, opt)
        lp.rest(J); lp.pose(J, **P)
        J["hips"].location = (0, 0, (0.95 + dz) * k)
        yaw = yaw0 + math.radians(opt.get("turn", 0) * u)
        if not opt.get("travel", True): fwd = 0
        lift = 0.12 * k * abs(rx) / 90.0                      # lying bodies rest on their backs, not half in the floor
        root.location = (x0 + fwd * math.sin(yaw), y0 - fwd * math.cos(yaw), z0 + lift)
        root.rotation_euler = (math.radians(rx), 0, yaw)
        lp.key_person(J, f)
    _linear(J)


def _linear(J):
    for ob in [J[k] for k in lp.JOINTS] + [J["root"]]:
        ad = ob.animation_data
        if not ad or not ad.action: continue
        for fc in _fcurves(ad.action):
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"


def _fcurves(action):
    """Blender 4.4+ layered actions keep fcurves in channelbags; older ones on action.fcurves"""
    if hasattr(action, "fcurves") and action.fcurves is not None:
        try: return list(action.fcurves)
        except Exception: pass
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []): out += list(bag.fcurves)
    return out


MOVES = ("idle", "talk", "walk", "point", "shrug", "think", "cower", "scared", "nod")
try:
    import motions_pro
    MOVES += motions_pro.MOVES
except ImportError:
    pass
