# Handoff: p3g-validate

## Goal
`validate.problems` applies the toon rules to a script with a non-empty `cast`. A script without one keeps the painted and diagram rules until p3g-retire.

## Status
Done locally and committed, not pushed. CI has not run (it starts from a PR). Gate 2 not run.

## What changed (and why)
`pipeline/script/validate.py` only:
- `problems()` picks the toon checks or the old visual checks by `script.cast`. Length and text checks run for both.
- Cast size, id and prompt caps, and the usual text checks on prompts.
- Per scene: `ToonScene` parse, members in the cast, member, beat, count and grid caps, cues, locate place, counter value and label.
- Place names are read once from `assets/geo/world.json`, so the module docstring no longer says "no IO".

## Decisions made
- "Counter value, label and grid fill cite the scene" is read as: their problems name the scene. Validate does not match them against narration or facts. The locked tests accept values the narration never says, and PRD R23.4 gives fact matching to the batch (p3g-batch).
- A scene that is not a `ToonScene` gets one problem (its first error) and no further toon checks.
- No beat subject check: `ToonScene` already requires subjects to be members, and members must be in the cast.

## Tried and abandoned
A test shim file in the scratch folder: the lock hook blocks task writes outside the project, so the shim went inline with `python -c`.

## Known risks
- A problem from a malformed `visual.data` can quote a model-written key name, as the old "not an allowed visual key" line already does.
- Beats on the same cue word, or cues out of order, are not checked here.

## Next step
Gate 2 review, then a draft PR so CI runs.

## Docs
- Updated in code: `validate.py` module and `problems()` docstrings.
- Owed at close-out: CLAUDE.md Status (p3g-validate done) and the workflow.md Phase 3g status. PRD R23.2 already describes the rules.

## Evidence
- `LOOM_TASK=p3g-validate PYTHONPATH=. python -m pytest tests/script/test_validate_toon.py`: 58 passed, 0 skipped.
- Whole `tests` folder, `-m "not heavy"`, with an inline `tests` module shim (the stray site-packages package, lessons 2026-11-27): 2489 passed, 229 skipped, 31 deselected.
- `mypy --strict pipeline/`: no issues in 35 files.
- `ruff check pipeline/script/validate.py`: passed.
- `python tests/docs_check.py`: passed.
