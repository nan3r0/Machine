# Handoff: p3c-statement-check

## Goal

Close threat model v4 finding P3c-1 and owner decision 5d (2026-12-03): the on-screen statement line is capped, number-checked against its scene's facts and shown in the approval PR body; a compare diagram keeps one unit across its two values.

## Status

done. All 25 tests in `tests/script/test_statement_check.py` pass (acceptance included); no heavy test involved. Needs the security review (batch.py builds the PR body).

## What changed

- `pipeline/script/validate.py`:
  - `_length_problems`: every scene's on_screen_text at most `ON_SCREEN_TEXT_MAX_CHARS`, any template ("scene N on_screen_text: X characters, at most 40").
  - `_diagram_problems`: the summed text checked against `DIAGRAM_TEXT_MAX_CHARS` now starts with every scene's on_screen_text. Message is "visual items and on_screen_text: ...".
  - `_item_problems`: a compare whose values all parse as `_COUNTER` must share one unit (new `_unit`: the "$" prefix and the `_COUNTER` letter group, exact case, the optional space ignored by the regex). A value that fails the format rule already gets its own message, so no unit message is added on top.
  - `problems()` docstring lists both rules.
- `pipeline/script/generate.py`:
  - `_FORMAT_RULES`: one sentence asking for on_screen_text in sentence case, at most `ON_SCREEN_TEXT_MAX_CHARS` characters (all templates, so it sits in the format rules, not the visual rules).
  - `_VISUAL_RULES`: one sentence asking for one unit across a compare's two values, with an example.
  - `_capped_diagrams(datas, statements)`: the running total starts at the statements' length, so diagrams are dropped in scene order and statements never are. Since `_diagram` already applies `_item_problems`, a mixed compare is dropped in code with no extra call.
- `pipeline/script/batch.py`:
  - `_statement_misses`: numbers of an on_screen_text (`normalise.numbers`) that no cited fact holds. Words are not checked.
  - `_check_visuals`: for a `DIAGRAM_TEMPLATES` script the statement misses lead that scene's entry in the one diagram flag; the text is kept. The flag prefix is now "diagram text not in the cited facts: " since it covers statements too (no test pinned the old wording).
  - `_script_section`: for a `DIAGRAM_TEMPLATES` script, a `Text: ` line with the statement as a compact code span right after the scene's narration line, only when the statement is not blank.
  - `pr_body` docstring lists the Text line and adds on_screen_text to the model-derived strings.

## Decisions made

- Statement numbers are checked with `normalise.numbers` directly rather than `exact.unsupported`, because the latter also checks proper nouns, which the task rules out.
- The statement cap lives in `_length_problems` next to the title and tag caps, as the task asked.
- Statement misses come before diagram misses within a scene's entry ("scene 3: 73, ..."), so a clipped reason keeps the drawn text's miss.

## Tried and abandoned

none

## Known risks

- Backticks in statements make their code spans longer than the compact 2 ticks the PR body arithmetic assumes; the existing tests have the same blind spot (noted in the plan handoff).
- A unit written in a label ("Slowest, m a minute") cannot be checked; known ceiling from the plan.
- Statements alone over `DIAGRAM_TEXT_MAX_CHARS` fail validate and cost a writer retry; the prompt cap should prevent it.

## Next step

Gate 2 review plus the security review (PR body). After merge, the CSO marks P3c-1 closed in threat model v4.

## Docs

- `docs/threat-model.md`: P3c-1 closed (CSO's file; v4 is on `task/p3c-cso`). Outside paths_allowed.
- `docs/runbook.md`: one line saying the PR body's "Text:" line is what the video shows on screen. Outside paths_allowed.
- CLAUDE.md Status: add p3c-statement-check as done at close-out.
- Docstrings in the three changed modules are updated here.

## Evidence

- `LOOM_TASK=p3c-statement-check pytest tests/script/test_statement_check.py`: 25 passed.
- `pytest tests/script .harness/tests`: 1176 passed, 18 skipped.
- Full suite (`LOOM_TASK=p3c-statement-check`): 2288 passed, 155 skipped.
- `ruff check pipeline/script/validate.py pipeline/script/generate.py pipeline/script/batch.py`: all checks passed.
- `mypy --strict pipeline/`: no issues in 34 source files.
- `python tests/docs_check.py`: passed.
- Local pytest runs through a wrapper that puts the repo's `tests/` in `sys.modules['tests']` (a stray site-packages `tests` package shadows it).
