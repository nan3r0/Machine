# Handoff: p3c-render-fixes-plan (Architect)

## Goal

Plan one implementer task, `p3c-render-fixes`, for the two bugs the M1 visual QA found on main (render.yml runs 47031596465 sample-65s and 47031654506 paint-demo), with locked regression tests.

## Status

done (plan). With LOOM_TASK=p3c-render-fixes, the router regression test fails on main's code as intended. The heavy ripples test is skipped locally (no FFmpeg). Its failure on main's code is expected but not shown: it runs only in CI on the task branch, where CI sets LOOM_TASK from the branch name. Without LOOM_TASK, both new tests skip until the task is done (tests/conftest.py), so merging this plan keeps main green.

## What changed

- `.harness/tasks/phase3c/22_render_fixes.yaml`: the task. Paths allowed are `pipeline/render/compose.py` and `pipeline/visuals/router.py`. The acceptance test is the heavy ripples test. The notes give both causes and a fix hint.
- `tests/render/test_ripples_edge.py` (new, heavy, the acceptance test): renders a flat grey painting with ripples for 3 s. At 1 s and 2 s and on three rows below the calm top, each of the 10 outermost columns on each side must stay within 16 luma steps of the mean of columns 30 to 49 in from that side. Columns are checked one by one, so a 2 to 3 px leftover strip still fails. The left side is checked too, because a padded fix could move the strip there. It reuses `render`, `still` and `GREY` from `test_compose_motion.py`.
- `tests/visuals/test_reveal_tail.py` (new, light): a percent overlay on the last scene must give `reveal.end == timings[-1].end + SCENE_TAIL_S`. It reuses the script helpers of `test_router.py`. The existing `test_router.py::test_percent_overlay_reveals_on_the_shot_holding_its_scene` still pins non-last scenes to `sp.end`. It is a separate file because conftest gates tests by the file's owning task: listing `test_router.py` under this task would skip that done suite on main.
- `pipeline/visuals/router.py`, docstrings only (the contract): `plan_shots` now says the last scene's reveal ends at its end + SCENE_TAIL_S, where build_scenes_ass ends its overlay. `Shot` now says reveals start inside the shot and that the last shot's reveal may end after the voice, where -shortest cuts it.
- `workflow.md`: adds wave 12b and an `open` row in the Phase 3c status table.
- `.harness/backlog.md`: the existing fog-tail row now links to the task, and a new high row covers the ripples strip.

## Decisions made

- Ripples cause (reasoned, not reproduced): the brief's guess does not fit the code. With `edge=smear`, displace clamps every sample to columns 0 to 1079, so a displacement of up to RIPPLE_PX = 3 cannot make 8 px of black. The strip starts exactly at the cut (672) and shows only on ripples shots. So it comes from the step only that branch takes on the lower crop: yuv420p to gbrp before displace, or gbrp back after it. 1080 mod 16 = 8, the width of the strip, and the jagged inner edge is that black band moved by the displacement.
- The FFmpeg sources were checked through a web fetch. The release/6.1 x86 yuv2rgb code (ubuntu-latest apt FFmpeg) has no gbrp path and no rounding to 16, so the generic swscale path is the suspect. That is not confirmed.
- No light filter-graph test for the ripples bug. With the cause unconfirmed, a graph test would lock in a guess. The pixel test is the only check of that bug, and it is the acceptance test.
- The fix hint asks for a pad to a width that is a multiple of 16, before format=gbrp, replicating the edge pixels, then a crop back at the same even offset. It is a hint only. A colour pad of RIPPLE_PX+2 (the brief's hint) would leave a thinner dark strip if the pad colour is pulled into view, and a 1090 px width would work only by luck if the loss follows mod 16.
- The fog tail follows the overlay (sp.end + SCENE_TAIL_S), as the brief says. compose needs no change: `_iris` checks only that frames > 0, and overlay ends with the main stream.
- Locks: `tests/**` already covers both test files, so `.harness/locks.yaml` is unchanged. `pipeline/visuals/router.py` is not locked. Its docstrings were edited here as the contract.

## Tried and abandoned

- Running the router test with plain `pytest` locally: a third-party `tests` package in this PC's site-packages shadows the repo's `tests/` namespace package, so every test that imports `tests.*` fails to collect. Tests were run with a one-line wrapper that maps `tests` to `./tests` first. This is local only; CI is unaffected.
- A local FFmpeg run in a container (Podman) to reproduce the strip: not done, because it would break the no-local-FFmpeg rule in all but name.

## Known risks

- If the real cause is something else, the hint is wrong but the locked pixel test still holds. The implementer can only see heavy results in CI.
- Flat grey hides a fix that shifts the lower part by a pixel against the calm top. The existing calm-top check in `test_compose_motion.py` and visual QA cover that.
- TOLERANCE = 16 luma steps on flat grey is a guess at x264 noise. If CI shows a clean render failing near the limit, raise it through CONTRACT_CHANGE.md.

## Next step

The orchestrator merges this plan branch, then dispatches `p3c-render-fixes` (Sonnet implementer, visual QA and security review). It hands off as partial, awaiting CI, until the heavy test is green. Then the owner re-dispatches render.yml for the M1 visual check.

## Docs

- workflow.md: the status row and wave line are done here. At close-out, change the row to done with the PR number.
- .harness/backlog.md: rows are done here.
- architecture.md section 7 (weak points): at close-out, add a line saying the yuv/gbrp round trip on non-multiple-of-16 widths lost the right columns, if CI confirms the cause.
- lessons.md: at close-out, if CI confirms the cause, add a rule that a format round trip at 1080 px wide must be checked at the frame edges.

## Evidence

- `LOOM_TASK=p3c-render-fixes pytest tests/visuals/test_reveal_tail.py tests/render/test_ripples_edge.py tests/visuals/test_router.py` (through the namespace wrapper): 21 passed, 1 failed, 1 skipped (heavy). The failure is `test_reveal_tail.py::test_acceptance`: `AssertionError: the last scene's overlay end`, `assert 9.600000000000001 == 11.600000000000001`. The reveal ends at the last word, not 2.0 s later.
- The same files without LOOM_TASK: 21 passed, 2 skipped (task not done), so main stays green.
- `ruff check` on the changed files: all checks passed. `mypy --strict pipeline/`: no issues in 34 files.
- `python tests/docs_check.py`: passed. `pytest .harness/tests`: 90 passed.
