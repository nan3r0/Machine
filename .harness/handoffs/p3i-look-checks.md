# Handoff: p3i-look-checks (Phase 3i, wave 9)

## Goal
`checks.problems` reports the empty, set and place rules in the existing "beat N: rule: what" form
(`pipeline/visuals/board/checks.py`; tests in `tests/visuals/board/test_checks.py`).

## Status
done, awaiting Gate 2. See Evidence for the test counts. No CONTRACT_CHANGE.md. Committed on the branch, not pushed.
`test_render.py::test_build_of_tiny_passes_the_real_layout_and_checks` was not run (it belongs to p3i-look-captions,
which runs next).

## What changed (and why)
All in `checks.py`, three functions joined to `problems` after the critic frames (`RULES` and the docstring already
held the three rules):
- `_empty`: every frame is "shown" when a started non-scenery thing (cue at or before the frame's time) has a box
  meeting `seen(view)`; a run of unshown frames longer than `BOARD_EMPTY_MAX_S` (frames / FPS) is reported on the beat
  of its first frame with its length. Things whose station does not meet the view are skipped before they are drawn,
  and `any` stops at the first thing found.
- `_sets`: at `judged_at` of every plan beat, `screen(view)` must lie inside one scenery box. Plan beats are
  `range(len(scene.shows))`, not `scene.beats`: the clean scene has a closing beat 2 with no critic frame, whose
  glide frame would be flagged wrongly (first run, 24 tests failed on it).
- `_places`: for each place, frames from its done frame up to (not including) the first frame at or after the first
  cue later than its own of any other non-scenery thing (else to the last frame, included); the best focus (else box)
  larger side times the view zoom, counted only while the focus is wholly inside `seen(view)`, must reach
  `BOARD_PLACE_MIN_PX`. Because it measures the drawn focus, the real growing globe meets it without a camera zoom.

## Decisions made
- Run length in seconds is frames / FPS (a 45 frame run is 1.5 s), strictly over the limit.
- A scene whose last frame is past the final plan beat's critic frame is not touched by `set`.

## Tried and abandoned
none

## Known risks
- `_empty` prefilters by `Thing.station`; a thing whose box lies outside its station and inside the view would be
  missed, but `stray` already stops marks outside a station.
- `test_checks.py` takes about 4 minutes for the seven new and clean-scene tests alone; the whole file is slower
  (every `problems` call draws each thing each frame, and `empty` adds one draw per thing in view).

## Next step
p3i-look-captions, the first to run `test_render.py::test_build_of_tiny_passes_the_real_layout_and_checks`.

## Docs
- architecture.md section 7 (weak points): add the empty, set and place checks at close-out (already listed by
  p3i-look-contracts).
- CLAUDE.md Status: at close-out.
- No change to docs/DESIGN.md or the PRD from this task.

## Evidence
- `python -m pytest -q tests/visuals/board/test_checks.py`: 34 passed in 8 min 44 s (the six red tests and the globe
  test included). First run before the `_sets` fix: 24 failed, all on the closing beat's glide frame.
- `ruff check pipeline/visuals/board/checks.py`: clean. `mypy --strict` on checks.py: clean.
- Not run: test_render.py (owned by p3i-look-captions), test_layout.py (about 11 min; checks.py is imported by it, so
  CI and p3i-look-captions run it first against the new rules).
