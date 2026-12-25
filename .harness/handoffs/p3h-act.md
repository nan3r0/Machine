# Handoff: p3h-act (implementer, Phase 3h wave 5)

## Goal
Implement the `act` shot (`shots/act.py`): the code-drawn stickman on a flat stage, ported from `spike/act`
onto `shots.draw` and the `LOOK_*` colours, to `tests/visuals/shots/test_act.py`.

## Status
Done. `test_act.py`: 5 passed. No heavy test is involved. Committed on `task/p3h-act`, not pushed.

## What changed (and why)
- `pipeline/visuals/shots/act.py` (221 lines): `act(shot, t, ctx)`. Pose vectors, two-bone `ik`, the blend
  and scroll, the mouth on `ctx.words`, pose stamps (run puffs, react burst and sweat, point sparkle).
- `act_figure.py` (204 lines): outfits as data (3), faces (5), torso with accent bands clipped to the coat,
  trim, hats, the magnifier, shoes, limbs, the bench.
- `act_stage.py` (163 lines): `col` (look colour by name), `rect`, `poly`, the `street` and `lab` stages and
  `stage(name, scroll)`: an opaque layer (the sea gradient under flat fills), cached and read only, so a
  still pose reuses the same array every frame of its beat.
- Split into three files because the port came to about 590 lines; the task allows `act_*.py` past 400.

## Decisions made
- One pose per beat: the figure eases from an idle stand into `pose` over `ACT_BLEND_S` (smoothstep), the
  stage scroll is the matching integral of `ACT_SPEED[pose] x blend`, so the legs follow the ground. The
  spike's cue list, `schedule` and pose-to-pose blend are gone.
- The face is `FACES[expression]` only; the spike's per-pose face is dropped.
- Cartoon, no glow: every spike opacity (puff fade, dim window, lens glass) became a flat colour or a
  shape that shrinks. Puffs pop and shrink instead of fading.
- Rects are opaque whole-pixel slices (outline = a bigger line-coloured rect under it) because
  `draw.polygon` at 4x supersampling cost far too much for the stage's big boxes. Frames take about 0.2 to
  0.35 s (1080x1920, composed). Polygons and strokes use `shots.draw` (antialiased).
- The torso is filled and banded in a small local layer (bands composited "atop" the coat) so stripes and
  the belt are clipped to the coat, then pasted into the front.
- Drawing data (limb lengths, building sizes, pose vectors, colour scales) stay as module data, not
  `constants.py`: they are the picture, not a tunable. Only `ACT_*` and `LOOK_*` values are read from
  `constants.py`. Owner or Architect may want to promote any of them.

## Tried and abandoned
- Rect fills by `draw.polygon`: too slow for the shops and skyline (hundreds of ms per big box).

## Known risks
- The figure is small (about 570 px of 1920) with a lot of road below; the spike flagged the same framing.
  `ACT_GROUND` and the figure sizes are the levers.
- Run pose: crossed arms over the torso look busy; the walk legs are stiff. As in the spike.
- Visual QA by numpy stills only (outfits, stages, all six poses, five expressions, three mouth shapes).
  A mid-blend and a negative `t` were run for errors, not looked at. Not seen with the real voice.
- `fill()` snaps rect edges to whole pixels, so scrolling buildings step by 1 px (the parallax layers are
  slow; looks fine in stills, unproven in motion).
- Locally `tests/__init__.py` is missing and a `tests` package in site-packages can shadow the repo; I ran
  with `PYTHONPATH=.`. CI is unaffected.

## Next step
Gate 2 review, then `p3h-render` wiring (`act` in the drawer table).

## Docs
none. spec.md and architecture.md already describe the act shot; no doc is made false by this diff.

## Evidence
- `pytest tests/visuals/shots/test_act.py`: 5 passed (about 1 s). `pytest tests/visuals/shots`: 5 passed,
  54 skipped (other tasks' tests).
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 58 files.
- Stills in `out/` (gitignored): `outfits`, `poses`, `poses2`, `stages`, `mouth` PNG sheets, viewed.
- Full suite: see the final report of this session.
