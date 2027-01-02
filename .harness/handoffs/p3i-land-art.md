# p3i-land-art (implementer)

## Goal

Make the sky the topmost fill over the whole upper half of each free box in the land and ice sets, and make the globe's place zoom part of the reveal, so the place is grown at `done` (causes in `.harness/handoffs/p3i-look-land.md`).

## Status

done. Not pushed. The full land-art tests pass; CI still has to run the rest of the board suite.

## What changed (and why)

- `pipeline/visuals/board/scenery/kit.py`: `valley_top` parts a ridge around each free box. From `ramp` px beside the free box the top edge falls in a smoothstep to the ground and stays there across the free box's width, so the upper half and the middle column are sky, and no edge is vertical. The line is sampled every `VALLEY_STEP` (20 px) over a valley, and is unchanged elsewhere. `beside_free` picks the runs to ink. New helper `_valley_spans`. (Round 1 used a fixed 200 px ramp; see Round 2.)
- `pipeline/visuals/board/scenery/air.py`: `ridge` (crest measured from the ground, flank `ramp`; Round 2).
- `land.py`, `ice.py`: the `ridge` calls (Round 2).
- `pipeline/visuals/board/globe.py`: new `TURN_END = 1 - BOARD_PLACE_ZOOM_S / BOARD_REVEAL_S`. The turn runs from `RIM_SHARE` to `TURN_END`, the place is coloured from `TURN_END`, and the zoom's `u` runs from 0 at `TURN_END` to 1 at the end of the reveal, on the reveal share (so a short beat's zoom is compressed with its reveal). `done_at(length)` is unchanged. `_zoom` docstring updated. The `globe()` docstring already described the new timing (Architect's), so it is untouched.

## Round 2 (visual QA round 1: both findings blocking)

- Ice far ridge was `pal("ice")`, nearly the sky colour, so only loose strokes showed. It is now `pal("grey")` (`ice.py`); the near ridge stays snow. No palette entry was added.
- The walls were about 900 px tall because the crest hung from the band above the free boxes. `air.ridge` now measures the crest from the ground (`height` px over it, rising `amp`) and takes the flank length as `ramp`. Land: far lilac 380 + 200, ramp 290 (nearly a whole margin); near leaf 130 + 50, ramp 150. Ice: far grey 400 + 220, ramp 290; near snow 130 + 50, ramp 150. The far ridge falls over a longer run than the near one, so a band of far mountain shows above the near hills.
- `kit.valley_top(p, top, ramp)` takes the ramp (the `VALLEY_RAMP` constant is gone). `kit.beside_free(p, line)` now inks the valleyed top line itself, EDGE px inside the box's sides and EDGE px outside each free box, so the outline follows each flank down to the foot of its valley instead of stopping as a stub at the valley's start.
- Tests: `test_scenery.py` and `test_globe.py` 198 passed; `test_render.py -k build_of_tiny` passed; ruff and mypy --strict clean.
- Stills were remade under the same four names (below). A throwaway script inside `scenery/` made them and was deleted before the commit (no `python -c`, no script outside paths_allowed).

What I could not get right:
- At zoom 1.55 the frame is only about 700 world px wide, so only the left foot of the far mountain shows (a sliver of lilac or grey above the near hill). The broad band of far mountain is visible at zoom 1 only. Fixing it would need the far ridge to stay high closer to the free box, which brings back the wall.
- The flanks are still about 60 degrees at the steepest (crest about 500 px over a 290 px run); they read as mountains, not hills. A lower `height` makes them gentler.
- The far and near valleys were not checked on three-station sets by eye, only by the unit tests.

## Decisions made

- Valley floor at `p.ground` (zero-thickness ridge fill across the free box): the test wants sky down to the free box's bottom, the ground fill covers from the ground down, and the no-sky-under-ground test stays green.
- `VALLEY_STEP`, and the heights, amps and ramps in `land.py` and `ice.py`, are module-level numbers, as the other drawing numbers are (constants.py is outside paths_allowed). The Architect may move them. No new constant in `constants.py` was needed.
- Ramp at most 290 px: a margin is about 313 px, and 2 x 290 + free width (454) stays under the 626 px between two free boxes, so valleys of neighbouring stations never overlap and none reaches the set's side edge.

## Tried and abandoned

none

## Known risks

- Look: see "What I could not get right" under Round 2 (far mountain shows mostly at zoom 1).
- The sky rule is still not a render-time check (as the look-land handoff says).

## Next step

Visual QA of the preview stills below, then p3i-land-layout.

## Docs

- architecture.md section 7: no change from this task beyond the look-land handoff's line.
- docs/DESIGN.md: none. The three lines were added by p3i-look-land; the wall steepness above is a possible owner note.
- CLAUDE.md Status: none at this task (close-out sets p3i-land-art done).
- lessons.md: none (no new mistake).

## Evidence

- `pytest tests/visuals/board/test_scenery.py tests/visuals/board/test_globe.py` (LOOM_TASK set): 198 passed.
- `pytest tests/visuals/board/test_render.py -k build_of_tiny`: 1 passed.
- `ruff check pipeline/visuals/board`: clean. `mypy --strict pipeline/visuals/board`: clean.
- Preview stills (antikythera beat 12 through layout at its critic frame, 1080 x 1920, git-ignored folder):
  - `.harness/reviews/p3i-land-art-land-zoom1.png`
  - `.harness/reviews/p3i-land-art-land-zoom1.55.png`
  - `.harness/reviews/p3i-land-art-ice-zoom1.png`
  - `.harness/reviews/p3i-land-art-ice-zoom1.55.png`
  Zoom 1 uses the same view with zoom set to 1.0. Remade in round 2 (see above).
