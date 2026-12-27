# Handoff: p3i-ink

## Goal
Implement `pipeline/visuals/board/ink.py` (pen, lettering, paint, frame) and `camera.py` (one-take camera) to their docstrings, against the locked `tests/visuals/board/test_ink.py`.

## Status
done (Gate 1 locally: ruff clean, `mypy --strict pipeline/` clean, `tests/visuals/board/test_ink.py` 46 passed; the 13 skips in `tests/visuals/board` are `test_trace.py`, a later task). Not pushed.

## What changed (and why)
- `camera.py`: `view_at` validates the keys (none, times that do not rise, zoom not over 0 raise `ToonError`), holds the first and last view outside the keys, and eases the centre by smoothstep and the zoom by the same ease in log space between two keys.
- `ink.py`:
  - `wobble` resamples every segment into `ceil(length / BOARD_WOBBLE_STEP_PX)` parts (the spike's floor division let a step reach nearly twice the step), shakes only the added points with a normal clipped to 3 sigma per axis, and sets each segment's last point to the given point exactly, so given points survive float rounding.
  - `cut`, `draw_on`, `draw_object`, `place` as documented. `draw_on` stops at `left <= 0`, so a share that ends exactly on a path boundary does not leave a stray dot for the next path.
  - Lettering: the spike's 20 glyphs plus 7, 8, D, F, J, L, M, O, P, Q, S, U, V, W, X, Z and ' ( ) - . , : ? ! %, all on the 4 x 6 grid. Small letters and accents fold to capitals with `unicodedata` (NFKD, combining marks dropped). Any other character raises `ToonError` naming it, from `letters`, `text_width` and `fit_size`.
  - `paint` draws a line segment by segment and skips segments that are off the layer; fills go to `draw.polygon` whole after a bounding box check. `frame` is paper plus the marks to every edge; no band, no fade (p3i-ink-fullscreen).
- Visual QA done on a frame: every glyph of "A to Z 0 to 9 87 BC 35 ' ( ) - . , : ? ! %" read at size 70 and 100 (throwaway render, not kept). O and 0 are told apart only by the 0's flat sides; the 0 is the owner-approved spike glyph and was left alone.

## Decisions made
- `WOBBLE_CLIP_SIGMAS = 3.0` and the glyph grid (`GLYPH_W`, `GLYPH_H`, `GLYPH_STEP`) are module constants in `ink.py`, not `pipeline/constants.py`: the task's `paths_allowed` does not include `constants.py`. The grid is drawing data; the 3 sigma clip is the only real number that belongs in constants.
- Punctuation takes the same letter advance as a letter (a lone `.` sits in a full cell). Simple, and the contract's `text_width` is a plain count.

## Tried and abandoned
- A QA test file under `out/qa/` and in the scratchpad: the lock hook refused both (outside `paths_allowed`). The render was made with a temporary doctest in `ink.py` and removed before the commit.

## Known risks
- `paint` fills use `draw.polygon`, which loops over edges in Python; a traced sprite of up to `TRACE_POINTS_MAX` (12,000) points makes one fill slow. Measure in p3i-render before it matters.
- Per-segment strokes overlap at joins, so the antialiased edge is slightly bolder at each join than a single stroke would be. Not visible in the QA render.
- Many near-identical punctuation glyphs (`.` `,` `:`) are small; judge them in the full render.

## Next step
p3i-trace and the library tasks may use `ink.draw_object`, `ink.place`, `ink.letters`, `ink.fit_size`; p3i-render calls `ink.frame` and `camera.view_at`.

## Docs
- Move `WOBBLE_CLIP_SIGMAS` to `pipeline/constants.py` at close-out if the owner wants every number there (CLAUDE.md "Numbers live only in constants.py"); `ink.py` then imports it. Otherwise note the exception.
- `workflow.md` status line for p3i-ink: done. No other doc is made false.

## Evidence
- `pytest tests/visuals/board -q`: 46 passed, 13 skipped (trace).
- `ruff check .`: all checks passed. `mypy --strict pipeline/`: no issues in 64 source files.
- Not run locally: `tests/docs_check.py`, the full suite (only pytest, ruff and mypy were allowed in this window).
