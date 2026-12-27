# Handoff: p3i-props (Phase 3i, wave 3)

## Goal
`calendar`, `copies` and `numeral` in `pipeline/visuals/board/props.py`: the self-drawing calendar, counted
copies of any drawing, and a number lettered in the accent.

## Status
done. `tests/visuals/board/test_props.py`: 28 passed. Only `props.py` changed (plus this handoff). No frame
was rendered.

## What changed
- `calendar`: page outline, red band outline, two rings, then each date, drawn by one pen in that order
  (`_pen` shares the pen's total length across the steps). The white page fill shows once its outline is
  whole, the red band fill once the band outline is whole. Page edges are wobbled with amp 1.0, letters with
  amp 1.2, rings only resampled. The band is 0.22 of the page height (the spike's 66 of 300). Both dates
  share one size (the smaller fit), each centred on its own row under the band. Lettering frame is the page
  under the band. Raises ToonError for 0 or over 2 dates, a width not over 0, or a label that cannot reach
  BOARD_CAL_TEXT_MIN at the page's margins.
- `copies`: picks the column count with the largest scale over a grid of cells padded by 15%, so copies
  never touch, centres every row (a short last row too), places each with `ink.place` so the copy is exactly
  the cell scaled and moved. Copy i is drawn in the i-th `1/count` of the reveal: each line mark by
  `ink.draw_on`, each fill from BOARD_TINT_SHARE of its copy's share. Refuses a count outside 1 to
  SHOT_MANY_MAX, copies over BOARD_POINTS_MAX points (the message names both numbers), an empty cell or a
  box without room.
- `numeral`: `ink.letters` strokes wobbled (amp 1.2), one `draw_on` mark in BOARD_ACCENT; one Lettering whose
  box and frame are the text box. Refuses blank text and a size not over 0.
- `_share` turns `types.reveal` into a 0 to 1 pen share and snaps to 1 within 1e-9, so the frame at `done`
  (and the critic's frame of a one second beat) is exactly the finished drawing.
- `Drawn.box` is the bounds of every point of the finished drawing (wobble included, page included).

## Decisions made
- Drawing proportions (band, rings, margins, pen widths, wobble amps, grid gap) are module-level data in
  `props.py` because `paths_allowed` excludes `constants.py`; `figure.py` did the same. The Architect may
  move them.
- Wobble seeds are fixed small integers per stroke, never `hash()`, so worker processes draw the same lines.
- Letters use a pen of `0.115 x size` (calendar) and `0.075 x size` (numeral), the spike's ratios.
- Within one copy every line mark is cut by the same share at once (not one mark after the other); a copy
  takes about 1/count of the reveal, so the difference is not visible.

## Tried and abandoned
none.

## Known risks
- Nothing rendered: look of the calendar (ring height, band share, pen widths) and of the copy grid
  (15% gap, big scale for few copies, e.g. one copy fills the whole area) is judged by the tests and reading
  only. A visual QA sheet is advised.
- `copies` has no upper bound on scale: one small cell in a big area is drawn huge. The caller (layout)
  chooses the area.
- A very wide label (12000 BC at width 340) lands at a fit size set by the page margins; the locked test
  covers the widest labels, but a narrower page than the tests' 340 could raise the ToonError above.

## Next step
Gate 2, then p3i-globe and p3i-scenery. p3i-layout and p3i-render use `calendar`, `copies` and `numeral`.

## Docs
- spec.md and architecture.md: none (nothing in them is made false by this diff).
- docs/DESIGN.md: none.
- lessons.md: none.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_props.py -q`: 28 passed.
- `pytest tests/visuals -q`: 376 passed, 225 skipped (other library modules' tests wait on their tasks).
- `ruff check pipeline tests`: clean. `mypy --strict pipeline/`: clean.
- Full suite and `.harness/tests` not run (only `props.py` changed, no other module imports it yet).
