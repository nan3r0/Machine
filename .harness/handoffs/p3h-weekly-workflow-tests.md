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
  each new job that exists, artifacts, which jobs run per mode and after a failure or a timeout, with job
  outputs both 'true' and empty; no `continue-on-error`, GITHUB_ENV, GITHUB_PATH or actions/cache where
  they could hide or carry something; no text around a condition. 15 bad edits of the real workflow and
  5 bad conditions in the finished set of jobs are permanent cases.
- `tests/test_weekly_repaint.py` (new, p3h-repaint's, so it skips until that task is active or done): the
  shell contract of repaint mode. `tests/visuals/test_repaint.py` gains the list and flag-order cases.
- The shell runner `run_job` honours `if:` on jobs and steps, takes forced job results and resolves
  `needs.<job>.result`. `test_weekly_images.py` and `test_weekly_keys.py` check that the PR opens after a
  failed paint or key check by working it out, in the modes they were written for.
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
5. `critic-final` always runs after a critic, and `open-pr` needs its `weekly-final`. If a skipped
   critic-final counted as "nothing to redo", failed final frames would let unjudged scripts through.
   This narrows the plan's "only for redone scripts"; the critic still judges only those.
6. Once the critic exists, a failed paint or key-check job (not a flag) means no PR. This reverses today's
   "the PR opens anyway", which stays tested until p3h-workflow-a: unchecked sprites and unjudged scripts
   must not pass.
   Tested since the security review: after a failed or timed-out paint or key-check neither the five shot
   jobs nor open-pr run.
7. The frames jobs may install pytest with validate's exact line, to re-check the queue (P2-4).
8. Mode order when several inputs are on: repaint, then shots, then respec.

## Tried and abandoned
- Substring checks on the new conditions: `(...) || !cancelled()` passes them.

## Known risks
- `condition` reads only the syntax in its docstring and raises on the rest. Every job output is tried as
  'true' and as empty, all jobs alike, not in mixed combinations.
- Owed before p3h-workflow-a starts (list in YAML 15): shell tests for the copy step in all five shot
  jobs, the shots-mode copy rule, dropped scripts, and the P2-4 comparison ruled there.
- For p3h-cso: hostile code in key-check can still overwrite weekly-images after a successful paint.
  Accepted for now; the later fix is to download by artifact id.
- For p3h-cso: `generate` restores a pip cache beside GEMINI_API_KEY. Its installs are hash-checked. The
  new cache rule exempts that one step.

## Next step
Merge this with p3h-repaint (0870bd0). Before launching p3h-workflow-a, write the tests YAML 15 lists as owed.

## Docs
- lessons.md (close-out): a contracts task that adds a workflow job or input runs the older workflow tests
  against a scratch version of it and widens them in the same PR.
- lessons.md (close-out): an `if:` with a status function drops the default needs gate; test which jobs run,
  not the text.
- docs/threat-model.md (p3h-cso): P2-4 after p3h-workflow-a; the repaint and shots modes.
- docs/runbook.md: how to dispatch a repaint (p3h-repaint close-out) and shots (p3h-workflow-a close-out).

## Evidence
- `ruff check .` and `mypy --strict pipeline/`: clean. `python tests/docs_check.py`: passed.
- Full suite on Windows, on the final files: 3165 passed, 310 skipped (heavy, unbuilt tasks, Linux shell tests).
- Scratch copies of the tree (not committed) with the workflow as it is, a p3h-repaint sketch, and a sketch
  with both tasks. Under WSL, shell tests included, the seven always-run weekly files: 143 passed, 0 skipped,
  in each. `tests/test_weekly_repaint.py`: 48 passed on both sketches, 15 failed on today's workflow.
- 23 bad variants of the finished sketch each fail `tests/test_weekly_modes.py::test_acceptance`, and 15 bad
  edits of the repaint shell steps each fail at least one case of `tests/test_weekly_repaint.py`.
- Against the real p3h-repaint code (0870bd0) with these tests: the eight weekly files under WSL 191 passed,
  0 skipped; `tests/visuals/test_repaint.py` on Windows 17 passed.
- The both-tasks sketch leaves out the P2-4 comparison, which is owed.
