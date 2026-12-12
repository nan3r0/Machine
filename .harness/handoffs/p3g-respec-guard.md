# Handoff: p3g-respec-guard (implementer)

## Goal
Refuse a respec on a Gemini quota day of the writer, read as the Pacific date (`.harness/handoffs/p3g-writer-retry-plan.md`, "Respec quota guard").

## Status
done. Committed, not pushed. CI has not run yet.

## What changed (and why)
`pipeline/script/respec.py` only:
- `run` takes `now`, an aware UTC datetime, in place of the UTC date. It returns 1 before loading sources or calling Gemini when `now` minus either of `GEMINI_QUOTA_LAG_HOURS` falls on a day in `RESPEC_BLOCKED_WEEKDAYS`. The quota resets at midnight Pacific, so the UTC date let a batch and a respec share one quota day (2026-12-11).
- `main` passes `datetime.now(timezone.utc)`.
- The log line now says the Pacific quota day belongs to the writer.

## Decisions made
none beyond the contract.

## Tried and abandoned
A test runner script in the scratchpad: the lock hook blocks tasks from writing outside the project. Used a `python -c` shim instead.

## Known risks
- No weekly-scripts or respec dispatch until p3g-writer-retry has merged too (mixed state, see the contracts handoff).
- The two-offset guard also refuses one harmless hour at each edge of a blocked day (accepted in the plan).

## Next step
Gate 2 review, then merge. Then the owner's real run once p3g-writer-retry is in.

## Docs
- Applied here: this handoff; the docstring of `respec.run` and `respec.main`.
- Owed at close-out:
  - docs/runbook.md: respec days in Pacific time (safe UTC windows: Sunday 08:00 to Tuesday 07:00, Thursday 08:00 to Friday 07:00).
  - spec.md numbers: `RESPEC_BLOCKED_WEEKDAYS` on the Pacific date, `GEMINI_QUOTA_LAG_HOURS`.
  - PRD.md: the respec row.
  - `.harness/backlog.md`: the respec weekday row.
  - CLAUDE.md Status.

## Evidence
- Before: `tests/script/test_respec_guard.py` and `test_respec.py`: 10 failed, 30 passed.
- After: the same two files: 40 passed.
- `pytest -m "not heavy" tests .harness/tests` with `LOOM_TASK=p3g-respec-guard`: 2680 passed, 158 skipped, 31 deselected.
- `ruff check pipeline/script/respec.py`: clean. `mypy --strict pipeline/`: no issues (36 files). `python tests/docs_check.py`: passed.
- Local runs need a shim: a stray `tests` package in site-packages shadows the repo's (lessons 2026-11-15). The shim registers `tests` in `sys.modules` with the repo path before calling `pytest.main`.
