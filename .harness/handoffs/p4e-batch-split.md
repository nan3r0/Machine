# Handoff: p4e-batch-split

## Goal
Run Workflow A twice a week (Wednesday and Saturday 06:00 UTC) with 4 scripts each, the first script of a run due `PUBLISH_LEAD_DAYS` (3) days after the run, then one a day.

## Status
done

## What changed (and why)
- `pipeline/script/batch.py`, `run`: `first_day = run_date + timedelta(days=constants.PUBLISH_LEAD_DAYS)`, replacing the next-Monday rule, which gave both weekly runs the same Monday. `run` docstring step 1 and `pr_body` docstring ("N of SCRIPTS_PER_BATCH: sources exhausted") updated to match.
- `.github/workflows/weekly_scripts.yml`: `on.schedule` is now `0 6 * * 3` and `0 6 * * 6`, in that order. Nothing else in the workflow changed.

## Decisions made
- none beyond the plan.

## Tried and abandoned
none

## Known risks
- Plan finding O1 stands: if Wednesday's scripts PR is not merged before Saturday's run, Saturday picks the same sources and opens a conflicting PR. Covered by the runbook rule for now (owner decision).
- F3 (backlog): `weekly-scripts` is active, so the new crons fire unattended once merged.

## Next step
Gate 2 review plus security review (workflow file and batch.py match the security trigger). Only the cron lines changed in the workflow: no new permission, secret, token use or job. The date change touches no input handling.

## Docs
none from this task. The plan branch already updated PRD.md, spec.md, architecture.md, docs/runbook.md and workflow.md. PLAN.md is done (PR #279). The orchestrator fixed the stale "all 7 scripts" in the `run` docstring (batch.py:60) after Gate 2. Owed at close-out: PRD R10.5 (line 86, "fewer than 7 unused sources" and "N of 7: sources exhausted" should name `SCRIPTS_PER_BATCH`), CLAUDE.md Status and `.harness/status.yaml`.

## Evidence
- `LOOM_TASK=p4e-batch-split pytest -q tests/test_batch_split.py tests/script/test_batch.py tests/test_weekly_workflow.py`: 32 passed.
- `LOOM_TASK=p4e-batch-split pytest -q tests`: 2326 passed, 121 skipped, 0 failed (temporary uncommitted `tests/__init__.py`, removed).
- `ruff check pipeline/script/batch.py`: clean. `mypy --strict pipeline/`: clean. `python tests/docs_check.py`: passed. `pytest -q .harness/tests`: 90 passed.
