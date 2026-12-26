# Handoff: p3h-detail-xray

## Goal
Visual QA findings on the antikythera test render: a detail off the captions with smooth edges, and an xray
that opens closed.

## Status
partial: awaiting CI (heavy tests and the full suite did not run here).

## What changed (and why)
- `look.py`: `tinted` and `put` take `smooth` (default False). `_smoothed` gives the premultiplied picture one
  1-2-1 pass before the mip chain is built, under its own cache key. The plain chain is unchanged.
- `posed.py`, `detail`: draws with `smooth=True`, clears rows from TOON_FIT_BOTTOM down and inks the last
  SHOT_LINE_PX rows above it.
- `moving.py`, `xray`: the whole shell enters like other subjects; only `_see_through` draws the inner one.
  The closing halves are gone.

## Decisions made
As in the task YAML. The inked band sits at fixed rows above the cut, not at the sprite's last drawn row.

## Tried and abandoned
none

## Known risks
- `SHOT_XRAY_CLOSE_S` is now unread; p3h-retire-tests removes it.
- The inked cut is a new edge in the picture; visual QA judges it.
- One smoothing pass reduces stair-steps but does not remove them; thin curved lines stay slightly rough.

## Next step
Gate 2 and visual QA, then CI.

## Docs
none (docstrings updated in the three files; workflow.md, status.yaml and CLAUDE.md Status at close-out).

## Evidence
- `LOOM_TASK=p3h-detail-xray pytest tests/visuals/shots`: 175 passed, 48 skipped (heavy, and
  test_preview_fixes.py, whose task is not in status.yaml).
- `LOOM_TASK=p3h-shots-fix pytest tests/visuals/shots/test_preview_fixes.py`: 46 passed.
- `ruff check .` and `mypy --strict pipeline/` clean.
- Stills looked at, with the painted antikythera sprites (JPEGs converted by Windows System.Drawing, not
  FFmpeg): detail centre and top of mechanism-dial plus a crop at the cut, and an xray of bronze-gear in
  crusted-lump at 0.1, 0.3, 1.0, 2.5 and 3.5 s. The cut and shadow end above the caption row. Stair-steps are clearly
  reduced; slight roughness remains on thin lines at 1:1, for visual QA to judge. The gear shows only behind the scan.
