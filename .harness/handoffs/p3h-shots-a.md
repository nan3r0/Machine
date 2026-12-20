# Handoff: p3h-shots-a (implementer, Phase 3h wave 4)

## Goal
Implement `pipeline/visuals/shots/posed.py`: hero, many (and `many_texts`), versus, cause, detail.

## Status
Done. `tests/visuals/shots/test_posed.py`: 10 passed. No heavy test is involved. Committed on
`task/p3h-shots-a`, not pushed.

## What changed (and why)
- `posed.py` only. Drawers draw through `look.put`, `draw.stroke` and `draw.disc`; text goes through
  `ass_kit.text_event`, which escapes with `escape_ass_text`. `many_texts` also folds whitespace and line
  breaks in `number` to single spaces before escaping (escape_ass_text leaves a raw newline alone).
- Hero ports the spike (drop-in with pop, push, mark glyphs outlined in the stroke colour). Check uses the
  light gold stop of `LOOK_TINTS["gold"]`.
- Many: grid of `ceil(sqrt(n))` columns inside SAFE_LEFT_PX to SAFE_RIGHT_PX, last row centred, stagger of
  `SHOT_ENTER_S / SHOT_MANY_MAX` per copy.
- Versus: each subject fits 85% of its half; the cross is 70% of the sprite width so it stays in its half.
- Cause: stacked vertically (cause top, effect bottom, the portrait frame); the arrow sits in a room of
  `SHOT_MARK_SIZE + 2 x SHOT_PAIR_GAP` between them, shaft grows then a head at the tip.
- Detail: zooms from hero size to `SHOT_DETAIL_ZOOM` over the entrance while sliding the focus part
  (a share of the sprite, module data) to TOON_FOCUS.
- Bad params raise `ToonError` (missing sprite or tint, unknown mark or focus); `look.tinted` raises for a
  bad tint name. `draw` clips, and no drawer passes an empty point list.

## Decisions made
- Glyph shapes, stroke ratios and the focus shares are module data. The entrance fall reuses
  `SHOT_MARK_SIZE` (170 px) instead of the spike's 220 so no number is new. Layout fractions 0.9 (many),
  0.85 (versus fit) and 0.7 (cross) are inline layout choices, not look tuning.
- Cast shot subjects are half-size in cause (325 px slots); a visual tweak would need a constant.

## Tried and abandoned
none

## Known risks
- Many's total coverage is not monotone in count (3 copies cover more than 5, cell sizes differ); the
  locked test only compares 2 against 6 and the cap.
- Visual QA was on blob sprites only (contact sheet, one still per kind at 1.6 s): looks right, but real
  painted sprites are unseen.
- Locally a `tests` package in site-packages shadows the repo; I made a temporary empty `tests/__init__.py`
  and removed it. CI is unaffected.

## Next step
Gate 2 review; p3h-shots-b and p3h-render wire these drawers (many_texts is the Texter for many).

## Docs
none.

## Evidence
- `pytest tests/visuals/shots/test_posed.py`: 10 passed. `ruff check pipeline/visuals/shots/posed.py`: clean.
  `mypy --strict pipeline/`: no issues in 56 files.
