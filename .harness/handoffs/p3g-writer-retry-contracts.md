# Handoff: p3g-writer-retry-contracts (test_author)

## Goal
Task 1 of `.harness/handoffs/p3g-writer-retry-plan.md`, approved by the owner on 2026-12-12 with O1 (about 70 s videos, 20 words a scene) and O2 (Gemini timeout 180 s, generate job limit 60 minutes). Lock the constants, contracts and tests for the writer length fix and the Pacific respec guard, and write the two implementer task YAMLs. No implementation.

## Status
done. The new tests fail today for the right reason; the rest of the suite is green.

## What changed (and why)
- `pipeline/constants.py`:
  - `SCENE_WORDS = 20` and `LOOP_LINE_WORDS = 8` (was 20). The scenes alone now carry the floor.
  - `WRITER_AIM_WORDS = TARGET_SCENES * SCENE_WORDS + HOOK_MAX_WORDS + LOOP_LINE_WORDS`, which is 156. It is derived, so code and tests share one total. `TARGET_WORDS` (143, the 65 s target) stays, because test_speech_rate locks it to PLAN.md.
  - `RESPEC_BLOCKED_WEEKDAYS = (1, 2, 4, 5)` on the Pacific date, plus the new `GEMINI_QUOTA_LAG_HOURS = (7, 8)`.
  - `GEMINI_TIMEOUT_S = 180` (O2).
- Docstrings (contract only, no code): `generate.write_script` (aim, SCENE_WORDS, the new `problem` parameter), and `respec.run` and `respec.main` (`now` datetime, Pacific guard).
- New `tests/script/test_writer_retry.py`, owned by p3g-writer-retry. It covers:
  - the budget carrying the floor;
  - the prompt naming SCENE_WORDS and WRITER_AIM_WORDS, and not TARGET_WORDS;
  - the second writer prompt carrying the first reason ("100 words");
  - the reason logged on "asking again";
  - the problem text cleaned and clipped;
  - `problem=None` leaving the prompt unchanged;
  - generate `timeout-minutes * 60 >= WRITER_MAX_CALLS_PER_BATCH * 2 * (GEMINI_TIMEOUT_S + GEMINI_RETRY_WAIT_S)`.
- New `tests/script/test_respec_guard.py`, owned by p3g-respec-guard. It has 10 refused and 8 allowed UTC times, including the boundaries (Sunday 07:59 and 08:00, Tuesday 06:59 and 07:00, Friday 06:59 and 07:00), and a frozen-clock `main` test (Sunday 03:00 UTC is Pacific Saturday).
- Edits to locked tests owned by done tasks:
  - `test_generate_toon.py`: removed `test_prompt_gives_a_word_budget_per_scene`, whose sum was the bug.
  - `test_generate.py`: no longer requires `TARGET_WORDS` in the prompt. The total moved to test_writer_retry.py.
  - `test_respec.py`: passes aware datetimes (`MONDAY` is Monday 12:00 UTC); the old UTC-weekday sweep is replaced by test_respec_guard.py.
  - `test_schema_toon.py`: checks the new blocked days and lags.
- Task YAMLs in `.harness/tasks/phase3g/`:
  - `07b_writer_retry_contracts.yaml` (this task).
  - `08_writer_retry.yaml`: `generate.py`, `batch.py` and `weekly_scripts.yml`. Security review applies.
  - `09_respec_guard.yaml`: `respec.py`.
  - The two implementer tasks share no path, so they can run in parallel.

## Decisions made
- The new tests live in two new files owned by the unbuilt tasks, not in the existing files. tests/conftest.py skips a whole file whose owner task is not done, so main stays green while the old files keep running.
- The plan's respec cases alone would pass against today's code once the constant changes (UTC and Pacific weekdays agree at 10:00 and 12:00 UTC). So the guard tests add times where the UTC day and the Pacific day differ (Sunday 03:00, Thursday 03:00, Tuesday 03:00, Friday 03:00), plus the boundaries and a `main` test.
- The O2 job-limit test is in test_writer_retry.py, because p3g-writer-retry owns the workflow edit.
- The bound covers writer calls only, as the plan's 50-minute figure does. Checker calls are short.
- No `locks.yaml` change: `tests/**` and `pipeline/constants.py` are already locked.

## Tried and abandoned
- Putting the new tests in test_generate_toon.py, test_generate.py, test_respec.py and test_weekly_workflow.py, as the plan named them. Those files belong to done tasks, so the new failures would turn main red. Assigning the files to the new tasks would skip all their other tests until those tasks were done.
- A budget check that accepted any number in a scene sentence. It passed against today's prompt, because the loop line's 20 times 7 is 140.

## Known risks
- `test_prompt_gives_a_word_budget_per_scene` finds SCENE_WORDS (20) by number in a sentence that mentions both scenes and words. Another 20 in such a sentence would also satisfy it.
- `test_problem_text_is_cleaned` accepts clipping either before or after cleaning: it needs 105 or more of the problem's characters and never more than 120.

- `test_no_problem_keeps_todays_prompt` asserts that "rejected" is not in a prompt with no problem. No prompt rule uses the word today. p3g-spec-writer's T8 rules must not use it either.
- Between this merge and the merge of both implementer tasks, main is in a mixed state:
  - `GEMINI_TIMEOUT_S` is 180 against a 30-minute generate job (worst case about 51 minutes).
  - The old UTC-date guard reads the new blocked days, so respec is also refused on UTC Tuesday and Friday.
  - The live prompt asks for 18 words a scene.
  - Rule: no weekly-scripts or respec dispatch until both implementer tasks have merged.

## Next step
The orchestrator merges this. Then it launches p3g-writer-retry and p3g-respec-guard in parallel. After that comes the owner's real run (plan, "How to verify with a real run").

## Docs
- Applied here: this handoff; the docstrings of `write_script`, `respec.run` and `respec.main`; the module docstrings of the changed tests.
- Owed at close-out:
  - spec.md numbers: SCENE_WORDS 20, LOOP_LINE_WORDS 8, WRITER_AIM_WORDS 156, GEMINI_TIMEOUT_S 180, RESPEC_BLOCKED_WEEKDAYS on the Pacific date with GEMINI_QUOTA_LAG_HOURS, generate job 60 minutes.
  - PLAN.md section 4: the writer aims at about 156 words, about 70 s (O1).
  - PRD.md: the writer and respec rows.
  - docs/runbook.md: respec days in Pacific time (safe UTC windows: Sunday 08:00 to Tuesday 07:00, Thursday 08:00 to Friday 07:00).
  - lessons.md: the 2026-12-12 entry from the plan handoff.
  - `.harness/backlog.md`: rows 101 and 103.
  - CLAUDE.md Status.

## Evidence
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues (36 files). `python tests/docs_check.py`: passed.
- `pytest -m "not heavy" tests`: 2588 passed, 160 skipped, 0 failed (with .harness/tests: 2660 passed, 178 skipped).
- `LOOM_TASK=p3g-writer-retry pytest tests/script/test_writer_retry.py`: 7 failed, 1 passed (the constants check). The failures are: the prompt lacks SCENE_WORDS; job limit 30 below 51 minutes; identical retry prompts; no reason in the log; `write_script() got an unexpected keyword argument 'problem'`.
- `LOOM_TASK=p3g-respec-guard pytest tests/script/test_respec_guard.py tests/script/test_respec.py`: 10 failed (the 8 cross-day times, `main`, acceptance), 30 passed.
