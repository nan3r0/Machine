# Handoff: p3h-look (implementer, Phase 3h wave 3)

## Goal
Implement `pipeline/visuals/shots/look.py` and `draw.py` to their docstrings: the channel look in numpy
(gradient, hard shadow, dust option, vignette, grain, sprite tints) and one antialiased rasterizer.

## Status
Done. `tests/visuals/shots/test_look.py`: 19 passed. No heavy test is involved. Committed on
`task/p3h-look`, not pushed.

## What changed (and why)
- `look.py`: `new_layer`, `pop` (back-ease), `shot_time`, `push`, `tinted` (cached per sprite, tint and
  part; `ToonError` for a bad tint or part), `put`, `fit`, `compose`. Background gradient, vignette and
  the grain table are cached per setting. The shadow and the front are composited only inside the
  front's drawn bounding box. Grain is one plane added equally to R, G and B, offset seeded from
  `round(t x FPS)`. Dust is drawn after the shadow and before the front. Every number is a `LOOK_*`,
  `SHOT_*` or `CRITIC_*` constant; no glow, halo or blur.
- `draw.py`: `disc`, `stroke` (per-capsule distance, one composite so joins do not double), `polygon`
  (even-odd by crossing toggles at 4x supersampling per axis), `outline` (closed stroke). All clip to
  the frame and work on bounding boxes.
- `POLYGON_SUPERSAMPLE = 4` is a module constant in `draw.py`, not in `constants.py` (an
  implementation detail of the antialiasing, not a look value). Move it if the owner wants it there.

## Decisions made
- `shot_time` raises `ToonError` for a non-positive length instead of dividing by zero.
- Negative `t` seeds the grain as frame 0 (`default_rng` rejects a negative seed).
- Dust sits over the shadow, under the front.

## Tried and abandoned
none

## Known risks
- Speed: one `compose` with a 700 px sprite and dust is about 0.11 s here, well inside the 0.9 s
  budget. `polygon` cost grows with edges times rows; a globe with many hundred-point rings is not yet
  measured, p3h-globe-style tasks should time it.
- Visual QA was not done on real sprites or the spike shots redrawn (those need the shot drawers of
  later waves and the painted sprites). Numeric checks only (the locked tests). The new settings (ice,
  space, land) and tints (red, wood) are still unseen by the owner.
- Locally `tests/__init__.py` is missing and a `tests` package in site-packages shadows the repo, so
  `from tests.visuals...` fails. I created an empty untracked `tests/__init__.py` to run the tests and
  deleted it before committing. CI is unaffected.

## Next step
Gate 2 review, then the shot drawers (waves 4 onward) build on `look.put`, `look.compose` and `draw`.

## Docs
none. spec.md, architecture.md and the constants comments already describe these modules.

## Evidence
- `pytest tests/visuals/shots/test_look.py`: 19 passed.
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 56 files.
- Timing: 0.11 s per `compose` (sprite 700 px, dust on), 5 frames averaged.
- Full non-heavy suite run before commit: see the final report of this session.
