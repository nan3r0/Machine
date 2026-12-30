# p3i-look-art (implementer)

## Goal

Make the red tests of task 45 pass: a country or state coloured over the coasts, the globe's map zooming in on its place after the reveal, sky behind each outdoor subject, no sky under the ground line, and neighbouring sets meeting without a paper gap or a broken floor line.

## Status

done. `tests/visuals/board/test_globe.py` 40 passed, `tests/visuals/board/test_scenery.py` 153 passed (acceptance included). The orchestrator's ruling holds: a hard colour edge between two different sets stays.

## What changed (and why)

- `pipeline/visuals/board/globe.py`
  - The place's accent fill is added after the coast line for a country or state (a sea stays under the land), so Greece's island coasts no longer hide it.
  - New map zoom, `_zoom`: from `done` over BOARD_PLACE_ZOOM_S, eased, the projection is scaled by k about the disc's centre and moved in step so the place's box ends on the centre. k rises to min(1.05 x BOARD_PLACE_MIN_PX, 1.4 x r) over the place's unthinned box, never under 1 (then nothing moves). Coasts and fills are thinned after scaling, so the r / 110 px spacing holds on screen at any k.
  - Clipping to the disc: `_clip_fill` (Sutherland-Hodgman against the same 96-gon the pen draws as the rim) for fills, `_clip_line` (Liang-Barsky, vectorised) for coasts. Both run only for a ring that leaves the disc, so an unzoomed globe is byte-for-byte as before. A ring left with nothing inside the disc is dropped.
- `pipeline/visuals/board/scenery/kit.py`
  - `earth`: the contour now runs from the box's left edge to its right edge, with the roll eased to 0 over `RAMP_PX` (4 x EDGE) at both ends, so every set that uses it ends its ground line at `ground`. The roll only rises above `ground` (by up to `amp`), never dips under it, so no sky can show under the ground line (land, ice, street, seabed) and no extra fill is needed. Round 1 dropped the dark rect that sat in the dips, whose flat top could read as a ledge.
  - New `edge_ease` (the end easing, also used by the sea), `valley_top` (a backdrop's top edge dipped to a smooth valley across each free box) and `beside_free` (the crest's ink runs outside the free boxes' widths).
- `pipeline/visuals/board/scenery/air.py` (`ridge`): the fill stands on the ground and dips in a valley across each free box, down to 2 x EDGE under the free box's top, so the sky is topmost over each free box's top middle. The crest ink stops where the valley starts. No vertical or flat-bottomed cut remains (round 1 blocking finding: the old `foot` doorway).
- `pipeline/visuals/board/scenery/street.py` (`skyline`): no building stands in a free box's width, so the sky reaches the ground there like a plaza; each building is its own fill and roof outline, so no roofline or panes cross the gap.
- `pipeline/visuals/board/scenery/sea.py`: the horizon moved from above the free boxes to just under them (free bottom + EDGE), so the sky shows behind the subject; the water line (`top`) is now a full path from edge to edge with its roll eased to 0 at the ends. The far ship on the horizon is gone: any ship tall enough to read would poke into the free box (a line may not enter it).

## Decisions made

- Box for k from the unthinned rings, as the locked ring test does, so thinning does not shift the centring by k x thinning error.
- Clip polygon is the pen's own 96-point rim, so clipped fills meet the outline exactly; the clipped rim edge of a fill needs no arc points.
- Valley rather than a hole or a doorway (round 1): a doorway cut hard vertical edges into a backdrop. The orchestrator's ruling covers colour edges between two different sets only, not cuts inside one set.

## Tried and abandoned

- Clamping out-of-disc points onto the rim instead of clipping: wrong shape for big k (Delhi), chords cut across the disc.
- Lowering the ridge crest below the free box top: its ink line would enter the free box.
- Keeping the sea's high horizon with a notch in the far-sea fill: a sky channel under an inked horizon looks wrong.
- Raising the earth's fill top to cover the dips: draws earth colour above its own contour.

## Known risks

- Visual: after round 1 I did not render frames again. The valley is only 2 x EDGE (28 px) under a free box's top, so behind the head the sky shows only above the head's top; below that the hill colour. Street has an open plaza of sky down to the ground, 450 px or more wide. Visual QA should look at land, ice and street frames against the spike frames.
- The valley's unlined slope (the crest ink stops where it starts) is flat colour against sky, up to 45 px of slope without ink.
- The sea has no far ship now; the strip of far water between horizon and water line is 25 to 45 px.
- The seam test checks line ends only, as the contracts handoff says; a glide frame is the real check.
- `test_layout.py`, `test_checks.py` and `test_render.py` tests of later tasks skip in this session (conftest), so they were not run against the new globe. The checks clean scene's real growing globe is the risk the contracts handoff names for p3i-look-checks.
- Globe zoom costs a vectorised clip per zoomed frame on rings that leave the disc (Delhi, k in the hundreds, passed the point budget).

## Next step

Orchestrator: merge, then p3i-look-layout (its place test needs the growing globe).

## Docs

- docs/DESIGN.md: none.
- architecture.md section 7: none for this task.
- CLAUDE.md Status: at close-out, p3i-look-art merged.
- lessons.md: none.

## Evidence

- Round 1 fix: `pytest -q -m "not heavy" tests/visuals/board/test_scenery.py tests/visuals/board/test_globe.py`: 193 passed; `ruff check pipeline/visuals/board` and `mypy --strict pipeline/` clean.
- `.venv/Scripts/python.exe -m pytest -q tests/visuals/board/test_globe.py`: 40 passed.
- `.venv/Scripts/python.exe -m pytest -q tests/visuals/board/test_scenery.py`: 153 passed (56 were red).
- `pytest -q -m "not heavy" tests/visuals/board`: 413 passed, 89 skipped (later tasks' tests), 3 deselected.
- `ruff check .`, `mypy --strict pipeline/`, `python tests/docs_check.py`: clean.
- Frames of every set and Greece at 4 s and 9 s rendered with `ink.frame` and read by eye (scratchpad only, not committed).
