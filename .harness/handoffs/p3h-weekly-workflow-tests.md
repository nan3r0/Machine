# Handoff: p3h-weekly-workflow-tests (Architect ruling on p3h-repaint's CONTRACT_CHANGE.md)

## Goal
Let the older locked tests of `weekly_scripts.yml` accept what p3h-repaint and p3h-workflow-a must add,
in one change, without loosening its security rules.

## Status
Done. Tests, two task YAMLs and this file only; no pipeline or workflow change.

## What changed (and why)
- `tests/test_weekly_workflow.py`: inputs may be `respec`, `repaint` and `shots`, each boolean and off by
  default, each arriving with its jobs. The jobs are the five of today plus `repaint-list` and/or all five
  shot jobs, nothing else. Every job but `open-pr` is read-only; `open-pr` runs no `-m pipeline` at all.
- `tests/test_weekly_hardening.py`: uses the same job list; `DOWNLOADS` names the new artifacts.
- `tests/workflow_rules.py`: `condition` works out a job's `if:`, with GitHub's default gate.
- `tests/test_weekly_modes.py` (new, owned by no task, so it always runs): secret placement, boundaries of
  each new job that exists, artifacts, which jobs run per mode and after a failure, and ten bad
  workflows that must be caught.
- YAMLs 14 and 15: the rulings, in their notes.

## Decisions made
1. CONTRACT_CHANGE.md items 1 to 5: approved. The tests contradicted owner answer 5 and the plan's jobs.
2. The same change for p3h-workflow-a: approved, with artifact names and folders fixed now.
3. "The report is lost when nothing is painted": rejected, not a bug. At the pinned upload-artifact v7.0.2
   commit, `src/shared/search.ts` takes the root from the search paths, and @actions/glob builds those from
   the patterns, not from the files found. Two paths are listed, so the root is always the workspace. No
   regression test added; `test_open_pr_without_paintings_still_opens_the_pr[report only]` already runs
   that layout.
4. New: conditions are evaluated, not searched for substrings. Both tasks need `!cancelled()`, which
   switches off the "needs succeeded" gate; the old checks would pass a paint job that ignores validate.
5. `critic-final` always runs after a critic and `open-pr` reads only its `weekly-final`. If a skipped
   critic-final counted as "nothing to redo", failed final frames would let unjudged scripts through.
   This narrows the plan's "only for redone scripts"; the critic still judges only those.
6. Once the critic exists, a failed paint or key-check job (not a flag) means no PR. This reverses today's
   "the PR opens anyway", which stays tested until p3h-workflow-a: unchecked sprites and unjudged scripts
   must not pass.
7. The frames jobs may install pytest with validate's exact line, to re-check the queue (P2-4).
8. Mode order when several inputs are on: repaint, then shots, then respec.

## Tried and abandoned
- Substring checks on the new conditions: `(...) || !cancelled()` passes them.

## Known risks
- `condition` reads only the syntax in its docstring and raises on the rest. Job outputs read as 'true'.
- Not covered by a locked test, left to Gate 2 and the security review: what `open-pr` commits in repaint
  mode, the copy rule in shots mode, that dropped scripts are absent from each uploaded script set, and scripts changed after validate (P2-4). Best as shell tests
  before each task merges.

## Next step
Merge this, then a fresh p3h-repaint session.

## Docs
- lessons.md (close-out): a contracts task that adds a workflow job or input runs the older workflow tests
  against a scratch version of it and widens them in the same PR.
- lessons.md (close-out): an `if:` with a status function drops the default needs gate; test which jobs run,
  not the text.
- docs/threat-model.md (p3h-cso): P2-4 after p3h-workflow-a; the repaint and shots modes.
- docs/runbook.md: how to dispatch a repaint (p3h-repaint close-out) and shots (p3h-workflow-a close-out).

## Evidence
- `ruff check .` and `mypy --strict pipeline/`: clean. `python tests/docs_check.py`: passed.
- Full suite on Windows, `pytest -q`: 3148 passed, 255 skipped (heavy, unbuilt tasks, Linux shell tests).
  Run once, before the last edits to `tests/test_weekly_modes.py`; the affected files were rerun after: 110
  passed, 93 skipped. `pytest .harness/tests`: 90 passed.
- Scratch copies of the tree (not committed), with the workflow as it is, with a p3h-repaint variant, and
  with a variant holding both tasks. The seven weekly test files under WSL, shell tests included:
  126 passed, 0 skipped, in each of the three.
- The workflow tests of `test_repaint.py` (1) pass on both variants; those of `test_shots_job.py` (2) pass
  on the variant with both tasks.
- Fourteen bad variants of the finished workflow each fail `tests/test_weekly_modes.py::test_acceptance`:
  secret in repaint-list, input in a run line, paint with a bare `!cancelled()`, unknown job, key in
  critic's job env, secret in frames, frames downloading to the checkout, write on direct, weekly-scripts
  merged over weekly-final, FFmpeg in critic, open-pr ignoring the critic, critic-final needing
  frames-final (default gate, and by name), pytest installed in direct.
- The variants are sketches: they show the rules can be met, not that the pipeline modules work.
