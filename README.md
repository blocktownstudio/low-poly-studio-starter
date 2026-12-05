# Low Poly Studio: free starter

Make PS1-style low-poly story Shorts (the crunchy 3D look with photo-like faces on blocky heads) from one text file.
You write the lines, pick a set, a person, a face and a camera per line; the kit renders, captions, mixes and checks the Short.

Everything in the box is made in code: the people, their faces, every texture, every sound effect.
No AI image generation, no stock photos, no downloaded models.

<p align="center"><img src="docs/preview.gif" width="270" alt="the first 9 seconds of the example Short, made with only the free starter"></p>

```
shots.json ──► voice ──► build (Blender) ──► finish (ffmpeg) ──► check
 your lines     timing     360×640 frames      1080×1920 MP4      style targets
```

## Get it

```
git clone https://github.com/blocktownstudio/low-poly-studio-starter.git
```

Or use **Code → Download ZIP** at the top of this page.

## What's in the starter

| | starter | [full kit](#the-full-kit) |
|---|---|---|
| Engine, every camera shot and move, captions, sound, `check.py` | all of it | all of it |
| People | 3: `hero`, `woman`, `youngman` | 10, plus your own |
| Faces | 6 each: neutral, smile, shock, scream, sad, deadpan | 10 each |
| Sets | 4: `room`, `street`, `backdrop`, `void` | 16 |
| Moves | 9 | 25 |

That's enough to make a real Short: `episodes/example` is one, made with only what's here.

## What you need

- **Blender** (free, blender.org). Made and tested on 5.3; 4.2 or newer should work but hasn't been tested.
- **Python 3.10+**. The starter needs no extra packages.
- **ffmpeg** on your PATH (`winget install ffmpeg` on Windows). On a Mac: `brew install ffmpeg ffmpeg-full`. Homebrew's plain
  ffmpeg can't draw captions; `finish.py` finds `ffmpeg-full` by itself (or set `LPS_FFMPEG` to any ffmpeg with libass)

## Make your first Short

```
python kit/voice.py episodes/example                                    # scratch voice + timing (free)
blender -b --python kit/build.py -- episodes/example --still            # one still per shot: check the look first
blender -b --python kit/build.py -- episodes/example                    # every frame
python kit/finish.py episodes/example                                   # -> episodes/example/short.mp4
python kit/check.py episodes/example                                    # length, cut rate, talk speed, loudness...
```

On a Mac, `blender` is `/Applications/Blender.app/Contents/MacOS/Blender`.
A 30-second Short renders in about two minutes on a laptop RTX 4060 with nothing else using it,
and in about three and a half minutes on an Apple Silicon Mac.
Another render or game on the same GPU can make it 5 to 8 times slower.

Run these from inside the `low-poly-studio-starter` folder. Then copy `episodes/example` to `episodes/my_first`, change the lines in `shots.json`, and run the same five commands.
`course/SHOTS.md` lists every option.

## Honest limits

- The voice here is your computer's own voice. It's for timing: don't upload it. Record or generate a real narration
  and put it in place of the scratch one (the full kit does this for you with ElevenLabs, with captions timed to each word).
- The faces are pictures on the front of the head: play people to the camera or at three-quarter view, not in profile.
- No lip sync. Mouths are drawn per expression, which is how this style works anyway.
- `check.py` measures pace, length, loudness and motion against targets taken from popular Shorts in this style.
  Passing it means the Short is built right, not that it will get views. Your story does that.

## The full kit

The full Low Poly Studio kit adds:

- **10 people × 10 faces**, and **the face maker**: new faces made in code, no AI images, for any person your story needs
- **16 sets** (classroom, hospital, lab, kitchen, bedroom, office, hallway, park, field, beach, snow, space...)
- **25 moves** (run, laugh, fall back, tremble, celebrate, facepalm...)
- **The real voice**: ElevenLabs narration with captions that land on each word
- **One prompt, one Short**: a Claude Code skill that writes the lines, builds the shots, renders, checks and hands you the video
- **The full course**: story, shots and camera, voice, finishing, making it yours

It drops straight into this folder: the same commands, every starter episode still works.

## Licence

Code: MIT. Faces and textures: CC BY 4.0 (credit "Low Poly Studio"). See `LICENSE.md`.
