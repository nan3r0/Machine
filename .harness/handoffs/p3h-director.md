# Handoff: p3h-director (implementer, Phase 3h wave 3)

## Goal
Beat split, shot plan checks and the Gemini director: `validate.beats`, `validate.shot_problems`
(called from `validate.problems` for a script with shots) and `pipeline/script/director.py`.

## Status
Done. Full non-heavy suite: 3083 passed, 260 skipped (heavy tests deselected, CI only). The task's two locked test files pass locally (35 passed). Neither is
marked heavy. Branch `task/p3h-director`, committed, not pushed.

## What changed (and why)
- `validate.beats`: sentences of the narration minus the loop line from `sentence_pauses(.., 0, 0)`, each
  joined to the next until its words x `TOON_DRY_WORD_S` reach `BEAT_MIN_S`; a short tail joins the beat
  before it. Ranges are word spans of `narration_words()`.
- `validate.shot_problems`: beat count, locate place against world.json and `TOON_PLACE_MAX_CHARS`,
  `start`/`end`/`number` (length, the shared text rules, no ASS braces or backslash, whole-word presence in
  the beat after `spell_numbers`), and the same cast id twice in xray, versus, cause and crack.
- `validate.problems`: a script with shots gets the cast rules plus `shot_problems` and skips the ToonScene rules.
- `director.py`: `schema()` and the per-kind prompt lines are derived from the shot models in `schema.py`
  (no second list to drift); `parse` builds each shot from its own kind's fields only and revalidates the
  whole Script from JSON (the models are strict, so python-mode dates fail); `direct` retries once with the
  first reason; `redo` sends the plan and the failed verdicts, no retry.

## Decisions made
- Reasons are the first pydantic message or first shot problem, clipped to `REASON_MAX_CHARS`. The log line
  names the script id and attempt count only, never the reason (it can echo answer text).
- A plan with the wrong beat count returns only the count problem from `shot_problems`, since per-beat
  checks would pair wrong beats.

## Tried and abandoned
- none

## Known risks
- The test run needs `tests/__init__.py` locally here: a `tests` package in site-packages shadows the repo's.
  I made it untracked and did not commit it. CI is not affected.
- Prompt wording is untested against live Gemini; the first direct job run shows if the rules are enough.

## Next step
Gate 2 and security review (validate.py), then wave 3's p3h-look merges in parallel.

## Docs
- none beyond this handoff: spec.md, architecture.md and PRD.md already describe the contract.

## Evidence
- `python -m pytest tests/script/test_beats.py tests/script/test_director.py`: 35 passed.
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 56 files.
