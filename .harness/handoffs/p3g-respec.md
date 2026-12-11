# Handoff: p3g-respec

## Goal
A `respec` dispatch of Workflow A gives approved scripts without a cast a toon spec, and opens a PR for approval.

## Status
Partial. Built and committed, not pushed, CI has not run. One locked test cannot pass as written (`CONTRACT_CHANGE.md`).

## What changed (and why)
- `pipeline/script/respec.py` (new): one `generate.write_spec` call per candidate, refused unless only `cast` and `visual.data` changed and `validate.problems` accepts it, then the batch's spec fact check and `batch.pr_body`.
- `.github/workflows/weekly_scripts.yml`: `respec` dispatch input, mode chosen in shell, the shared copy step lets a script with no cast change only in `cast` and `visual.data` (compared with jq), paint also takes modified scripts, open-pr takes sprites of respecced scripts and pushes `respec/<day>-<run id>`.

## Decisions made
- A source must match the topic and hold every cited fact, so the fact check cannot hit a missing id.
- Each result is written as soon as it is accepted, so a later failure does not lose a paid call.
- The `respec/` branch carries the run id, because a second dispatch on the same day would otherwise fail on push.
- `respec.py` uses `batch._flag` and `batch._check_toon`. `batch.py` is outside this task's paths, so they were not made public.

## Tried and abandoned
- A Python script in the scratch folder to apply the YAML edits: the lock hook blocks tasks from writing there. Used Edit.

## Known risks
- No real Gemini call has used the spec prompt.
- Candidates are the first 4 by name. A script that fails every time keeps its slot, so 4 of those would block the rest.
- A second dispatch before the first respec PR is merged picks the same scripts again and spends the same calls.
- Respec also changes approved scripts that were already published if the ledger has them, apart from `sample-65s`. None are today, as go-live has not happened.

## Next step
Architect rules on `CONTRACT_CHANGE.md`. Then Gate 2, security review and a draft PR for CI.

## Docs
- Updated in code: `respec.py` docstrings, workflow comments.
- Owed at close-out: docs/runbook.md. How to dispatch with `respec` on: not on Wednesday or Saturday UTC, merge the PR before dispatching again, repeat until a run fails with nothing to respec (that red run is expected).
- Owed to the CSO: docs/threat-model.md. In respec mode the copy step accepts edits to approved scripts that had no cast, there is a new `respec/` branch prefix, and the copy step depends on the runner's jq.
- Owed at close-out: spec.md and architecture.md (Workflow A respec mode), PRD.md (R23 respec row), workflow.md Phase 3g status, CLAUDE.md Status.
- Owed at close-out: `.harness/status.yaml` needs p3g-writer, p3g-batch and p3g-respec, or their tests skip without `LOOM_TASK`.

## Evidence
- `LOOM_TASK=p3g-respec pytest tests -m "not heavy"`: 2541 passed, 187 skipped, 31 deselected. The workflow shell tests skip on Windows.
- Workflow shell tests (`test_weekly_*.py`) in WSL Ubuntu with a small stand-in for pytest, since pytest is not installed there: 93 ran, 1 failed, the one in `CONTRACT_CHANGE.md`. CI still has to run them for real.
- `mypy --strict pipeline/`: no issues in 36 files.
- `ruff check pipeline/script/respec.py`: clean.
- `pytest .harness/tests`: 90 passed. `python tests/docs_check.py`: passed.
- Round trip of the 6 real approved scripts through the schema changes nothing outside `cast` and `visual.data`, so the jq comparison holds on them.
- Not done: a red run of the new tests before the code.
