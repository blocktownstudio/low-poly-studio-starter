"""Low Poly Studio: places. Each set builds its geometry + light and returns named spots (x, y) where actors can stand.
Actors stand near the origin facing -Y; the camera usually sits on the -Y side. Every set is bright and soft-lit:
no cast shadows (the reference look), a coloured world, wide-lens friendly (things on all sides).
Call SETS[name](**opts). Here: room, street, backdrop (a flat colour 'explainer' world; opts color=bd_blue|bd_red|...),
void (black). The full kit adds 12 more in sets_pro.py (kitchen, bedroom, office, lab, hospital, hallway, classroom,
park, field, beach, snow, space), picked up automatically when that file is present.
"""
import math, random
import lp
from lp import box, cyl, ico, plane, tex_mat as T, col_mat as C


def _light_in(energy=1.0, tint=(1, 0.98, 0.94), world="#d9dfe6"):
    lp.world(flat=world, strength=0.55 * energy)
    lp.sun(2.2 * energy, (55, 0, 30), color=tint)
    lp.area((0, -4, 2.8), 260 * energy, 6, (75, 0, 0))


def _light_out(sky="sky", energy=1.0):
    lp.world(img=sky, strength=0.9 * energy)
    lp.sun(3.2 * energy, (50, 0, 35))


def _room_shell(w, d, h, floor, wall, ceil="ceiling", wall_uv=1.0, floor_uv=1.0, back_wall=None):
    box("floor", (w, d, 0.1), T(floor, (floor_uv, floor_uv)), (0, 0, -0.1))
    box("ceil", (w, d, 0.1), T(ceil), (0, 0, h))
    bw = T(back_wall or wall, (wall_uv, wall_uv)); sw = T(wall, (wall_uv, wall_uv))
    box("wall_back", (w, 0.1, h), bw, (0, d / 2, 0)); box("wall_front", (w, 0.1, h), sw, (0, -d / 2, 0))
    box("wall_L", (0.1, d, h), sw, (-w / 2, 0, 0)); box("wall_R", (0.1, d, h), sw, (w / 2, 0, 0))
    box("skirting", (w, 0.04, 0.1), T("whitewall"), (0, d / 2 - 0.07, 0))


def door(x, y, rot=0, col="whitewall"):
    d = box("door", (0.9, 0.06, 2.05), T(col), (x, y, 0), (0, 0, math.radians(rot)))
    box("door_frame", (1.04, 0.04, 2.12), T("darkwood"), (x, y + 0.02, 0), (0, 0, math.radians(rot)))
    cyl("knob", 0.03, 0.05, C("#c8b060", 0.3, metal=0.8), 6, (x + 0.33, y - 0.06, 1.0), (math.radians(90), 0, 0))
    return d


def window(x, y, z=0.9, w=1.2, h=1.2, sky="sky"):
    plane("win_view", w, h, T(sky, emit=1.0), (x, y - 0.02, z + h / 2))
    box("win_frame_t", (w + 0.1, 0.08, 0.06), T("whitewall"), (x, y - 0.04, z + h)); box("win_frame_b", (w + 0.1, 0.12, 0.06), T("whitewall"), (x, y - 0.06, z - 0.06))
    box("win_mid", (0.05, 0.06, h), T("whitewall"), (x, y - 0.04, z))


def plant(x, y, s=1.0):
    cyl("pot", 0.16 * s, 0.3 * s, C("#d06a3a"), 8, (x, y, 0), r2=0.2 * s)
    for i in range(5):
        a = i * 1.3; ob = ico(f"leaf{i}", 0.17 * s, T("leaves"), 0, (x + math.cos(a) * 0.12 * s, y + math.sin(a) * 0.12 * s, (0.45 + 0.12 * i) * s), (1, 1, 1.6))


def lamp(x, y, z):
    cyl("lamp_cord", 0.01, 0.4, C("#202020"), 4, (x, y, z - 0.4)); ico("bulb", 0.07, C("#fff6d0", emit=4.0), 1, (x, y, z - 0.45))


def tree(x, y, s=1.0, kind="leaves"):
    cyl("trunk", 0.18 * s, 2.2 * s, T("bark", (2, 2)), 6, (x, y, 0), r2=0.12 * s)
    if kind == "pine":
        for i in range(3): cyl("pine", (1.3 - 0.35 * i) * s, 1.4 * s, T("pine", (2, 2)), 7, (x, y, (1.4 + 0.8 * i) * s), r2=0.02)
    else:
        ico("crown", 1.3 * s, T("leaves", (2, 2)), 1, (x, y, 3.0 * s), (1, 1, 0.85))


def car(x, y, rot=0, col="#b02a22"):
    r = (0, 0, math.radians(rot)); m = C(col, 0.4)
    box("car_body", (1.8, 4.2, 0.75), m, (x, y, 0.3), r); box("car_top", (1.6, 2.2, 0.6), m, (x, y + 0.2, 1.05), r)
    box("car_glass", (1.62, 2.0, 0.45), C("#203040", 0.1), (x, y + 0.2, 1.12), r)
    for dx in (-0.85, 0.85):
        for dy in (-1.3, 1.3):
            p = (x + dx * math.cos(r[2]) - dy * math.sin(r[2]), y + dx * math.sin(r[2]) + dy * math.cos(r[2]), 0)
            cyl("wheel", 0.34, 0.24, C("#141414"), 8, (p[0] - 0.12, p[1], 0.34), (0, math.radians(90), 0))


def building(x, y, w, d, h, tex, rot=0, windows=True):
    r = (0, 0, math.radians(rot)); box("bldg", (w, d, h), T(tex, (1.5, 1.5)), (x, y, 0), r)
    if windows:
        for i in range(int(w // 2.2)):
            for j in range(1, int(h // 3.2)):
                wx = -w / 2 + 1.1 + i * 2.2
                px = x + wx * math.cos(r[2]); py = y + wx * math.sin(r[2]) - (d / 2 + 0.02) * math.cos(r[2])
                plane("bwin", 1.0, 1.4, C("#3a4a60", 0.1, emit=0.2), (px, py, j * 3.2), (0, 0, r[2]))


# ---------------- sets ----------------
def room(wall="wallpaper", floor="carpet", **o):
    _room_shell(7, 7, 2.8, floor, wall, wall_uv=1.2, floor_uv=1.5)
    box("sofa", (2.1, 0.85, 0.42), T("leatherblack", (2, 2)), (0.6, 2.7, 0)); box("sofa_back", (2.1, 0.22, 0.85), T("leatherblack", (2, 2)), (0.6, 3.15, 0))
    box("tv_stand", (1.4, 0.45, 0.5), T("darkwood"), (-1.8, 3.2, 0)); box("tv", (1.1, 0.08, 0.65), C("#101014", 0.2), (-1.8, 3.25, 0.5))
    box("table", (1.0, 0.55, 0.4), T("wood"), (0.6, 1.6, 0)); plant(-3.0, 3.0); plant(3.0, -1.0, 0.8)
    door(3.44, 0.5, 90); window(-1.0, 3.43, sky=o.get("sky", "sky")); lamp(0, 0.5, 2.8)
    _light_in(); return dict(spots={"center": (0, 0), "sofa": (0.6, 2.4), "door": (3.0, 0.5), "back": (0, 2.6)}, inside=True)


def street(**o):
    box("road", (8, 120, 0.1), T("asphalt", (1, 1)), (0, 30, -0.1))
    for sx in (-1, 1):
        box("sidewalk", (3, 120, 0.18), T("concrete", (1, 1)), (sx * 5.5, 30, -0.1)); box("curb", (0.2, 120, 0.2), T("concrete"), (sx * 4.0, 30, -0.1))
        rnd = random.Random(7 + sx); y = -6
        while y < 90:
            w = rnd.uniform(6, 10); h = rnd.uniform(7, 16)
            building(sx * (7 + 3), y + w / 2, w, 6, h, rnd.choice(["brick", "brickgrey", "siding"]), 90 * -sx); y += w + 0.3
    for i in range(6): plane("lane", 0.2, 2.0, C("#f0e8c0", emit=0.2), (0, i * 7, 0.005), (math.radians(-90), 0, 0))
    car(-2.0, 10, 0); car(2.0, 24, 180, "#2a5ab0")
    _light_out(o.get("sky", "sky")); return dict(spots={"center": (5.0, 0), "road": (0, 2), "sidewalk": (5.2, 3)}, inside=False)


def backdrop(color="bd_blue", **o):
    """the 'explainer' world: a curved colour cyclorama (no horizon) with soft tiles; swap color per beat"""
    m = T(color, (6, 6), emit=0.35)
    cyl("cyc", 30, 40, m, 24, (0, 0, -10)); box("cyc_floor", (80, 80, 0.1), m, (0, 0, -0.1))
    lp.world(flat="#ffffff", strength=0.7); lp.sun(2.0, (50, 0, 30)); lp.area((0, -4, 3), 300, 6, (70, 0, 0))
    return dict(spots={"center": (0, 0)}, inside=True)


def void(**o):
    lp.world(flat="#000000", strength=0.0); lp.area((0, -2, 3), 400, 2, (50, 0, 0))
    return dict(spots={"center": (0, 0)}, inside=True)


SETS = dict(room=room, street=street, backdrop=backdrop, void=void)
try:                                     # the full kit's extra sets
    import sets_pro
    SETS.update(sets_pro.SETS)
except ImportError:
    pass


def get(name):
    if name not in SETS:
        raise SystemExit(f"set '{name}' isn't in this kit. Sets here: {', '.join(sorted(SETS))}"
                         + ("" if "classroom" in SETS else ". The full Low Poly Studio kit has 16."))
    return SETS[name]
