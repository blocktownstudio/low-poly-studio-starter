"""Low Poly Studio: narration per shot -> episodes/<name>/audio/sNN.wav + timing.json (shot lengths + word times).
  python kit/voice.py episodes/<name> [--engine scratch|eleven]
scratch = the computer's own free voice (macOS `say`, Windows SAPI): for timing tests, never for upload.
eleven  = ElevenLabs with word timestamps (tools/voice/narrate.py; costs credits, key read from .env by that script).
Each shot lasts as long as its line + a short breath, so cuts land on the words (a new shot every ~2-3 s).
"""
import sys, os, json, subprocess, platform, re, wave, shutil

EP = os.path.abspath(sys.argv[1]); ENGINE = sys.argv[sys.argv.index("--engine") + 1] if "--engine" in sys.argv else "scratch"
spec = json.load(open(os.path.join(EP, "shots.json"), encoding="utf-8")); AUD = os.path.join(EP, "audio"); os.makedirs(AUD, exist_ok=True)
GAP = spec.get("gap", 0.12); MIN = spec.get("min_shot", 1.2); RATE = spec.get("scratch_rate", 215)


def run(cmd, **k): return subprocess.run(cmd, check=True, capture_output=True, **k)


def say(text, raw):
    if platform.system() == "Darwin":
        run(["say", "-r", str(RATE), "-o", raw + ".aiff", text]); return raw + ".aiff"
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.Rate = {max(-10, min(10, round((RATE - 180) / 12)))}; $s.SetOutputToWaveFile($env:LPS_OUT); $s.Speak($env:LPS_TEXT); $s.Dispose()")
    env = dict(os.environ, LPS_OUT=raw + ".wav", LPS_TEXT=text)
    run(["powershell", "-NoProfile", "-Command", ps], env=env); return raw + ".wav"


def trim(src, dst):
    f = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,"
         "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", f, "-ar", "48000", "-ac", "1", dst])
    with wave.open(dst) as w: return w.getnframes() / w.getframerate()


def weight(word):
    return max(1, len(re.sub(r"[^a-z0-9]", "", word.lower()))) + 2 + (3 if word[-1:] in ",.!?" else 0)


def main():
    if ENGINE != "scratch":
        sys.exit("eleven: run tools/voice/narrate.py (dry run first; it spends ElevenLabs credits)")
    shots_t, words, t = [], [], 0.0
    for i, sh in enumerate(spec["shots"]):
        line = sh.get("line", "").strip(); dst = os.path.join(AUD, f"s{i:02d}.wav")
        if line:
            raw = say(line, os.path.join(AUD, f"raw{i:02d}")); speech = trim(raw, dst); os.remove(raw)
        else:
            speech = 0.0
        dur = max(MIN, speech + GAP, sh.get("min", 0)); shots_t.append(dict(start=round(t, 3), dur=round(dur, 3), speech=round(speech, 3)))
        ws = line.split(); tot = sum(weight(w) for w in ws) or 1; acc = 0.0
        for w in ws:                                            # scratch voice: word times spread by length (ElevenLabs gives real ones)
            a = t + speech * acc / tot; acc += weight(w); words.append(dict(word=w, start=round(a, 3), end=round(t + speech * acc / tot, 3), shot=i))
        t += dur
    json.dump(dict(engine=ENGINE, total=round(t, 3), shots=shots_t, words=words), open(os.path.join(EP, "timing.json"), "w"), indent=1)
    print(f"[voice] {len(shots_t)} shots, {t:.1f}s, {len(words)} words ({len(words) / max(t, 0.1):.1f} w/s)")


main()
