# Handoff: p4e-batch-split-plan (Architect)

## Goal
Plan the owner's 2026-12-04 decision: Workflow A runs twice a week (Wednesday and Saturday 06:00 UTC) with 4 scripts each, about 3 days ahead of use, so a run fits the writer's free limit of 20 requests a day. Cadence stays one video a day (`daily_publish.yml` cron "7 14 * * *"). Smallest change, and check what two runs a week could break.

## Status
done (plan and contracts). Branch `plan/p4e-batch-split`, cut from `origin/docs/p3c-m2-criteria` (PR #277, not merged yet) so the PRD section 7 lines do not conflict. The task lists only `tests/test_batch_split.py`, `tests/script/test_batch.py` and `tests/test_weekly_workflow.py`, so `tests/conftest.py` skips them until the task is done and main stays green if this branch merges first. Still merge it right before or with the implementation: on its own it moves `SCRIPTS_PER_BATCH` to 4 while the Sunday cron and the next-Monday dates stay. Merge order: #277, this branch, p4e-batch-split.

## What changed (and why)
- `pipeline/constants.py` (locked): `SCRIPTS_PER_BATCH` 7 to 4. New `PUBLISH_LEAD_DAYS = 3`. `WRITER_MAX_CALLS_PER_BATCH` and `CHECKER_MAX_CALLS_PER_BATCH` are now `SCRIPTS_PER_BATCH * SCRIPT_ATTEMPTS` (8): left at 14, `_Budget.spare_writes` would let rewrites spend up to 14 logical calls, 28 HTTP requests, so the owner's 16 only holds with the caps derived. New `GEMINI_FREE_DAILY_REQUESTS = 20`. `FLUX_MAX_IMAGES_PER_BATCH` 56 to 32 (4 x 8). Comments that said 7 now name the constant.
- `tests/test_batch_split.py` (new): caps derived and `2 * cap <= GEMINI_FREE_DAILY_REQUESTS`; runs a week x batch size >= 7; Flux cap = batch x 8; acceptance also runs the cron test and the week-coverage test.
- `tests/script/test_batch.py`: counts use `SCRIPTS_PER_BATCH`; the exhausted regex reads "N of <batch>"; publish dates start `RUN_DATE + 3`; the Monday-rule test is replaced by `test_wednesday_and_saturday_runs_cover_every_day_of_the_week` (Wednesday run due Sat to Tue, Saturday run Tue to Fri, together all 7 days); the frozen-clock test keeps its UTC-versus-local intent with the new rule. One test compared flags against all 7 fixture sources instead of the written scripts; fixed.
- `tests/script/test_batch_qa.py`: the hand-derived budget arithmetic redone for 4 scripts and 8/8 caps (28 flags, writer 8, checker 8; checker-binds-first now patches the cap to 5, since 8 is the default and tested nothing).
- `tests/script/test_batch_stop.py`: the two error-run tests need 6 scripts in one batch, so they widen the batch and its caps with a `longer_batch` helper (monkeypatch).
- `tests/test_weekly_workflow.py`: `test_triggers` pins `[{"cron": "0 6 * * 3"}, {"cron": "0 6 * * 6"}]`.
- `.harness/tasks/phase4e/00_batch_split.yaml`: one implementer task, paths `pipeline/script/batch.py` and `.github/workflows/weekly_scripts.yml`.
- Docs (below) and `workflow.md` (status row, Phase 4e wave).
- `.harness/locks.yaml` unchanged: `tests/**` and `pipeline/constants.py` already cover every contract path touched.

## Checked: what two runs a week could break
- Collision (finding, owner decision O1 below): `sources.unused_sources` reads only `main`'s `queue/`. If Wednesday's scripts PR is still open at Saturday 06:00 UTC, Saturday picks the same first 4 unused sources, writes the same ids and opens a PR that conflicts with Wednesday's on merge, after spending that day's Gemini and Flux budget. Weekly runs had 7 days to merge; now there are 3.
- Branch name `scripts/<UTC date>`: Wednesday and Saturday differ, no clash. A hand run on a cron day still fails at push (existing behaviour, unchanged).
- Paint job `rm -rf queue/images`: clears only its own throwaway checkout so earlier paintings stay out of the artifact. It never touches main or another run's branch. Safe.
- Paint "Collect the new scripts": untracked files against main, so only this run's scripts. Safe with an unmerged earlier PR.
- Concurrency group `weekly-scripts`: the runs are 3 days apart; no change.
- One Flux job per UTC day (lessons.md 2026-11-29): Wednesday and Saturday are different UTC days and only `weekly_scripts.yml` holds the Cloudflare secrets, so the crons hold it. The Gemini day resets at midnight Pacific, so the Wednesday 06:00 UTC run counts against Tuesday's Gemini day and Saturday's against Friday's. The runbook now says no hand run on Tuesday, Wednesday, Friday or Saturday.
- `pick.next_script`: oldest due first by (`publish_after`, id), already-recorded scripts skipped. A buffer of extra scripts and a doubled Tuesday are harmless; they drain in date order.
- `publish_after`: the old rule (next Monday after the run) gave both runs the same Monday, so Mon to Thu got two scripts and Fri to Sun none. `PUBLISH_LEAD_DAYS = 3` gives Wednesday Sat to Tue and Saturday Tue to Fri.
- `weekly_audit.yml` (cron Monday 05:23) has no assumption about the scripts batch. No change.
- Sources: 14 seeded sources at 8 a week run out on the 4th run. Runbook and R18 now say about 16 every two weekends.
- PR body cap: 4 scripts is well under the 7-script worst case; `test_seven_scripts_at_every_cap_fit_the_pr_body` still passes (name kept: workflow.md links it).

## Owner decisions needed
- O1, collision guard. Default (in the docs now): runbook rule, merge or close each scripts PR before the next run, and close the newer PR if a duplicate opens. Option: a `guard` job before `generate` that fails while an open PR's head starts with `scripts/`. It needs `pull-requests: read` and `github.token` in a non-write job, which `tests/workflow_rules.py` forbids today, so it widens a locked allowlist and needs a CSO look. Not built unless asked.
- O2, lead days. Default 3 (`PUBLISH_LEAD_DAYS`), from "about 3 days ahead of use". A run's first script is due 3 days later, so its PR must be merged within about 3 days, the same window as O1.
- O3, buffer growth. 8 a week against 7 grows the queue by one a week with no cap. Harmless for pick; the owner may want to skip a run now and then.
- Carry-over F3 (backlog): `weekly-scripts` is active, so the new crons fire unattended once merged. Disable it until M2 is ready, or accept the next cron run as M2.

## Decisions made
- Caps derived from the batch size in constants rather than set to 8 by hand, so the next batch change cannot overshoot the free limit silently; the test pins `2 * cap <= 20`.
- Count tests use `SCRIPTS_PER_BATCH`; the QA lead's arithmetic tests keep literal numbers on purpose (they check hand-derived totals).
- PR title "Weekly scripts <date>" and the commit text keep the word "weekly"; renaming is cosmetic and not asked for.
- PLAN.md (product source of truth) still says a Sunday batch of 7: flagged below, not edited.

## Tried and abandoned
- A guard using `git ls-remote` for `scripts/*` branches with no token: merged branches stay unless auto-delete is on, and it breaks if the repo goes private. Dropped in favour of O1.
- Making `generate` read open scripts branches as used: a closed, unmerged branch would lock its sources for good. Dropped.

## Known risks
- With O1's default, a slow review still produces a duplicate PR; it fails safe (conflict on merge, nothing published twice: ids are equal and pick reads `main`).
- `GEMINI_FREE_DAILY_REQUESTS` is the writer's limit; the checker's free limit is assumed not lower.
- Local pytest here needs a temporary `tests/__init__.py`: a `tests` package in site-packages shadows the repo's. Not committed. CI is unaffected.

## Next step
Owner: merge #277, answer O1 to O3 (defaults stand if silent), merge this branch with the p4e-batch-split implementation. Orchestrator: launch p4e-batch-split (Sonnet, security review alongside Gate 2), on a branch from `plan/p4e-batch-split`.

## Docs
Done on this branch:
- PRD.md: R13.2 (Wednesday and Saturday), R13.5 (`SCRIPTS_PER_BATCH`), R18 (refill about 16), D5 caps note, the 2026-12-04 cadence line, and the new section 7 decision line.
- spec.md: scripts per batch row, model calls row (8 and 8, 16 HTTP), PR body row.
- architecture.md section 7: sources run-out and quota lines updated; new Phase 4e line for the unmerged-PR collision.
- docs/runbook.md section 5: two runs a week, 16 sources per refill, merge-before-next-run rule, no hand run on Tue, Wed, Fri or Sat.
- workflow.md: status row and Phase 4e wave.
Owed:
- PLAN.md :92 ("writes 7 scripts"), :219 ("Weekly script batch (Sunday)"), :262 ("next Sunday's batch"), :334 ("7 scripts per PR"): owner edits or approves, PLAN.md is the source of truth.
- CLAUDE.md Status and `.harness/status.yaml` at close-out.
- `.harness/backlog.md` F3: still open, now about the Wednesday and Saturday crons.

## Evidence
- `LOOM_TASK=p4e-batch-split pytest -q tests` (temporary `tests/__init__.py`): 7 failed, 2319 passed, 121 skipped. The 7 failures are the intended ones: `test_batch.py::test_a_full_batch_takes_the_first_sources`, `::test_wednesday_and_saturday_runs_cover_every_day_of_the_week`, `::test_main_uses_todays_utc_date` (publish dates still on the Monday rule: 2026-11-23 instead of 2026-11-25), `test_weekly_workflow.py::test_triggers` and `::test_acceptance` (cron is still "0 6 * * 0"), `test_batch_split.py::test_two_runs_a_week_cover_one_video_a_day` (1 run x 4 < 7) and `::test_acceptance`.
- Without `LOOM_TASK`: 2294 passed, 153 skipped, 0 failed (the three task files are skipped as pending), so main stays green.
- `test_batch.py::test_retries_use_the_writer_budget_so_lines_are_flagged` also failed at first; it was a test bug (compared against all fixture sources) and is fixed.
- `python tests/docs_check.py`: passed. `pytest -q .harness/tests`: 90 passed. `ruff check .`: clean. `mypy --strict pipeline/constants.py`: clean.
