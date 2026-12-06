"""Low Poly Studio: more than one shot on one spoken line.
A shot in shots.json may carry "cuts": [{...}, {...}]. Each cut is a new camera set-up that starts part-way through the
line: it keeps the shot's set, cast and props unless it gives its own, and anything it does give replaces that key
(e.g. {"at": 1.4, "cam": {"shot": "insert", "prop": 0}}). "at" = seconds after the line starts (default: the line is
split evenly). Bolts, sfx and flashes stay in the part where they were written. The voice, captions and sound
always follow the spoken lines; only the picture is cut. build.py, finish.py and check.py all read the shots through
expand(), so frames/s00, s01 ... are picture shots, in order.
"""
import copy

KEEP_OUT = ("line", "cuts", "sfx", "flash", "at")


def expand(shots, timing_shots, fps=30):
    """-> (picture shots, their timing [{start, dur, line}]); each part's length is a whole number of frames and the
    parts of a line add up to exactly the line's frames, so sound and picture stay in step"""
    out, tim = [], []
    for i, sh in enumerate(shots):
        t = timing_shots[i]; cuts = sh.get("cuts") or []
        total = max(2, round(t["dur"] * fps))
        if not cuts:
            out.append(sh); tim.append(dict(start=t["start"], dur=t["dur"], line=i)); continue
        n = len(cuts) + 1
        marks = [0] + [round((c["at"] if "at" in c else t["dur"] * (k + 1) / n) * fps) for k, c in enumerate(cuts)] + [total]
        if any(b - a < 12 for a, b in zip(marks, marks[1:])):
            raise SystemExit(f"shot {i}: its cuts leave a part shorter than 0.4 s (line is {t['dur']:.2f}s; cuts at "
                             f"{[round(m / fps, 2) for m in marks[1:-1]]}). Move the \"at\" times apart or drop a cut.")
        base = {k: v for k, v in sh.items() if k != "cuts"}
        parts = [base]
        for c in cuts:
            p = {k: copy.deepcopy(v) for k, v in base.items() if k not in KEEP_OUT}
            if "props" not in c: p["props"] = [q for q in p.get("props", []) if q.get("kind") != "bolt"]
            p.update({k: copy.deepcopy(v) for k, v in c.items() if k != "at"})
            parts.append(p)
        for k, p in enumerate(parts):
            out.append(p); tim.append(dict(start=round(t["start"] + marks[k] / fps, 3), dur=(marks[k + 1] - marks[k]) / fps, line=i))
    return out, tim
