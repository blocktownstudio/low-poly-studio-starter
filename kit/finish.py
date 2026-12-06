"""Low Poly Studio: frames + voice -> the finished Short (1080x1920 MP4).
  python kit/finish.py episodes/<name>
1. each shot's 360x640 frames, upscaled x3 nearest-neighbour (the crunchy PS1 texels)
2. captions burned in AFTER the upscale (crisp): 3 words, lowercase, yellow with a black outline, ~70% down the frame
3. the voice placed at each shot's start, soft synthesized SFX ~11 dB under it, loudness normalized (-16 LUFS)
Optional watermark pop (shots.json "watermark": {"text": "...", "at": 9.0}).
"""
import sys, os, json, subprocess, re, math, wave, struct, random, platform

EP = os.path.abspath(sys.argv[1]); spec = json.load(open(os.path.join(EP, "shots.json"), encoding="utf-8"))
T = json.load(open(os.path.join(EP, "timing.json"))); FPS = spec.get("fps", 30); OUTW, OUTH = 1080, 1920
WORK = os.path.join(EP, "work"); os.makedirs(WORK, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import cuts
PIC, PT = cuts.expand(spec["shots"], T["shots"], FPS)                   # picture shots ("cuts" split a line); sound follows the lines
CAP = dict(dict(words=3, size=52, y=0.699, color=(244, 255, 12), outline=3.2, font="Verdana", lower=True), **spec.get("captions", {}))


def run(cmd): subprocess.run(cmd, check=True, cwd=EP)


# ---------- 1. picture ----------
def grade():
    """the colour grade, on the small frames before the ×3 so grain comes out as chunky pixels. shots.json \"look\":
    contrast (1.15 matches the reference's measured contrast), saturation (0.92), grain (0 = none, as in the reference; 0.3-0.6 subtle)"""
    L = spec.get("look", {}); g = float(L.get("grain", 0))
    return (f"eq=contrast={L.get('contrast', 1.15)}:saturation={L.get('saturation', 0.92)},"
            + (f"noise=c0s={round(g * 22)}:c0f=t+u:c1s={round(g * 6)}:c1f=t:c2s={round(g * 6)}:c2f=t," if g > 0 else ""))


def flashes(sh):
    """white screen flashes: each bolt prop's strike (unless \"flash\": false) plus the shot's own \"flash\": [seconds, ...]"""
    ts_ = [p.get("t", 0.3) for p in sh.get("props", []) if p.get("kind") == "bolt" and p.get("flash", True)] + list(sh.get("flash", []))
    f = 1 / FPS; out = ""
    for t in ts_:                                   # bright, then two steps down; a smaller second pulse with the bolt's 2nd stroke
        for a, b, al in ((0, 2, 0.8), (2, 3, 0.4), (3, 4, 0.15), (4, 5, 0.45), (5, 7, 0.15)):
            out += f",drawbox=x=0:y=0:w=iw:h=ih:color=white@{al}:t=fill:enable='between(t,{t + a * f - 0.001:.3f},{t + b * f - 0.002:.3f})'"
    return out


def picture():
    lst = os.path.join(WORK, "shots.txt")
    with open(lst, "w") as fh:
        for i, s in enumerate(PT):
            n = max(2, round(s["dur"] * FPS)); src = os.path.join(EP, "frames", f"s{i:02d}"); dst = os.path.join(WORK, f"s{i:02d}.mp4")
            have = len([f for f in os.listdir(src) if f.endswith(".png")]) if os.path.isdir(src) else 0
            if have < n: raise SystemExit(f"shot {i}: {have}/{n} frames rendered; run build.py first")
            run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(src, "%04d.png"), "-frames:v", str(n),
                 "-vf", grade() + f"scale={OUTW}:{OUTH}:flags=neighbor" + flashes(PIC[i]), "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", dst])
            fh.write(f"file 's{i:02d}.mp4'\n")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", os.path.join(WORK, "picture.mp4")])


# ---------- 2. captions (ASS, burned by libass) ----------
def ts(t): t = max(0, t); return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def bgr(c): return f"&H00{c[2]:02X}{c[1]:02X}{c[0]:02X}"


def captions():
    W = T["words"]; chunks = []; cur = []
    for w in W:
        if cur and (len(cur) >= CAP["words"] or w["shot"] != cur[-1]["shot"] or cur[-1]["word"][-1:] in ".!?"):
            chunks.append(cur); cur = []
        cur.append(w)
    if cur: chunks.append(cur)
    y = round(OUTH * CAP["y"]); ev = []
    for k, ch in enumerate(chunks):
        nxt = chunks[k + 1][0]["start"] if k + 1 < len(chunks) else float("inf")      # never overlap the next caption
        a = ch[0]["start"]; b = nxt if nxt < float("inf") and chunks[k + 1][0]["shot"] == ch[0]["shot"] else min(ch[-1]["end"] + 0.25, nxt)
        txt = " ".join(w["word"] for w in ch); txt = re.sub(r"[\"“”]", "", txt.lower() if CAP["lower"] else txt).strip(",;:.")
        ev.append(f"Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{{\\an5\\pos({OUTW // 2},{y})}}{txt}")
    wm = spec.get("watermark")
    if wm and wm.get("text"):
        a = wm.get("at", 9.0); b = a + wm.get("dur", 1.6)
        ev.append(f"Dialogue: 1,{ts(a)},{ts(b)},Mark,,0,0,0,,{{\\an5\\pos({OUTW // 2},{round(OUTH * 0.42)})\\fscx40\\fscy40\\t(0,140,\\fscx112\\fscy112)\\t(140,240,\\fscx100\\fscy100)}}{wm['text']}")
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {OUTW}
PlayResY: {OUTH}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{CAP['font']},{CAP['size']},{bgr(CAP['color'])},&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,{CAP['outline']},0,5,40,40,0,1
Style: Mark,{CAP['font']},{wm.get('size', 120) if wm else 120},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,7,0,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    open(os.path.join(WORK, "captions.ass"), "w", encoding="utf-8").write(head + "\n".join(ev) + "\n"); return len(chunks)


# ---------- 3. sound ----------
SR = 48000


def _write(path, xs):
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32000)) for x in xs))


def sfx(kind, seed=0):
    """soft, low synthesized effects (no beeps/lasers): whoosh, thud, pop, rumble, thunder, step, swish"""
    r = random.Random(seed); out = []; lp_ = 0.0
    if kind in ("whoosh", "swish"):
        n = int(SR * (0.45 if kind == "whoosh" else 0.25))
        for i in range(n):
            u = i / n; env = math.sin(math.pi * u) ** 2; a = 0.02 + 0.25 * env; lp_ += a * (r.uniform(-1, 1) - lp_); out.append(lp_ * env * 1.6)
    elif kind in ("thud", "step"):
        n = int(SR * (0.35 if kind == "thud" else 0.12))
        for i in range(n):
            t = i / SR; env = math.exp(-t * (14 if kind == "thud" else 40)); lp_ += 0.08 * (r.uniform(-1, 1) - lp_)
            out.append((math.sin(2 * math.pi * (70 - 30 * t) * t) * 0.8 + lp_ * 2) * env)
    elif kind == "pop":
        n = int(SR * 0.09)
        for i in range(n): t = i / SR; out.append(math.sin(2 * math.pi * (420 - 2500 * t) * t) * math.exp(-t * 55) * 0.6)
    elif kind == "thunder":                         # a soft, low roll: no crack, quick swell then a long fade
        n = int(SR * 2.2); lp2 = 0.0
        for i in range(n):
            t = i / SR; env = min(1.0, t / 0.04) * (math.exp(-t * 2.4) + 0.35 * math.exp(-((t - 0.7) / 0.35) ** 2))
            lp_ += 0.012 * (r.uniform(-1, 1) - lp_); lp2 += 0.05 * (lp_ - lp2); out.append(lp2 * env)
    elif kind == "rumble":
        n = int(SR * 1.2)
        for i in range(n):
            u = i / n; lp_ += 0.01 * (r.uniform(-1, 1) - lp_); out.append(lp_ * 9 * math.sin(math.pi * u))
    else:
        raise SystemExit("unknown sfx " + kind)
    pk = max(1e-6, max(abs(x) for x in out)); return [x / pk for x in out]


def sound():
    ins, flt, k = [], [], 0
    for i, s in enumerate(T["shots"]):
        wav = os.path.join(EP, "audio", f"s{i:02d}.wav")
        if s["speech"] > 0 and os.path.exists(wav):
            ins += ["-i", wav]; flt.append(f"[{k}]adelay={round(s['start'] * 1000)}:all=1[a{k}]"); k += 1
        for j, fx in enumerate(spec["shots"][i].get("sfx", [])):
            name, at = (fx, 0.0) if isinstance(fx, str) else (fx["kind"], fx.get("at", 0.0))
            p = os.path.join(WORK, f"fx_{i}_{j}.wav"); _write(p, sfx(name, i * 10 + j))
            ins += ["-i", p]; flt.append(f"[{k}]volume={spec.get('sfx_db', -11)}dB,adelay={round((s['start'] + at) * 1000)}:all=1[a{k}]"); k += 1
    mix = "".join(f"[a{i}]" for i in range(k)) + f"amix=inputs={k}:normalize=0:duration=longest,apad=whole_dur={T['total']},atrim=0:{T['total']}," \
          "aresample=48000[out]"
    raw = os.path.join(WORK, "mix_raw.wav")
    run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(flt + [mix]), "-map", "[out]", "-ac", "2", raw])
    # two-pass loudness: measure, then one linear gain + a true-peak limiter (single-pass loudnorm undershoots short clips)
    tgt = spec.get("lufs", -16); m = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, cwd=EP).stderr
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", m)[-1]); gain = tgt - I
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", f"volume={gain:.2f}dB,alimiter=limit=0.84:attack=2:release=50:level=false", os.path.join(WORK, "mix.wav")])


FONT_FILES = ["C:/Windows/Fonts/verdanab.ttf", "/System/Library/Fonts/Supplemental/Verdana Bold.ttf", "/Library/Fonts/Verdana Bold.ttf",
              "/usr/share/fonts/truetype/msttcorefonts/Verdana_Bold.ttf"]


def font_dir():
    """libass reads fonts most reliably from a plain local folder: copy the system's Verdana Bold into work/fonts
    (a local working copy only; system fonts are never shipped in the kit). A font you add to assets/fonts/ wins."""
    import shutil; d = os.path.join(WORK, "fonts"); os.makedirs(d, exist_ok=True)
    own = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
    mine = [os.path.join(own, f) for f in os.listdir(own) if f.lower().endswith((".ttf", ".otf"))] if os.path.isdir(own) else []
    for src in mine + FONT_FILES:
        if os.path.exists(src): shutil.copy(src, d); return "work/fonts"
    print("[finish] no Verdana Bold found; libass will pick a fallback font"); return "work/fonts"


def caption_ffmpeg():
    """The captions need ffmpeg's `ass` filter (libass). Homebrew's plain `ffmpeg` (2025+) is built without it; its
    keg-only `ffmpeg-full` has it. Order: $LPS_FFMPEG, ffmpeg on PATH, Homebrew ffmpeg-full (Apple Silicon, Intel)."""
    for exe in [os.environ.get("LPS_FFMPEG"), "ffmpeg", "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg", "/usr/local/opt/ffmpeg-full/bin/ffmpeg"]:
        if not exe: continue
        try: f = subprocess.run([exe, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        except OSError: continue
        if re.search(r"^\s*\S+\s+ass\s", f, re.M): return exe
    raise SystemExit("[finish] no ffmpeg with the `ass` filter (libass) for captions. On a Mac: brew install ffmpeg-full")


def main():
    picture(); n = captions(); sound(); out = os.path.join(EP, spec.get("out", "short.mp4"))
    fontsdir = font_dir()
    run([caption_ffmpeg(), "-y", "-loglevel", "error", "-i", os.path.join(WORK, "picture.mp4"), "-i", os.path.join(WORK, "mix.wav"),
         "-vf", f"ass=work/captions.ass:fontsdir={fontsdir}", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out])
    print(f"[finish] {out}  {T['total']:.1f}s  {len(PT)} shots  {n} captions")


main()
