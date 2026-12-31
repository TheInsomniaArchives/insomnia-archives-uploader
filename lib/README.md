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
| `rig` | `Look` (a character's fixed design: hair styles incl. `ponytail`, `mole`, `lips`, `liner`, tops incl. `tutu`, `sleeves="none"` for strapless), `Pose` (`hair_fall=1`: long hair and bobs hang to the floor in a bow or stoop), `Arm`, `Leg`, `Figure.draw`, `Figure.reach`, two-bone `ik` |
| `hands` | poses `open flat claw relaxed cupped reach point pinch plate grip tool phone fist`, back and palm views; `draw_mitten` (knitted mittens, striped, torn, or curled round a prop), used by `Arm(mitten=colour or (colour, stripe), torn=True)`; `insert_arm` (a sleeved forearm entering from off-frame for close inserts: a hand slapping a desk, a pencil writing) |
| `gait` | `Walk Run Sneak Shuffle` (side and front views), `stand kneel sit crouch flinch`, `contacts` for footstep sounds |
| `lying` | `prone`: a person flat on their front seen from the side, chin up (crawling on ice, reaching into a hole, sliding on the belly), bare hands or mittens, near-hand grip, `crawl` for the legs; mirror with `scale(-1, 1)` |
| `turn` | the turning head: `draw_head` blends front, three-quarter, profile and back, for every hair style |
| `face` | 14 `PRESETS`, `acting` (keyed emotions, blinks, eye darts, speech), `breathing`, mouth shapes |
| `camera` | `Camera` keys, `push`, `pan`, `crash`, `shake`, handheld drift, parallax `view(depth)`, `blur`, `rack`, `cut`, `whip` |
| `fx` | seamless `fog`, `rain`, `dust`, `flicker`, `contact_shadow`, `light_mask`, `CastShadow` (long floor shadows from a low light, sheared from each figure's silhouette; `figure_quad` for shadows running toward or away from the camera, in perspective), `finish` (grade, vignette, grain) |
| `voice` | Kokoro with misaki phonemes and real word times; blends, phone, radio, whisper, door; `Line.pause` tightens a two-sentence line; `speak(..., trim=True)` cuts Kokoro's leading and trailing silence so `gap` is the real pause |
| `captions` | `Captions`: Anton, red key words, no weak line endings, safe area; `corner_note` for PART 2 TOMORROW |
| `audio` | beds, footsteps on 7 surfaces, knocks, creaks, impacts, thin-ice cracks, stone scrapes, receipt printers, marker squeaks, paper slides, `applause` (with `muffled`), string `twang`, scissors `snip`, `whoosh`, soft `piano`, shore `surf` (with `calm` for lapping), a distant `foghorn`, a `gull`, a `typewriter` key, a baton or pipe `clink`, a hand `slap`, a `breaker` lever, a coach's `whistle`, fingertip `skitter`, a `ratchet` and a roll-up door (`rollup`), cloth `tear`, a church `bell` toll, a wordless crowd `murmur` (a prayer bed that can cut dead for a reveal), a spoon or fingernail on a cup (`china_tap`), a truck `engine` pulling away, a `splash` (something bursting up through water), treading-water `slosh`, a frozen lake `ice_sing` (the long falling 'pew' of shifting ice), a hand `clap` (`people=8` for a crowd's unison slow clap you can count), footsteps on `rubber` and more; `Mix` with ducking, `silence` (with `keep_fx` to leave one sound in the hush), `master` |
| `render` | `Shot`, `stills`, parallel `render` (redo one shot with `only=`), `mux` |
| `set3d` | a small 3D set in metres seen through look-at `Pinhole` cameras (animated with `Pinhole.move`): `poly` walls and floors, `seg` poles and brick lines that thin with distance, `box`, `beam` (a lamp's cone and pool, ending on the ground or on a board that blocks it, with `ray_plane`), `cast` + `hull` (a shadow on the ground from a point light), `on_plane` (2D text and posters on a plane), `cam.figure(foot, height)` for `Pose(x, ground, height)`. Build a street once and film every angle from it, so light and shadows agree across shots |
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
- **Head turns.** Animate `Pose.head_yaw` with `ramp` over .25 to .5 s. Any angle from -180 to 180 is drawn, so a
  slow look over the shoulder works. Eyes first (`gaze`), then the head, then `yaw` on the body.
- **Coats, dresses, long hair.** Write the shot's pose as a function and draw `figure.flow(pose_at, t, wind=0)`
  instead of the pose. The cloth and hair trail, swing past and settle. Any single frame can still be drawn alone.
- **Depth.** Draw static layers once at import, wider than the frame, and place them with `cam.view(ctx, t, depth)`.
- **Check speech in the finished mix**, not only the raw take: broadband crowd noise or a hit landing on a word can make a recognizer (and a listener) mishear it. Dip crowds under lines and put hits just after their word.
- **Probes and render workers:** `render` draws in forked processes, so their `Probe`s stay empty in the parent. For `Probe.report()` and `hand_sheet`, draw every third frame once in the main process first.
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

- Heads turn smoothly but bodies do not: arms and feet switch between front and side at about 27 degrees of `yaw`.
  Turn the head on a still body, or cut or whip on a body turn.
- A dropped hood, a bun and short hair do not sway. Hair is drawn over the shoulders, not blocked by them.
- Two people touching (a hug, a struggle) needs hand targets worked out for that shot.
