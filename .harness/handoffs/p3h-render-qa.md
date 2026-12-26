# Handoff: p3h-render-qa (Architect)

## Goal
Contracts, locked tests and tasks for the visual QA findings on the antikythera test render (PR #436 plus
p3h-shots-fix and p3h-director-fix), and the Gate 1 timeout. The branch starts at architect/p3h-preview-fixes.

## Status
Done. Two implementer tasks follow.

## What changed (and why)
- `25_detail_xray.yaml` (p3h-detail-xray, renderer) and `26_director_counts.yaml` (p3h-director-counts, the
  prompt). No shared path, so they run in parallel, each after its own fix task.
- `schema.py`: ShotPlan allows two `many` shots in a row when their counts differ. Live now, tested in
  `tests/test_schema_shots.py`. spec.md section 3 says so.
- New locked tests, skipped until their task: `tests/visuals/shots/test_render_qa.py`,
  `tests/script/test_director_counts.py`.
- `test_preview_fixes.py` (owned by p3h-shots-fix): the whole ruler, end caps included, stays inside the safe
  edges.
- `test_moving.py`: one test reads SHOT_XRAY_SCAN_S instead of SHOT_XRAY_CLOSE_S, so that constant can go.
  `19_retire_tests.yaml` deletes it; `moving.py` still reads it today.
- `ci.yml`: the `check` job gets 75 minutes instead of 45.
- Comments in `constants.py` and `test_polish.py`, two lessons.md entries.

## Decisions made
1. **many twice.** Allowed when the counts differ, also three in a row (30, 35, 30). The same count again stays
   a repeat, whatever the subject or number text. The check of each count against its beat is unchanged. The
   prompt says the same, and asks for `many` whenever a beat counts things in range. No check forces that: a
   figure may be a year or a duration.
2. **Detail and captions.** The art is cut at TOON_FIT_BOTTOM along an inked edge and keeps its zoom and framing.
   The shadow ends over the captions. Shrinking the art to fit would make it a hero shot.
3. **Stair-steps.** The keyed masks are hard and the painted sprites measured are 583 to 730 px wide, not the
   900 px that PR #436 assumed, so 1.6 doubles them. A zoom low enough to avoid that is no close crop. One 1-2-1
   smoothing pass on the detail's own copy halves the wobble of an edge (0.54 to 0.28 px).
4. **Smoothing for detail only.** Smoothing every shot broke four locked tests (exact ink in test_look.py, the
   crack's ink line on a small sprite) and changes shots nobody complained about. A hero of a 600 px sprite
   is enlarged up to 1.3x and has much milder steps.
5. **xray.** The whole shell enters like any subject and only the scan shows the inner one. The test compares two
   different inner subjects: before the scan the pictures must be the same.
6. **CI time.** PR #436 added little of it. The timed-out run spent 42.5 of its 45 minutes in pytest, against 33
   on main in the same hour with 34 fewer tests. mypy on the same 59 files took 18 s against 13 s, so the
   runner was probably about a third slower (inferred). The lasting growth is on main: pytest took 25.6 minutes
   at 15:29 UTC and 33 at 18:51, while 247 skipped tests became active as Phase 3h tasks closed. The skipped
   tests of #436 and of this branch add to that. A speed-up (pytest-xdist) is a new dependency, so not here.

## Tried and abandoned
- Two smoothing passes: 1 px lines of the dial turn dotted.
- Rebuilding the sprite at twice its size with re-hardened masks: edges bead and it is more code.

## Known risks
- Merge order: PR #436, then this branch, then main into both fix branches. Do not merge this branch into a
  task branch directly: the scope check diffs it against main and would refuse the contract files.
- No test covers the "use it whenever a beat counts things" part of the prompt: Gate 2 reads it.
- The inked cut is a new edge in the picture. It looked right on the dial and the gear; visual QA judges it.
- FFmpeg and other heavy tests did not run here; CI runs them.

## Next step
Gate 2 of this branch, the merge order above, then the two new tasks once their fix tasks are done. Then direct
the script again (its two count beats can now show 30 and 35) and render.

## Docs
- Done here: spec.md section 3, lessons.md.
- At close-out: rows for both tasks in workflow.md, ids in status.yaml, CLAUDE.md Status.

## Evidence
- On both fix branches merged with this one, before new code: 24 of the tests in `test_render_qa.py` and
  `test_director_counts.py` fail; the rest are guards.
- With a scratch version of both tasks (thrown away): the shot, director, sprite and schema tests pass (358
  passed, 4 heavy skipped) and mypy is clean. Stills of the cut, the smoothed edges and an xray at five times,
  with the painted sprites, looked at.
- The ruler test fails on a9cb5fa (3 of 3) and passes on 773e854.
- This branch without `LOOM_TASK`: 3468 passed, 475 skipped (heavy, unbuilt tasks). `.harness/tests`: 90 passed.
  ruff, `mypy --strict pipeline/` and `tests/docs_check.py` clean.
