# Handoff: p3h-critic (implementer, Phase 3h wave 4)

## Goal
Implement `pipeline/visuals/critic.py` and `gemini.generate_json_parts` to their docstrings.

## Status
Done. `tests/visuals/test_critic.py`: 21 passed. No heavy test is involved. Branch `task/p3h-critic`, committed, not pushed.

## What changed (and why)
- `gemini.py`: `generate_json` and `generate_json_parts` both call one private `_generate`, which builds the request (key, thinking level, temperature, body) and sends it, so the two cannot drift. The only difference is whether `input` is a prompt string or a parts list.
- `critic.py`: `build_input` (instruction, then a "Beat i: text" part and an image part per beat, with `resolution`), `judge` (checks counts and JPEG magic and size before any request, one `generate_json_parts` call on `CRITIC_MODEL`, then strict answer checks). `beat` must be a real int in range and unique, the three questions must be real bools (`"yes"` fails), `reason` must be a string; any breach is `CriticError`. Verdicts come back in beat order. Reasons are stripped and clipped to `REASON_MAX_CHARS`, blank becomes "no reason given". The log line holds counts only.

## Decisions made
- The row count must equal the beat count, so a repeat or a missing beat fails even when padded by an extra row.
- Schema and instruction text live in `critic.py` as module constants (prompt text, not tuned numbers), ported from the spike with "frame" renamed "beat".

## Tried and abandoned
none

## Known risks
- The instruction wording is untested against live Gemini; the first critic job run shows it.
- Locally `tests/__init__.py` is missing and a `tests` package in site-packages shadows the repo. I used an untracked empty one to run tests and deleted it. CI is unaffected.

## Next step
Gate 2 and security review (`gemini.py`), then wave 4's shots-a merges alongside.

## Docs
none. spec.md and architecture.md already describe the critic.

## Evidence
- `pytest tests/visuals/test_critic.py tests/script`: 1413 passed, 46 skipped (the skips are not heavy tests of this task).
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 56 files.
