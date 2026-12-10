# p3g-writer-length

## Goal

Lock a per-scene word budget in the writer prompt contract (`tests/script/test_generate_toon.py`). The owner decided on 2026-12-10 that the prompt gives a scene count and a word count per scene, summing to `TARGET_WORDS` and derived from constants. This follows weekly-scripts run 48398431452, where all four scripts came in at 87 to 126 words.

## Status

blocked: waiting on the CONTRACT_CHANGE.md ruling. No test written.

## What changed (and why)

- `CONTRACT_CHANGE.md` (new). No constant in `pipeline/constants.py` gives a target scene count, and the loop line has no word budget. The task says a new number needs a CONTRACT_CHANGE.md, not a literal in the test. The file proposes `TARGET_SCENES = 7`, asks the owner whether the scene budgets sum to `TARGET_WORDS` minus hook and loop line (which needs a `LOOP_LINE_WORDS` constant) or to `TARGET_WORDS` alone, and sets a rounding tolerance of `TARGET_SCENES - 1`. It also sketches the test.
- `tests/script/test_generate_toon.py`: unchanged.

## Decisions made

- Stopped at the contract question instead of guessing a scene count.
- Proposed 7 scenes, the shape of sample-65s, the approved 65 s reference.

## Tried and abandoned

- A test with no constant that parses whatever scene and word numbers the prompt states and checks only the arithmetic against `TARGET_WORDS`. Abandoned: it passes if the implementer types `7` into `generate.py`, which breaks the "derived from constants" decision and the numbers-only-in-constants rule.
- Using `SCENES_MAX` as the scene count. Abandoned: it is a PR-body size cap (10), not a target, and gives about 14 words a scene against fixtures of 6 and 7 scenes.

## Known risks

- A keyword-only prompt check passes against today's prompt. Today's total-words sentence already has "scene", "word" and a number, so the eventual test must require the `TARGET_SCENES` number itself.
- On this machine, a stray `tests` package in the global site-packages shadows the repo's `tests` package. `pytest tests/script/test_generate_toon.py` fails to collect with "No module named 'tests.script'", even with `PYTHONPATH=.`. It is a local environment problem and does not affect CI. The next session needs a venv, or has to remove that package, to run these tests locally.

## Next step

The owner or architect rules on CONTRACT_CHANGE.md: the constant names and values, what the sum covers, and the rounding. Then a fresh test_author session adds the constants (or the architect does, since constants.py is locked), writes the test from the sketch, adds it to the module docstring and `test_acceptance`, and checks that it fails against today's prompt because the scene-count number is missing.

## Docs

- `tests/script/test_generate_toon.py` module docstring: a contract line for the per-scene budget, added with the test once the ruling is in.
- `pipeline/constants.py` comment for the new constant or constants, with the arithmetic.
- `spec.md` numbers section and `PRD.md` (the writer criterion): the scene budget, at close-out.
- lessons.md: the weekly-scripts entry comes from PR #337. No new entry from this session.

## Evidence

- `python -m pytest tests/script/test_generate_toon.py -q --tb=line -k "prompt or acceptance"`: collection error, ModuleNotFoundError 'tests.script'. `python -c "import tests; print(tests.__file__)"` points to site-packages. This is the environment problem above.
- Fixture shapes, by `python -c`: paint-demo has 6 scenes of 21, 23, 20, 36, 16 and 29 words, an 11-word hook and a 20-word loop line. sample-65s has 7 scenes of 21, 20, 20, 13, 21, 20 and 25 words, a 7-word hook and a 20-word loop line.
- `grep TARGET_WORDS|SCENES` in constants.py: only `TARGET_WORDS`, `TIKTOK_WORDS`, `HOOK_MAX_WORDS` and `SCENES_MAX`. No scene-count target.
- ruff and docs_check were not run: no Python file changed.
