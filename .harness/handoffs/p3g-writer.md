# Handoff: p3g-writer

## Goal
The writer fills a cast and a toon spec per scene in its single call, gives a word budget per scene, and `generate.write_spec` serves p3g-respec.

## Status
Done locally and committed, not pushed. CI has not run.

## What changed (and why)
`pipeline/script/generate.py` only:
- Writer schema: top-level `cast` and flat toon fields per scene. The painted and diagram fields, their prompt rules and their cleaning code are gone.
- Prompt: spec rules (`_SPEC_RULES`), plus `TARGET_SCENES` scenes with a word count each, derived from constants. This is the fix for weekly-scripts run 48398431452.
- Cleaning in code: bad cast members, members, beats, counter, grid and locate are dropped. A scene that cannot be a `ToonScene` raises `GenerateError` after the one call.
- An empty or missing cast gives the old no-cast shape (empty `visual.data`), until p3g-retire.
- `write_spec(script, source)`: one call, changes only `cast` and `visual.data`.
- `rewrite_line`: the prompt names the scene's cue words.

## Decisions made
- Cleaning reuses validate's private rules (`_text_problem`, `_word_key`, `_item_text_problems`, `_value_problem`, `_place_names`), so writer and validate cannot drift apart. `validate.py` is outside this task's paths, so they were not made public.
- The schema has no `maxItems` on the toon arrays. The caps are in the prompt and enforced in code.
- A repeated member id in a scene keeps the first.

## Tried and abandoned
none

## Known risks
- No real Gemini call has used this schema or prompt. The schema is larger than before (more enums per scene), so Gemini could reject it or slow down. The output also grows by about 4,000 characters a script.
- Whether 16 words a scene lifts scripts over the 137-word minimum is unproven until a weekly-scripts run.
- The batch's second writer attempt still resends the same prompt (lessons 2026-12-10, second half of the rule). `batch.py` is outside these paths.
- Cue and counter cleaning does not check that a counter or label matches the cited facts. That is p3g-batch.

## Next step
Gate 2 review, then a draft PR for CI. p3g-batch follows in the same wave.

## Docs
- Updated in code: `generate.py` module and function docstrings.
- Owed at close-out: spec.md (`TARGET_SCENES`, `LOOP_LINE_WORDS`, the 115-word scene budget, writer cast and spec fields), PRD.md writer row (R23), workflow.md Phase 3g status, CLAUDE.md Status.
- Owed at close-out: lessons.md 2026-12-10 "weekly writer wrote nothing" has its regression test, `test_prompt_gives_a_word_budget_per_scene` (new entry, old ones are not edited).
- Owed at close-out: PRD.md R21c.1, R21c.2 and R21d.1 marked superseded by R23.4 for the writer (their batch and PR-body parts stay until p3g-batch and p3g-retire).
- Owed to the CSO at the next refresh: the new writer and write_spec prompt shapes (Gate 2 note).
- Owed to the backlog or p3g-batch: change the prompt on the batch's writer retry.

## Evidence
- Red first: `LOOM_TASK=p3g-writer pytest tests/script/test_generate_toon.py` failed on the old writer with `extra_forbidden` on the toon fields.
- After: the same file, 42 passed.
- `LOOM_TASK=p3g-writer pytest tests -m "not heavy"`: 2553 passed, 175 skipped, 31 deselected. `test_batch_toon.py` and `test_respec.py` still skip (their tasks are not built).
- `mypy --strict pipeline/`: no issues in 35 files.
- `ruff check pipeline/script/generate.py`: clean (the file is named because `ruff check .` lints nothing from a worktree).
- `pytest .harness/tests`: 90 passed. `python tests/docs_check.py`: passed.
