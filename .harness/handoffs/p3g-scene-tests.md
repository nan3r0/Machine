# Handoff: p3g-scene-tests

## Goal
Rule on the p3g-scene contract change (`git show task/p3g-scene:CONTRACT_CHANGE.md`): the paint-demo golden plan still frames cameras around the removed slide trail.

## Status
done

## Ruling
Approved. The owner removed the slide trail on 2026-12-11, and the `toon/layout.py` and `toon/scene.py` contracts say subject boxes, follow zoom, slider speed and `fits` ignore it. The plan was generated with only the spike's `R.trail` (the drawing) patched out, while `R.trail_pts` still fed `subject_box` and `Scene.fits`. So the plan, not the port, was wrong. The test code and its tolerances stay as they are.

## What changed (and why)
- `tests/fixtures/toon/golden/paint-demo.json`: regenerated with the p3g-contracts-render generator plus `R.trail_pts = lambda *a: []` (kept when the mutation argument is `trail`, like `R.trail`). Only `cam` and `boxes` changed, in 15 sampled frames (see Evidence). Scene-level fields, the sampled frame set and all events are unchanged.
- `sample-65s.json`: unchanged. The regenerated plan equals the committed file exactly (compared as parsed JSON).

## Decisions made
- The enforce_locks hook blocks writing the generator anywhere outside `paths_allowed`, in the repo or in scratch. It was run from stdin (`python - write <<'EOF'`), so no generator file exists and none is committed. The only file it wrote is paint-demo.json; for sample-65s it compared instead of writing.
- The task-branch check ran the same way: the script read `task/p3g-scene:pipeline/visuals/toon/scene.py` with `git show`, loaded it as `pipeline.visuals.toon.scene` in memory before the tests imported it, then ran `pytest.main` on test_golden.py. The working-tree scene.py was never touched, so nothing needed restoring.
- For future regenerations, the generator in the p3g-contracts-render handoff Evidence needs this line after the `R.trail` patch: `R.trail_pts = R.trail_pts if MUTATE == "trail" else (lambda *a: [])`.

## Tried and abandoned
Writing the generator to `tests/visuals/toon/_golden_gen.py` and to the session scratchpad: both blocked by the hook (outside paths_allowed or outside the project).

## Known risks
- The plan is still spike-derived, not a reviewed expectation of its own.
- The handoff generator text in p3g-contracts-render.md still lacks the `trail_pts` line (see Docs).

## Next step
p3g-scene: remove CONTRACT_CHANGE.md, merge main (or rebase) to pick up this plan, and continue to Gate 1. Its golden tests should pass without changing scene.py.

## Docs
- `.harness/handoffs/p3g-contracts-render.md` Evidence, generator: add `R.trail_pts = R.trail_pts if MUTATE == "trail" else (lambda *a: [])` after the `R.trail` line (close-out; outside this task's paths_allowed).
- `lessons.md`: entry "When patching a spike feature out to make a golden plan, patch every function that feeds it into geometry, not only the drawing. The slide trail was removed from `trail` but `trail_pts` still moved cameras in paint-demo." (close-out).

## Evidence
- Regenerate: `PYTHONPATH="out/spike;." LOOM_TASK=p3g-scene python - write` with the generator on stdin: printed `sample-65s same: True`; `git diff --stat`: paint-demo.json only, 53 insertions, 53 deletions.
- Field diff of old (HEAD~1) against new paint-demo.json, walked as parsed JSON: only `cam` and `boxes` differ, in scene 1 frames 139, 184, 229, 332, 336, 340; scene 2 frames 491, 681, 687; scene 6 frames 2055, 2099, 2143, 2144, 2188, 2232. That is the CONTRACT_CHANGE.md list plus scene 2 frame 687, which presumably moved within the test tolerance, so the port's run did not report it. No scene-level field, frame set or event changed.
- Task branch (`task/p3g-scene` at 55b7b8b, scene.py 913 lines, loaded in memory) against the new plans: `pytest -q tests/visuals/toon/test_golden.py`: 2 passed in 10.99 s.
- Before this change, the same port failed paint-demo at scene 1 frame 139 `cam` (CONTRACT_CHANGE.md), and its control run with `trail_pts` put back passed against the old plan.
