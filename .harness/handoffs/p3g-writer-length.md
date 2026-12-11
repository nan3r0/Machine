# p3g-writer-length

## Goal

Lock a per-scene word budget in the writer prompt contract (`tests/script/test_generate_toon.py`). The owner decided on 2026-12-10 that the prompt gives a scene count and a word count per scene, summing to `TARGET_WORDS` and derived from constants. This follows weekly-scripts run 48398431452, where all four scripts came in at 87 to 126 words.

## Status

done. The test is written and fails against today's prompt for the right reason. It skips until p3g-writer is done or is `LOOM_TASK`, like the rest of the file.

## What changed (and why)

- `pipeline/constants.py`: `TARGET_SCENES = 7` and `LOOP_LINE_WORDS = 20` after `HOOK_MAX_WORDS`, with a comment giving the arithmetic (143 - 8 - 20 = 115 scene words, about 16 a scene). This follows the ruling in the task YAML (session 1's CONTRACT_CHANGE.md was ruled on and removed).
- `tests/script/test_generate_toon.py`:
  - `test_prompt_gives_a_word_budget_per_scene`. Among prompt sentences (outside the data block) that mention "scene", one must hold the number `TARGET_SCENES`. Among those that also mention "word", the numbers left after dropping one `TARGET_SCENES` must give the scene budget: either one count times `TARGET_SCENES`, or `TARGET_SCENES` counts in a row, within `TARGET_SCENES - 1` words of `TARGET_WORDS - HOOK_MAX_WORDS - LOOP_LINE_WORDS`. No number is a literal.
  - Helpers `numbers` (whole integers only, so "3,219" and "2.5" are skipped) and `budget_fits`.
  - `test_acceptance` calls the new test. The module docstring has a contract line for it.

## Decisions made

- The scene-count check and the budget check may sit in different sentences, so the implementer can phrase it as "Write 7 scenes. Each scene narration is about 16 words." The budget sentence must still mention "scene" and "word".
- A per-scene count of 16 or 17 passes (112 and 119 against 115, tolerance 6). 15 and 18 fail.
- The test does not require the prompt to state `LOOP_LINE_WORDS`. The ruling's sketch does not ask for it. If the writer keeps long loop lines, a loop-line budget sentence is the next lever.

## Tried and abandoned

- A single `any(...)` with an inline lambda for the tolerance check. Replaced by a plain totals list, which reads more simply and needs no `noqa`.

## Known risks

- The "one count times `TARGET_SCENES`" branch accepts any number in a scene-and-word sentence. A stray 16 or 17 in such a sentence would pass it. Unlikely in today's prompt wording, and the scene-count assertion still has to hold.
- The test cannot prove the implementer derives the numbers from constants rather than typing 7 and 16. Gate 2 review has to check `generate.py` for that.
- Whether 16 words a scene actually brings Gemini's output above 137 words is unproven until a weekly-scripts run after p3g-writer merges.

## Next step

Gate 2 review of this test, then the p3g-writer implementer makes it pass by adding a sentence built from `TARGET_SCENES` and the derived per-scene count to the writer prompt.

## Docs

- `tests/script/test_generate_toon.py` module docstring: contract line added (this change).
- `pipeline/constants.py`: comment for the two new constants added (this change).
- `spec.md` numbers section: add `TARGET_SCENES` and `LOOP_LINE_WORDS` and the 115-word scene budget, at close-out.
- `PRD.md` writer criterion: the prompt gives a scene count and per-scene word count, at close-out.
- lessons.md: none from this session (the weekly-scripts entry comes from PR #337).

## Evidence

- `LOOM_TASK=p3g-writer .venv/Scripts/python.exe -m pytest tests/script/test_generate_toon.py -k "budget or acceptance or spec_rules"`: 3 failed, all with pydantic `extra_forbidden` on the toon fields. p3g-writer is not built, so `rules()` fails before reaching the prompt. This is expected for every test in the file.
- The assertion was checked against today's prompt by calling `write_script` with the plain `answer()` and running the test's helpers on the prompt: no scene sentence holds 7, so the first assertion fails ("the prompt names TARGET_SCENES scenes"). The only scene-and-word sentence holds `[143]`, which does not fit the budget. Sanity checks: `budget_fits([16])` and `budget_fits([16, 16, 17, 16, 17, 16, 17])` are True; `[20]` and `[143]` are False. `numbers("write 7 scenes of about 16 words each; 3,219 km and 2.5 s")` gives `[7, 16]`.
- Without `LOOM_TASK`: `.venv/Scripts/python.exe -m pytest tests -q -m "not heavy"`: 2431 passed, 297 skipped, 31 deselected.
- `ruff check` on both changed files: clean. `python tests/docs_check.py`: passed.
