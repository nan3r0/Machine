# p3i-land-art (implementer)

## Goal

Make the sky the topmost fill over the whole upper half of each free box in the land and ice sets, and make the globe's place zoom part of the reveal, so the place is grown at `done` (causes in `.harness/handoffs/p3i-look-land.md`).

## Status

done. Not pushed. The full land-art tests pass; CI still has to run the rest of the board suite.

## What changed (and why)

- `pipeline/visuals/board/scenery/kit.py`: `valley_top` now parts the far ridge around each free box. From `VALLEY_RAMP` (200 px) beside the free box the top edge falls in a smoothstep to the ground and stays there across the free box's width, so the upper half and the middle column are sky, and no edge is vertical. The line is sampled every `VALLEY_STEP` (20 px) over a valley, and is unchanged elsewhere. `beside_free` now stops the crest outline at the start of the valley (it stopped at the free box's sides, which left an outline floating over the sky). New helper `_valley_spans`.
- `pipeline/visuals/board/scenery/air.py`: `ridge` docstring only.
- `pipeline/visuals/board/globe.py`: new `TURN_END = 1 - BOARD_PLACE_ZOOM_S / BOARD_REVEAL_S`. The turn runs from `RIM_SHARE` to `TURN_END`, the place is coloured from `TURN_END`, and the zoom's `u` runs from 0 at `TURN_END` to 1 at the end of the reveal, on the reveal share (so a short beat's zoom is compressed with its reveal). `done_at(length)` is unchanged. `_zoom` docstring updated. The `globe()` docstring already described the new timing (Architect's), so it is untouched.

## Decisions made

- Valley floor at `p.ground` (zero-thickness ridge fill across the free box): the test wants sky down to the free box's bottom, the ground fill covers from the ground down, and the no-sky-under-ground test stays green.
- `VALLEY_RAMP` and `VALLEY_STEP` are module constants in kit.py, as the other drawing numbers are (constants.py is outside paths_allowed). The Architect may move them. No new constant in `constants.py` was needed.
- Ramp 200 px: a margin is about 313 px, and 2 x 200 + free width (454) stays under the 626 px between two free boxes, so valleys of neighbouring stations never overlap and none reaches the set's side edge.

## Tried and abandoned

none

## Known risks

- Look: the valley walls are steep (about 1000 px of fall over 200 px at zoom 1), so land reads as two tall green cliffs with a thin lilac edge, more canyon than hills. Ice peaks share the sky's pale blue, so at zoom 1.55 the set reads as snow walls against sky. A gentler look wants a lower crest (`lift`, `amp` in `land.py` and `ice.py`, inside paths_allowed) or a wider ramp. Left as is pending visual QA.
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
  Zoom 1 uses the same view with zoom set to 1.0. The preview was made with an inline `python -c` (a script file in `.harness/reviews/` is outside paths_allowed).
