# amkit: the After Midnight animation kit

Reusable drawing, motion, sound and checking code for the daily Shorts, so a run spends
its time on the story, the acting and the backgrounds instead of redrawing arms.
It holds the fixes for problems flagged on past episodes. **Improve it as you go.**

## Start

```bash
bash lib/setup.sh /tmp/kk                      # packages, fonts, voice model (about a minute)
cd lib && python3 tests/test_motion.py         # should print "motion clean"
```
```python
import sys; sys.path.insert(0, "<repo>/lib")
from amkit.core import *; from amkit.rig import *; from amkit.gait import *; from amkit.face import *
```

`tests/demo_scene.py` is a complete four-shot scene (walk with a torch, rack focus, startled
close-up, run) with voice, captions, sound and checks. **Read it first and copy its structure.**
Look at `tests/stills/` to see every hand, face, gait and pose.

## The parts

| Module | What it gives you |
| --- | --- |
| `core` | `shape`, `line`, `tube_sides`, `Light` (cel shading, optional rim), `glow`, colours, easing, `wobble`, `rnd` |
| `rig` | `Look` (a character's fixed design), `Pose`, `Arm`, `Leg`, `Figure.draw`, `Figure.reach`, two-bone `ik` |
| `hands` | poses `open flat claw relaxed cupped reach point pinch plate grip tool phone fist`, back and palm views |
| `gait` | `Walk Run Sneak Shuffle` (side and front views), `stand kneel sit crouch flinch`, `contacts` for footstep sounds |
| `face` | 14 `PRESETS`, `acting` (keyed emotions, blinks, eye darts, speech), `breathing`, mouth shapes |
| `camera` | `Camera` keys, `push`, `pan`, `crash`, `shake`, handheld drift, parallax `view(depth)`, `blur`, `rack`, `cut`, `whip` |
| `fx` | seamless `fog`, `rain`, `dust`, `flicker`, `contact_shadow`, `light_mask`, `finish` (grade, vignette, grain) |
| `voice` | Kokoro with misaki phonemes and real word times; blends, phone, radio, whisper, door |
| `captions` | `Captions`: Anton, red key words, no weak line endings, safe area; `corner_note` for PART 2 TOMORROW |
| `audio` | beds, footsteps on 7 surfaces, knocks, creaks, impacts and more; `Mix` with ducking, `silence`, `master` |
| `render` | `Shot`, `stills`, parallel `render` (redo one shot with `only=`), `mux` |
| `qc` | `Probe` (motion faults), `hand_sheet` (every hand close up), `video` (finished file) |

## How to use it well

- **Characters.** Make one `Look` per character and reuse it in every shot. Save it in the log
  row for a series, so part 2 matches. `build`, `age`, hair, clothes and glasses vary the cast.
- **Never draw a separate hand or arm.** Give the arm a target: `Arm(target=(x, y), pose="grip", prop=fn)`.
  For a move, call `figure.reach(pose, "R", target, k)` after the gait or stance.
- **Props go in the `prop` function**, not on top. It is drawn between palm and fingers.
  `view="palm"` shows fingertips (and a phone's screen); `view="back"` shows knuckles.
- **Walking.** Drive `Walk.apply(pose, x)` with the body's position. Any speed works and the feet stay
  planted. `amount` 0 to 1 eases into and out of a stop. Pass `arms="L"` to leave the right arm free.
- **Acting.** Key emotions with `acting(t, [(0, "uneasy"), (1.2, "terrified", .15)], talk=words)`.
  Always pass `breathing(t, fear)`. Let the eyes move first, then the head, then the body.
- **Depth.** Draw static layers once at import, wider than the frame, and place them with `cam.view(ctx, t, depth)`.
- **Check in this order:** `stills` and `hand_sheet` before rendering, `Probe.report()` on every figure,
  `qc.video` on the finished file. Then watch it. The checks find mechanical faults, not dull shots.

## Making it look different every time

This kit is the skeleton, not the style of an episode. YouTube flags mass-produced content, and
viewers notice sameness. Each episode still needs its own characters, setting, palette, lighting,
shot list and staging, and creatures drawn for that story. Never reuse the demo's scene.

## Adding to it

Something you had to fix or draw that a later episode could use belongs here.
1. Put it in the module it fits, with a docstring line saying when to use it. Keep existing names and arguments working.
2. Add it to a test still in `tests/`, run every test, and look at the pictures.
3. Commit only `lib/` to the `animation-library` branch with a one-line reason, then `git pull --rebase` and push.
Do not commit episode-specific scenes, videos or the voice model. This repository is public: no private notes or keys.

## Known limits

- Bodies are 2D: a turn between front and profile snaps at about 58 degrees of head yaw. Cut or whip on it.
- Long coats and dresses do not swing on their own yet. Hair does not move in wind yet.
- Two people touching (a hug, a struggle) needs hand targets worked out for that shot.
