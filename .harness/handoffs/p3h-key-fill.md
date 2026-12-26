# Handoff: p3h-key-fill

## Goal
Only green the background reaches from the image edge is background. Green inside a sprite's outline is fill,
and a sprite the background flooded through a gap is refused.

## Status
Done locally. Acceptance is not heavy. Gate 2, visual QA and CI are still to come.

## What changed (and why)
`pipeline/visuals/toon/sprites.py` only:
- `key` floods from the image edge (`_behind`, `_flood`), keeps enclosed tint opaque and reads its line mask
  from the undespilled luma.
- Residue also counts painted areas the background flooded (`_leak`).
- New last check `hollow`, `KeyReport.hollow_share`, and `load`'s error names it.
- `_grow`'s image is optional. `decode` is untouched.

Started from the Architect's scratch patch. Differences: the flood is computed once and passed to the leak
check (it was rebuilt from the same masks), `_grow` keeps its argument order, and `tinted` is computed once.

## Decisions made
None beyond the plan's rulings.

## Tried and abandoned
none

## Known risks
- A part of the body in exactly the background's green, behind a gap over 6 px, is cleared and not caught.
- True holes (ring, dish, small bubble) are filled.
- White detail drawn on green without ink is lost.
- A pale coat behind a gap over 30 px that fades softly is caught only when most of the body is lost.
- p3h-shots-polish edits the same file and merges first. A trial merge with its task branch has one conflict
  in `sprites.py`: keep the five-item `CHECKS` (with `hollow`) and add its `_FFMPEG_ALIGN` and comment below.
  `.harness/backlog.md` also conflicts, between that branch and the Architect's base commit.
- main already has PR #422. Its `clever-hans/teacher.jpg` fails border, residue and hollow, while the sprite it
  replaced passes with this code, so restoring the old file may save a repaint. Its sun-beam still fails too.
- For visual QA: on the PR #422 orbiter the gap between the dish strut and the body is filled as well as the
  dish (true-hole ruling).

## Next step
Gate 2 and visual QA, then merge after p3h-shots-polish and run the key check on main's `queue/images`.

## Docs
- None inside `paths_allowed` beyond the docstrings. spec.md, PRD.md, architecture.md, PLAN.md and `docs/` do
  not describe the key checks.
- Close-out: CLAUDE.md Status, and p3h-retire should depend on this task (see the plan handoff).

## Evidence
- `LOOM_TASK=p3h-key-fill`: `ruff check .` and `mypy --strict pipeline/` clean, `tests/docs_check.py` passed.
- `test_key_fill.py` 35 passed. `tests/visuals/toon` 306 passed, 4 skipped. `tests/visuals/test_repaint.py`
  with `tests/visuals/shots` 40 passed, 80 skipped (run without LOOM_TASK). `.harness/tests` 90 passed.
- Full suite: 3239 passed, 314 skipped (heavy tests and tasks not done). It ran before `_dilate` moved down
  the file and one docstring reflow; ruff, mypy, docs check, the key, sprite and preflight tests (93 passed,
  2 skipped) and the 66-sprite run were repeated on the final code.
- Tasks done on main but not in this base's status file were run one `LOOM_TASK` at a time (p3h-render,
  p3h-repaint, p3h-shots-b), over `test_sprites_ink_edge.py`, `test_repaint.py` and `tests/visuals/shots`:
  no failures.
- 66 painted sprites (the Architect's raw decodes): alpha, line mask and report identical to the reference
  patch; opaque, residue, hollow and verdicts match the plan's table in all 66 rows; no pixel opaque before is
  clear now; 8 go from fail to pass, none from pass to fail.
- `key` per 1024 px sprite, one at a time: median 0.75 s, 0.61 to 2.36 s (the worst is the PR #422 sun-beam).
- Cutouts, source beside cutout on magenta, in `out/qa/` (untracked). teacher and sun-beam of PR #422 fail as
  in the table.
