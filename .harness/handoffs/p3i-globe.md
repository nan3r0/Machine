# Handoff: p3i-globe (Phase 3i, wave 4)

## Goal
`globe` in `pipeline/visuals/board/globe.py`: a globe that turns to a world.json place (state, country or sea)
and colours it in the accent, on the places of toon/globe.py.

## Status
done. `tests/visuals/board/test_globe.py`: 31 passed. Only `globe.py` changed (plus this handoff). No frame
was rendered.

## What changed
- `globe`: the pen draws the disc outline over the first `RIM_SHARE` (0.3) of the reveal. Once it is whole
  the sea fill, the land fills and the coasts appear and the globe turns from `GLOBE_SPIN_FROM` (as the toon
  globe) to the place's lon and lat over the rest of the reveal (smoothstep). From `done` the place is filled
  in BOARD_ACCENT: over the land (before the coasts) for a state or country, under the land for a sea.
  The outline is the last mark, so it covers the coast ends at the limb.
- Land and place fills are one `fill` mark per ring (a ring partly behind the limb has its far points moved
  onto the limb and could overlap a neighbour, which the even-odd rule would turn into a hole). The place is
  one mark of all its rings. Coast lines are one `line` mark: a ring wholly on the front gets a closed coast;
  a ring partly behind the limb gets one open line for each run of its front points (`_coasts`), so every
  filled piece shows its visible coast and no line follows the limb or crosses open water (the outline
  closes the piece at the rim). Visual QA (`.harness/reviews/globe-vqa.json`) found the earlier rule, which
  drew no coast for partly hidden rings, left beige patches without an outline.
- Thinning is greedy by distance (`_thin`): a point is kept once it is `step` px from the last kept one, with
  `step` r / 110 for land and r / 330 for the place; a ring left under 3 points stays whole. Greedy distance
  keeps fewer points than cutting by arc length, which broke the budget (13.1k for Greece, 13.4k for Pskov).
- `focus` is the bounds of the accent paths (None before `done`); `box` is the disc's box at every `t`.
- `_place` caches `toon.globe.find`, so a frame does not recompute a country's target.
- `_share` is a copy of the one in `props.py` (two lines; the other module is outside `paths_allowed`).

## Decisions made
- Drawing numbers (`RIM_SHARE`, `RIM_PTS`, pen widths, thinning divisors) are module-level in `globe.py`
  because `paths_allowed` excludes `constants.py`, as for `figure.py` and `props.py`. The Architect may move
  them. The turn reuses `GLOBE_SPIN_FROM` from constants.
- The outline is a 96-point circle, not wobbled: segments are shorter than `BOARD_WOBBLE_STEP_PX`, so
  `ink.wobble` would add nothing.
- The spike drew no coast for rings partly behind the limb; that was the visual QA finding, so they now get
  their front runs (see What changed).

## Tried and abandoned
- Thinning by arc length (`floor(cumulative length / step)`): too many points, over BOARD_POINTS_MAX for
  Greece, Texas and Pskov.

## Known risks
- The point budget is proven by the locked tests only (Greece, Texas, Gulf of Mexico at r 330, Pskov at r 60
  and 1500); the front-run coasts add points and the tests still pass, margin unmeasured. A sweep of all 491 places could not be run in this session (no way to run a throwaway script),
  so run one in the next session that may: `globe` for every place at t 0.6 and 3.0, r 330, count points.
  Pskov passes with a margin I did not measure.
- Not re-rendered after the coast fix: the visual QA finding is addressed by reading and the locked tests
  (every non-rim ink point stays near a world.json ring) only. Re-run the QA sheets, with a zoomed sea.
- Nothing rendered: how the turn, the rim pen (9 px) and the coast pen (2.4 px) look is judged by the tests
  and reading only. A visual QA sheet is advised.
- A place with no ring of 3 or more points on the front at `done` would fail on an empty fill; no world.json
  place does (the target faces its own mean point).
- Rings that thin to under 3 points stay whole, so thousands of specks cost points in both fill and coast
  line at every radius; this is what keeps the count near the budget.

## Next step
Gate 2, then p3i-scenery. p3i-layout and p3i-render call `globe`, and the camera's zoom must reach the smallest
places (Delhi is about 2 px wide at r 330).

## Docs
- spec.md and architecture.md: none (nothing in them is made false by this diff).
- docs/DESIGN.md: none.
- lessons.md: none.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_globe.py -q`: 31 passed.
- `pytest tests/visuals -q`: 488 passed, 113 skipped (other library modules' tests wait on their tasks).
- `ruff check pipeline tests`: clean. `mypy --strict pipeline/`: clean.
- Full suite and `.harness/tests` not run (only `globe.py` changed, no other module imports it yet).
