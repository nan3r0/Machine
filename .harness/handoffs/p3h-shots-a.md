# Handoff: p3h-shots-a (implementer, Phase 3h wave 4, round 2)

## Goal
Implement `pipeline/visuals/shots/posed.py`: hero, many (and `many_texts`), versus, cause, detail. Round 2
fixes the three blocking findings of review round 1.

## Status
Done. `tests/visuals/shots`: 10 passed, 49 skipped (heavy). No heavy test covers posed.py. Committed on
`task/p3h-shots-a`, not pushed.

## What changed (and why)
Round 1: `posed.py` only. Drawers draw through `look.put`, `draw.stroke` and `draw.disc`; text goes through
`ass_kit.text_event`. `many_texts` folds whitespace and line breaks in `number` to single spaces first.

Round 2 (all in `posed.py`):
- many: every copy is sized from the SHOT_MANY_MAX grid cell (4 columns x 3 rows) times SHOT_MANY_FIT, and
  the n copies are laid out in that grid (rows of 4, last row centred, rows centred on TOON_FOCUS y). Copy
  size no longer depends on n, so coverage grows with n (measured at t=2 s: 67k px at 2 copies up to 405k at
  12, strictly rising).
- Constants: `_STROKE`, `_OUTLINE`, `_MARK_AT` deleted; glyphs use SHOT_GLYPH_STROKE, SHOT_GLYPH_OUTLINE,
  SHOT_MARK_OFFSET. The entrance fall uses SHOT_ENTER_FALL_PX. Fit shares use SHOT_MANY_FIT,
  SHOT_VERSUS_FIT, SHOT_CROSS_SHARE. Cause arrow room and head use SHOT_CAUSE_ARROW_ROOM and
  SHOT_CAUSE_HEAD. SHOT_MARK_SIZE is now only the mark's px per glyph unit.
- versus: halves sit either side of TOON_FOCUS[0], each
  `min(FOCUS_x - SAFE_LEFT_PX, SAFE_RIGHT_PX - FOCUS_x) - SHOT_PAIR_GAP/2` wide (348 px). A side's width is
  `fit(sprite, half x min(SHOT_VERSUS_FIT, 1/reach), BOX_H)` where `reach = push(SHOT_REVEAL_S) x pop
  overshoot`. Measured with blob sprites at t = 0.2, 0.5, 1.4, 3, 5 s: left side x 169 to 503, right side
  x 577 to 911, so each stays in its half (left to 510, right from 570) with the cross drawn.
- Cheap non-blocking items: `_mark` checks the mark kind before the pop test; `_drop` takes the sprite and
  tint, so each cast id is looked up once (`_subject` is called once per subject); the many number is
  centred on the grid middle (`_GRID_X`, 486) instead of WIDTH/2; the cause shaft is drawn in head units so
  its stroke width stays the head's instead of growing with its length.

## Decisions made
- Hero starts at scale 0 (via `look.pop`), where the spike started at 0.6 + 0.4e. Kept: the locked test
  needs the first frame smaller than the settled one, and the pop already has its own overshoot.
- The pop overshoot (about 1.1) is derived once as the peak of `look.pop` (`_OVERSHOOT`), not typed in.
- versus uses `min(SHOT_VERSUS_FIT, 1/reach)`: with push 1.09 and overshoot 1.1, 1/reach is 0.834, so the
  inside-the-half bound is the binding one and SHOT_VERSUS_FIT (0.85) is only a cap.
- The cross is SHOT_CROSS_SHARE of the settled width; with its stroke and outline it reaches 0.49 of the
  subject width, so it stays inside the subject's own reach.
- Glyph shapes and the focus shares stay module data.

## Tried and abandoned
- A new regression test for many coverage and versus halves: the only path allowed is `posed.py`, and
  `tests/visuals/shots/test_posed.py` is locked, so no unlocked test file fits. Skipped; the numbers above
  were measured with an ad hoc script (not committed).

## Known risks
- Many copies at SHOT_MANY_FIT 0.9 can pass their cell by a few px once the push exceeds 1/0.9 (after about
  3.7 s) or at the pop overshoot; the locked test only checks the safe area at 2 s (within 10 px). The
  Architect's constant would need to drop to cover it.
- Visual QA was on blob sprites only; real painted sprites are unseen.
- Locally a `tests` package in site-packages shadows the repo; I used a temporary empty `tests/__init__.py`
  in round 1 and removed it. CI is unaffected. Round 2 ran fine without it.

## Next step
Round 2 Gate 2 review on `git diff <round-1-sha>..HEAD`; then p3h-shots-b and p3h-render wire these drawers
(many_texts is the Texter for many).

## Docs
none.

## Evidence
- `pytest tests/visuals/shots -q`: 10 passed, 49 skipped. `ruff check .`: clean. `mypy --strict pipeline/`:
  no issues in 56 files.
- Ad hoc measurement: many area at t=2 s for counts 2 to 12 rises every step; versus pixel extents listed
  above.
