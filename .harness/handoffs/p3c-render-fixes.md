# Handoff: p3c-render-fixes

## Goal

Fix two M1 visual QA findings: the black jagged strip at the right edge of ripples shots below the calm top (compose._ripples), and the last scene's fog reveal ending before its overlay (router.plan_shots).

## Status

partial, awaiting CI. The light regression test passes locally. The acceptance test `tests/render/test_ripples_edge.py::test_acceptance` is heavy and skipped locally (no FFmpeg), so the ripples fix is unverified until CI runs it.

## What changed

- `pipeline/visuals/router.py`: in `plan_shots`, the reveal of the last span ends at `sp.end + SCENE_TAIL_S`, where `build_scenes_ass` ends its overlay. Other spans still end at `sp.end`. This matches the docstring the plan already wrote.
- `pipeline/render/compose.py`, `_ripples`: the lower clip now goes through gbrp at an aligned width. Before `format=gbrp` it is padded to 1120 px (the frame width plus at least RIPPLE_PX + 2 per side, rounded up to a multiple of `_GBRP_ALIGN` = 32), 20 px each side, and `fillborders=mode=smear` replicates the edge pixels into the pad. The two displacement maps are built at that width. After `format=yuv420p` it is cropped back to WIDTH at x = 20 (even), so it stays aligned with the untouched top in the overlay. The calm top still never goes through gbrp.

## Decisions made

- `_GBRP_ALIGN` lives in compose.py, not constants.py: it is a fact about the format conversion, not a tunable number (constants.py is also locked). It sits next to `_ripples`, outside the "tuning" block.
- Aligned to 32, not the plan's 16. The suspected loss follows width mod 16. 1104 (16-aligned) would fail if the loss is coarser, for example mod 32 or 16 fixed columns, and each wrong guess costs a CI round. 1120 covers mod 16, mod 32 and a fixed loss of up to 20 columns for one extra 16 px of work.
- Edge replication rather than a colour pad, per the plan: a coloured pad would be pulled into view by the displacement.
- No light filter-graph test, as the plan decided: the cause is unconfirmed, and the locked pixel test is the check.

## Tried and abandoned

none

## Known risks

- The cause is reasoned, not reproduced. If CI still shows the strip, the conversion loss is not width-alignment related (or is larger than 20 columns), and the cause must be found from the CI frame.
- The maps now start 20 px further left in frame terms, so the ripple pattern sits slightly shifted against older renders. Harmless, but visual QA may notice it differs.
- Security: the filter graph is built only from constants and ints, and FFmpeg is still called with an argument list (no shell).

## Next step

Owner pushes the branch and opens a (draft) PR so CI runs the heavy test. If it is green, the task goes to Gate 2 (Opus review, visual QA and security review), then the owner re-dispatches render.yml for M1. If it fails, paste the failure back here.

## Docs

None inside paths_allowed. At close-out (from the plan):
- workflow.md: the p3c-render-fixes row becomes done with the PR number.
- architecture.md section 7: if CI confirms the cause, add that the yuv/gbrp round trip on a width that is not a multiple of 16 lost the right columns.
- lessons.md: if CI confirms the cause, add a rule that a format round trip at 1080 px wide is checked at the frame edges.

## Evidence

- `LOOM_TASK=p3c-render-fixes PYTHONPATH=. pytest -q` on test_reveal_tail, test_ripples_edge, test_router, test_compose_motion, test_compose_stills: 31 passed, 5 skipped (heavy).
- Full suite (`LOOM_TASK=p3c-render-fixes PYTHONPATH=. pytest -q --tb=short`): 2264 passed, 121 skipped.
- `ruff check pipeline/render/compose.py pipeline/visuals/router.py`: all checks passed. `mypy --strict pipeline/`: no issues in 34 files. `python tests/docs_check.py`: passed.
