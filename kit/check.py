"""Low Poly Studio: measure a finished Short against the style targets (taken from the top low-poly Shorts).
  python kit/check.py episodes/<name>
Prints PASS/WARN/FAIL per check and writes episodes/<name>/check.json.
"""
import sys, os, json, re, subprocess, statistics

EP = os.path.abspath(sys.argv[1]); spec = json.load(open(os.path.join(EP, "shots.json"), encoding="utf-8"))
T = json.load(open(os.path.join(EP, "timing.json"))); out = os.path.join(EP, spec.get("out", "short.mp4"))
TARGET = dict(length=(24, 44), shot_median=(1.4, 3.2), cuts_per_10s=(3.0, 6.0), wps=(3.0, 4.2), lufs=(-18, -14.5),
              max_shot=6.0, captions_words=(1, 3), size=(1080, 1920), still_frac_max=0.4)


def probe():
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height:format=duration", "-of", "json", out], capture_output=True, text=True)
    j = json.loads(r.stdout); v = [s for s in j["streams"] if "width" in s][0]; return float(j["format"]["duration"]), (v["width"], v["height"])


def lufs():
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1])


def frozen_share():
    """share of the runtime where the picture doesn't change (freezedetect, 0.5 s+) - every shot should keep moving"""
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-vf", "freezedetect=n=0.0008:d=0.5", "-map", "0:v", "-f", "null", "-"], capture_output=True, text=True).stderr
    return sum(float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", e))


def main():
    dur, size = probe(); durs = [s["dur"] for s in T["shots"]]; words = len(T["words"]); speech = sum(s["speech"] for s in T["shots"])
    ass = open(os.path.join(EP, "work", "captions.ass"), encoding="utf-8").read(); caps = ass.count("Dialogue: 0,")
    sec = lambda t: (lambda h, mm, x: int(h) * 3600 + int(mm) * 60 + float(x))(*t.split(":"))
    iv = [(sec(l.split(",")[1]), sec(l.split(",")[2])) for l in ass.splitlines() if l.startswith("Dialogue: 0,")]
    overlaps = sum(1 for (a, b), (c, d) in zip(iv, iv[1:]) if b > c + 0.001)
    m = dict(length=dur, shot_median=statistics.median(durs), cuts_per_10s=(len(durs) - 1) / dur * 10, wps=words / dur, lufs=lufs(),
             max_shot=max(durs), size=size, frozen_s=frozen_share(), captions=caps, words=words)
    res = []
    def chk(name, ok, warn_only=False, note=""): res.append((name, "PASS" if ok else ("WARN" if warn_only else "FAIL"), note))
    lo, hi = TARGET["length"]; chk("length", lo <= dur <= hi, True, f"{dur:.1f}s (top Shorts {lo}-{hi}s)")
    lo, hi = TARGET["shot_median"]; chk("shot length", lo <= m["shot_median"] <= hi, False, f"median {m['shot_median']:.2f}s, longest {m['max_shot']:.1f}s")
    chk("no long shot", m["max_shot"] <= TARGET["max_shot"], True, f"longest {m['max_shot']:.1f}s")
    lo, hi = TARGET["cuts_per_10s"]; chk("cut rate", lo <= m["cuts_per_10s"] <= hi, True, f"{m['cuts_per_10s']:.1f} per 10 s (reference 4.1)")
    lo, hi = TARGET["wps"]; chk("talk speed", lo <= m["wps"] <= hi, True, f"{m['wps']:.1f} words/s (reference 3.5)")
    lo, hi = TARGET["lufs"]; chk("loudness", lo <= m["lufs"] <= hi, False, f"{m['lufs']:.1f} LUFS (reference -15 to -18)")
    chk("size", tuple(size) == TARGET["size"], False, f"{size[0]}x{size[1]}")
    chk("always moving", m["frozen_s"] <= TARGET["still_frac_max"] * dur, True, f"{m['frozen_s']:.1f}s frozen")
    chk("captions", caps >= words / 3 - 1 and not overlaps, False, f"{caps} captions for {words} words" + (f", {overlaps} OVERLAP" if overlaps else ""))
    for n, s, note in res: print(f"  {s:4}  {n:14} {note}")
    json.dump(dict(measured=m, results=res), open(os.path.join(EP, "check.json"), "w"), indent=1, default=str)
    bad = [r for r in res if r[1] == "FAIL"]; print(f"[check] {len(res) - len(bad)}/{len(res)} passed or warned, {len(bad)} failed"); sys.exit(1 if bad else 0)


main()
