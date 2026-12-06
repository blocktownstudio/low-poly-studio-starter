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


# ---------------- set dressing: the small stuff that makes a place look lived-in ----------------
def _clear(x, y, keep):                                  # stay off the spots where people stand
    return all((x - a) ** 2 + (y - b) ** 2 > 1.4 ** 2 for a, b in keep)


def scatter_outdoor(seed, area, keep=((0, 0),), n=60, flowers=True, rocks=True):
    """grass tufts, rocks, bushes and flowers over the ground; area = (x0, x1, y0, y1)"""
    r = random.Random(seed); x0, x1, y0, y1 = area; tuft = T("darkgrass", (2, 2)); rock = T("rock", (2, 2)); bush = T("leaves", (2, 2))
    fl = [C(c) for c in ("#f0e040", "#ffffff", "#e05050", "#c070e0")]
    for i in range(n):
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        if not _clear(x, y, keep): continue
        k = r.random()
        if k < 0.5: cyl("tuft", r.uniform(0.08, 0.16), r.uniform(0.15, 0.32), tuft, 5, (x, y, 0), (0, 0, r.uniform(0, 6)), 0.01)
        elif k < 0.68 and rocks: ico("rock", r.uniform(0.12, 0.4), rock, 0, (x, y, 0.02), (1, r.uniform(0.8, 1.3), r.uniform(0.4, 0.7)))
        elif k < 0.86: ico("bush", r.uniform(0.35, 0.7), bush, 1, (x, y, 0.2), (1.2, 1, 0.8))
        elif flowers:
            for j in range(4): ico("flower", 0.05, fl[(i + j) % 4], 0, (x + r.uniform(-0.25, 0.25), y + r.uniform(-0.25, 0.25), 0.12))


def hills(seed, y=70, col="#5f8a4a", n=7, spread=120):
    """a soft line of far hills on the horizon, so the sky never meets a flat edge"""
    r = random.Random(seed)
    for i in range(n):
        ico("hill", r.uniform(14, 26), C(col, 0.95), 1, (-spread / 2 + i * spread / (n - 1) + r.uniform(-6, 6), y + r.uniform(-8, 8), -8), (1.6, 1, r.uniform(0.6, 0.9)))


def pole_line(x, y0, y1, step=12):
    """wooden power poles with sagging wires along y"""
    w = C("#1a1a1a"); y = y0
    while y <= y1:
        cyl("pole", 0.11, 7.5, T("bark", (1, 3)), 6, (x, y, 0), r2=0.08); box("crossarm", (1.4, 0.1, 0.1), T("darkwood"), (x, y, 7.0)); y += step
    for dx in (-0.6, 0.6): box("wire", (0.02, y1 - y0, 0.02), w, (x + dx, (y0 + y1) / 2, 7.05))


def lamp_post(x, y):
    cyl("post", 0.06, 4.2, C("#2a2e33", 0.4, metal=0.5), 6, (x, y, 0)); box("lamp_arm", (0.08, 0.7, 0.08), C("#2a2e33"), (x, y + 0.3, 4.15))
    box("lamp_head", (0.25, 0.4, 0.12), C("#fff4c8", emit=1.5), (x, y + 0.6, 4.05))


def bin_(x, y): cyl("bin", 0.25, 0.85, C("#2f5a3a", 0.6), 8, (x, y, 0)); cyl("bin_lid", 0.27, 0.06, C("#244a2e"), 8, (x, y, 0.85))


def hydrant(x, y): cyl("hydrant", 0.13, 0.6, C("#d02a22", 0.5), 8, (x, y, 0)); ico("hyd_top", 0.14, C("#d02a22"), 1, (x, y, 0.62), (1, 1, 0.7))


def sign_post(x, y, col="#2a8a3a", rot=0):
    cyl("sign_pole", 0.04, 2.6, C("#9aa0a6", 0.3, metal=0.6), 6, (x, y, 0)); box("sign", (0.9, 0.05, 0.45), C(col, 0.5), (x, y, 2.3), (0, 0, math.radians(rot)))


def shelf(x, y, rot=0, w=1.4, h=1.8, seed=1):
    """a bookshelf full of books and boxes, against a wall (rot turns it)"""
    r = random.Random(seed); a = math.radians(rot); ca, sa = math.cos(a), math.sin(a); wood = T("darkwood")
    P = lambda dx, dy: (x + dx * ca - dy * sa, y + dx * sa + dy * ca)
    box("shelf_side", (0.04, 0.32, h), wood, (*P(-w / 2, 0), 0), (0, 0, a)); box("shelf_side", (0.04, 0.32, h), wood, (*P(w / 2, 0), 0), (0, 0, a))
    cols = ["#8a2a22", "#2a4a8a", "#d8c890", "#2a6a3a", "#6a3a7a", "#c86a22", "#202020", "#e8e0d0"]
    for k in range(4):
        z = 0.05 + k * h / 4; box("shelf_board", (w, 0.32, 0.03), wood, (*P(0, 0), z), (0, 0, a)); bx = -w / 2 + 0.06
        while bx < w / 2 - 0.12:
            bw = r.uniform(0.04, 0.09); bh = r.uniform(0.2, h / 4 - 0.08)
            if r.random() < 0.12: bw = 0.25; box("box", (bw, 0.26, 0.18), T("plastic"), (*P(bx + bw / 2, 0), z + 0.03), (0, 0, a))
            else: box("book", (bw, 0.24, bh), C(r.choice(cols), 0.8), (*P(bx + bw / 2, 0), z + 0.03), (0, 0, a + math.radians(r.uniform(-4, 4))))
            bx += bw + 0.01


def frame_pic(x, y, z, w=0.6, h=0.45, rot=0, seed=1):
    """a framed picture on a wall: a little landscape in blocks of colour"""
    r = random.Random(seed); a = (0, 0, math.radians(rot))
    box("pic_frame", (w + 0.08, 0.03, h + 0.08), T("darkwood"), (x, y, z - 0.04), a)
    sky, ground = r.choice([("#8ab8e8", "#5a8a3a"), ("#e8a070", "#3a5a6a"), ("#d0d8e0", "#8a7a5a")])
    plane("pic_sky", w, h * 0.55, C(sky), (x, y - 0.02, z + h * 0.725), a)
    plane("pic_ground", w, h * 0.45, C(ground), (x, y - 0.02, z + h * 0.225), a)


def rug(x, y, w=2.4, d=1.6, col="#8a3a2a"):
    box("rug", (w, d, 0.015), C(col, 0.95), (x, y, 0.0)); box("rug_band", (w - 0.3, d - 0.3, 0.017), C("#d8c090", 0.95), (x, y, 0.0))
    box("rug_mid", (w - 0.5, d - 0.5, 0.019), C(col, 0.95), (x, y, 0.0))


def clock(x, y, z, rot=0):
    a = (math.radians(90), 0, math.radians(rot)); cyl("clock", 0.2, 0.04, C("#f4f0e8"), 12, (x, y, z), a)
    box("hand_h", (0.02, 0.01, 0.12), C("#101010"), (x, y - 0.03, z), (0, 0, math.radians(rot))); box("hand_m", (0.012, 0.01, 0.17), C("#101010"), (x, y - 0.035, z), (0, math.radians(70), math.radians(rot)))


def boxes(x, y, seed=1, n=3):
    r = random.Random(seed); z = 0
    for i in range(n):
        s = r.uniform(0.35, 0.55); box("cardboard", (s, s * 0.9, s * 0.7), C("#b08a58", 0.9), (x + r.uniform(-0.06, 0.06), y, z), (0, 0, r.uniform(-0.3, 0.3))); z += s * 0.7


# ---------------- sets ----------------
def room(wall="wallpaper", floor="carpet", **o):
    _room_shell(7, 7, 2.8, floor, wall, wall_uv=1.2, floor_uv=1.5)
    box("sofa", (2.1, 0.85, 0.42), T("leatherblack", (2, 2)), (0.6, 2.7, 0)); box("sofa_back", (2.1, 0.22, 0.85), T("leatherblack", (2, 2)), (0.6, 3.15, 0))
    box("tv_stand", (1.4, 0.45, 0.5), T("darkwood"), (-1.8, 3.2, 0)); box("tv", (1.1, 0.08, 0.65), C("#101014", 0.2), (-1.8, 3.25, 0.5))
    box("table", (1.0, 0.55, 0.4), T("wood"), (0.6, 1.6, 0)); plant(-3.0, 3.0); plant(3.0, -1.0, 0.8)
    door(3.44, 0.5, 90); window(-1.0, 3.43, sky=o.get("sky", "sky")); lamp(0, 0.5, 2.8)
    shelf(-3.3, 1.2, 90, seed=2); shelf(-3.3, -1.3, 90, 1.2, 1.6, seed=5); frame_pic(1.2, 3.43, 1.5, seed=1); frame_pic(2.4, 3.43, 1.7, 0.4, 0.5, seed=4)
    rug(0.6, 1.3); clock(3.42, -1.6, 2.0, 90); boxes(2.9, 2.9, 3); frame_pic(-3.42, 0.0, 1.6, 0.5, 0.4, 90, 6)
    box("mug", (0.08, 0.08, 0.1), C("#e8e0d0"), (0.4, 1.5, 0.4)); box("book", (0.25, 0.18, 0.04), C("#2a4a8a"), (0.8, 1.7, 0.4))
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
    car(-2.0, 10, 0); car(2.0, 24, 180, "#2a5ab0"); car(-2.0, 38, 0, "#d8d8d0"); car(2.0, -5, 180, "#3a3a3a")
    for sx in (-1, 1):
        for k in range(7): lamp_post(sx * 4.4, -4 + k * 12)
        for k in range(5): tree(sx * 4.9, 2 + k * 14, 0.6)
    bin_(4.6, 1.5); hydrant(4.5, 5.5); sign_post(4.5, -2.5, rot=90); bin_(-4.6, 8); sign_post(-4.5, 14, "#d03030", 90); hydrant(-4.5, 20)
    for k in range(8): box("crack", (0.03, 0.8, 0.003), C("#4a4a4a"), (5.5 + (k % 3) * 0.8 - 0.8, 1 + k * 3.3, 0.081), (0, 0, 0.3 * (k % 2)))
    _light_out(o.get("sky", "sky")); return dict(spots={"center": (5.0, 0), "road": (0, 2), "sidewalk": (5.2, 3)}, inside=False)


def backdrop(color="bd_blue", **o):
    """the 'explainer' world: a curved colour cyclorama (no horizon) with soft tiles; swap color per beat"""
    m = T(color, (6, 6), emit=0.35)
    cyl("cyc", 30, 40, m, 24, (0, 0, -10)); box("cyc_floor", (80, 80, 0.1), m, (0, 0, -0.1))
    r = random.Random(sum(map(ord, color))); mm = T(color, (2, 2), emit=0.55)          # floating shapes, so it isn't one flat colour
    for i in range(22):
        a = r.uniform(-1.2, 1.2) + math.pi / 2; d = r.uniform(5, 14)
        ico("blob", r.uniform(0.3, 1.1), mm, 1, (math.cos(a) * d, math.sin(a) * d, r.uniform(0.3, 5)), (1, 1, 1))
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
