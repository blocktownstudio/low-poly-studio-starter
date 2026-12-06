# shots.json: the whole Short in one file

Every episode is one folder, `episodes/<name>/`, with one `shots.json`. One shot = one spoken line = one camera setup.
The voice decides each shot's length (its line plus a 0.12 s breath, never under 1.2 s), so cuts land on the words.

```json
{
  "title": "He stayed awake for 11 days",
  "fps": 30, "render": [360, 640], "samples": 8, "lufs": -16, "sfx_db": -11,
  "shots": [
    {"line": "In 1964, a seventeen year old stayed awake for eleven days straight.",
     "set": "room",
     "cast": [{"who": "youngman", "expr": "deadpan", "do": "idle"}],
     "cam": {"shot": "close", "move": "push"}},
    {"line": "But don't try it.", "set": "backdrop", "set_opts": {"color": "bd_red"},
     "cast": [{"who": "hero", "expr": "deadpan", "do": "point"}],
     "cam": {"shot": "close", "move": "push"}, "sfx": ["pop"]}
  ]
}
```

## Top level (all optional except `shots`)

| key | default | what it does |
|---|---|---|
| `title` | none | your label; not shown |
| `fps` | 30 | frame rate |
| `render` | [360, 640] | render size. Keep 360×640: finish.py blows it up ×3 with hard pixels, which is the look |
| `samples` | 8 | EEVEE samples; 8 is plenty at this size |
| `lufs` | -16 | final loudness |
| `sfx_db` | -11 | sound effects level under the voice (keep them soft) |
| `gap` / `min_shot` | 0.12 / 1.2 | breath after each line / shortest shot (s) |
| `scratch_rate` | 215 | speed of the free scratch voice |
| `captions` | see below | caption style overrides |
| `watermark` | none | `{"text": "@yourname", "at": 9.0, "dur": 1.6, "size": 120}`: a quick pop mid-video |
| `out` | short.mp4 | output file name in the episode folder |
| `look` | see below | the colour grade, film grain and shadows |

`captions` keys: `words` (3 per caption), `size` (52), `y` (0.699 = 70% down), `color` ([244,255,12] yellow),
`outline` (3.2), `font` ("Verdana"), `lower` (true = lowercase). Drop a .ttf into `assets/fonts/` to use your own font.

`look` keys: `contrast` (1.15) and `saturation` (0.92) match the measured reference channel and are always on;
`grain` (0 = none; 0.3-0.6 is a subtle film grain, chunky like the pixels) and `shadows` (false; true = the sun and
lamps cast soft shadows, which grounds people and things outdoors). The reference channel uses neither: they are
a style choice. Example: `"look": {"grain": 0.5, "shadows": true}`.

## A shot

| key | what it is |
|---|---|
| `line` | the narration for this shot. Empty = a silent 1.2 s shot (set `min` for longer) |
| `min` | minimum length in seconds |
| `set` | where it happens (list below) |
| `set_opts` | options for that set |
| `cast` | the people in the shot (list) |
| `props` | extra objects (list) |
| `cam` | the camera |
| `sfx` | soft sound effects: `["whoosh"]` or `[{"kind": "thud", "at": 0.4}]` |
| `cuts` | more camera set-ups on the same line (below) |

**Cuts: two or three shots on one line.** One camera for a whole line is how a Short starts to feel slow. Add
`"cuts"` to cut away part-way through the line, without touching the voice:

```json
{"line": "He ran out of a burning lookout tower.", "set": "field", "cast": [...], "props": [...],
 "cam": {"shot": "insert", "prop": 0},
 "cuts": [{"at": 1.5, "cam": {"shot": "full", "angle": "low", "move": "follow"}}]}
```

Each cut starts `at` seconds into the line (leave it out to split the line evenly) and keeps the shot's set, cast
and props; any key it gives (`cam`, `cast`, `props`, `set`, `sfx`...) replaces that key for the cut. Bolts stay in the
part they were written in. Parts shorter than 0.4 s are refused. Frames are numbered by picture shot, so a Short of
14 lines with 10 cuts renders `frames/s00`..`s23`, and `--only` takes those numbers.

### Sets and their spots

`at` on a person can be a spot name or `[x, y]` in metres (y goes away from the default camera).

| set | spots | set_opts |
|---|---|---|
| `room` | center, sofa, door, back | `wall`, `floor` (texture names), `sky` (the window) |
| `street` | center, road, sidewalk | `sky` |
| `backdrop` | center | `color`: bd_blue, bd_red, bd_purple, bd_teal, bd_green, bd_pink |
| `void` | center | black, one light: for dramatic beats |

The full kit adds 12 more: kitchen, bedroom, office, lab, hospital, hallway, classroom, park, field, beach, snow, space.

`backdrop` is the "explainer" world: a plain coloured cyclorama. Use it for the hook, a punchline or any abstract beat.
Skies: `sky`, `skydusk`, `space`, `trippy`. Any texture name in `assets/tex/` works as a sky or a backdrop colour.

### People (`cast`)

```json
{"who": "hero", "at": "sofa", "z": 0.0, "yaw": 30, "expr": "shock", "do": "walk", "opt": {"turn": 90}, "outfit": "suit"}
```

- `who`: `hero` (bald old man), `woman`, `youngman`. The full kit has 10 people (an old woman, a kid, a scientist,
  Black men, women and girls...) and a face maker for anyone else.
- `expr` (the face picture): `neutral`, `smile`, `shock`, `scream`, `sad`, `deadpan` (the full kit adds `laugh`, `scared`,
  `angry`, `pain`)
- `do` (the motion, looped or played through the shot): `idle`, `talk`, `walk`, `point`, `shrug`, `think`, `cower`,
  `scared`, `nod` (the full kit adds 16 more: run, wave, scream, laugh, sit, lie, jump, fall_back, tremble, celebrate...)
- `opt`: `speed_mul` (walk speed), `travel` (false = walk on the spot; don't: see below), `turn` (degrees over the shot)
- `yaw`: degrees; 0 faces the default camera, 90 faces right
- `z`: height off the floor (e.g. 0.5 to lie on a bed)
- `outfit`: `hero`, `suit`, `labcoat`, `casual`, `dress`, `scrubs`, `hazmat`. `youngman` and `hero` both wear red tops by
  default: give one a different outfit when they share a Short

**Walks and runs go somewhere.** A walking or running person moves through the set (3.6 m/s running, 1.35 m/s
walking), so leave room ahead of them and frame them with `"move": "follow"`, which tracks them. `"side": 70-90`
follows from the side, the clearest read of speed. `"travel": false` makes them run on the spot, and that reads as
fake: use it only when the camera is so close that the feet are out of frame.

### Camera (`cam`)

`shot` frames one person (the first, or `"on": 1`). Distances scale with that person's height.
With two or more people, add `"group": true` to aim at the middle of everyone and back off until they all fit;
otherwise only `on` is framed and the others can fall outside the picture.

| shot | framing |
|---|---|
| `extreme` | the face fills the frame |
| `close` | head and chest |
| `medium` | waist up |
| `full` | whole body, head to feet |
| `wide` | the whole person small in the set |
| `low` | from below, looking up (power, threat) |
| `high` | from above (small, helpless) |
| `top` | straight down (`push`/`pull` move it down/up) |
| `ots` | over the shoulder of `on`, looking at `look_at` |
| `insert` | a close look at a thing: `"prop": 2` frames the shot's third prop (or `"look": [x,y,z]`, `"size": 0.6`) |
| `env` | no person: you give `"at": [x,y,z]` (camera) and `"look": [x,y,z]` |

`move`: `static`, `push` (slow push in, the default energy), `pull`, `orbit` (`amount` degrees), `rise`, `follow`, `shake`, `drift`.
On an `env` camera, `follow` works like `drift` (there's nobody to follow).
Also: `side` (degrees around the person), `dist_mul` (further/closer), `fov`, `roll`, `amount`.
`angle` moves any person shot off eye level: `low` (camera at knee height, looking up), `ground` (at the grass),
`high` (from above). An `insert` takes `side` and `tilt` (degrees above the thing, 22; 0-5 looks up at something tall).
Indoors, walls between the camera and the people are hidden for that shot, so a wide shot in a small room still works.

**The mix (check.py measures it).** In the 40 reference Shorts, by screen time: wide shots (`wide`, `full`,
`high`, `top`, `env`) 25-30 %, inserts (a hand, a thing, a sign) about 20 %, off eye level (`low`/`high`/`top`
or any `angle`) about 40 %, face close-ups (`close`, `extreme`) about 10 %. A Short that is mostly `medium` and
`close` reads as "always a frame of his face". check.py warns when wide shots are under 25 %, inserts under
10 %, off-eye under 25 %, face close-ups over 20 % or medium-or-closer over 50 %. Lenses follow the reference too:
about 70° wide, 60° medium, 50-55° close.
Medium, full, wide and high shots back off by themselves until the top of the head (and, wider than medium, raised
hands) stays in frame for the whole shot, push included. Setting `dist_mul` turns that off: you chose the distance.
Every shot should move. A frozen frame for more than half a second reads as dead air, and check.py measures this.

### Props

```json
{"kind": "box", "size": [0.8, 0.06, 0.6], "color": "#2a8a3a", "at": [4.4, 3.0, 2.0]}
{"kind": "cyl", "r": 0.05, "h": 2.4, "tex": "metal", "at": [4.4, 3.0, 0]}
{"kind": "ball", "r": 0.3, "color": "#ffcc00", "emit": 2.0, "at": [0, 0, 1.5], "spin": 90}
{"kind": "card", "w": 1, "h": 0.6, "tex": "sign_exit", "at": [0, 2.9, 2.2]}
```

`kind`: box, cyl (`r`, `h`, `r2` for a cone, `seg`), ball (`r`, `scale`), card (a flat picture, `w`, `h`).
`at` is where a box or cyl **stands** (its bottom), but the **centre** of a ball. A pole 3 m tall from z 2 is `"at": [x, y, 2]`, `"h": 3`.

**Lightning:** `{"kind": "bolt", "screen": [0.5, 9], "t": 0.25}` strikes at 0.25 s into the shot, flickers twice and is gone.
`screen` puts it in the background where the camera looks: x across the frame (-1 left, 1 right) and metres from the
camera, so the whole jagged bolt is in shot whatever the camera does. The screen flashes white with it and the people
light up (`"flash": false` turns the white flash off). Add `"sfx": [{"kind": "thunder", "at": 0.25}]` for the roll.
Options: `h` (height, 14), `r` (thickness, 0.08 at 9 m), `seed` (a different shape), `branches` (forks, 2), `dur` (0.4 s).
Use `at` instead of `screen` to strike an exact spot (`at` is the tip). A shot can also flash with no bolt: `"flash": [1.2]`.
The camera frames people, not props: keep a prop within about half a metre of the person in close and medium shots, or
give it its own `insert` shot.
**Carried props:** `"on": [0, "head"]` sticks the prop to person 0's `head` (also `chest`, `hips`, `hand_L`, `hand_R`)
and `at` becomes the offset from that joint: fire on a head is `{"kind": "ball", "r": 0.11, "scale": [1, 1, 1.5],
"color": "#ff5200", "emit": 2.5, "on": [0, "head"], "at": [0, 0, 0.36]}`; a stick in a hand is a `cyl` with
`"on": [0, "hand_R"], "rot": [90, 0, 0]`.
The full kit adds vehicles, buildings and animals as props: a truck and a car that drive, a house, a lookout
tower, and a bear, a dog and a deer that walk, sniff and rear up. Here, build a stand-in from props, or tell that
beat with a reaction (a face in shock, a `low` shot, a coloured backdrop) instead.
Look: `color` (hex) or `tex` (any name in `assets/tex/`, `uv` to repeat it), `emit` for a glow.
Motion: `spin` (degrees per second around Z), `move` ([dx, dy, dz] over the shot). `rot` is in degrees.

### Sound effects

`whoosh`, `swish`, `thud`, `step`, `pop`, `rumble`, `thunder`. They're synthesized soft and low, and sit 11 dB under the voice.
Use them on a cut or a hit, not on every shot. Two or three per Short is usually right.
