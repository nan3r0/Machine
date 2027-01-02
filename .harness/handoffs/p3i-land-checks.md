# p3i-land-checks

## Goal
Add the `stack` rule to `checks.problems` (RULES already documents it): no object of a beat stands above a date, count or place of the same beat at the beat's judged frame.

## Status
done.

## What changed (and why)
- `pipeline/visuals/board/checks.py`: new `_stacks(run)`, called last in `problems`. For every plan beat it draws the beat's objects and its dates, counts and places at `types.judged_at(scene, beat)`. Where an object's box overlaps a label's box in x and the object's box centre is higher (smaller y), it reports `beat N: stack: an object (box ...) stands above a date, count or place (box ...) at T s`. The centre of a box is compared as `y0 + y1`, so no division.

## Decisions made
- "Of the beat" is `thing.beat == beat`, not `scene.shows[beat]`: the rule is about what the layout put in the beat, and the contract text says "of the beat".
- The box compared is `Drawn.box`, not the focus, as the RULES text says.
- Only plan beats are checked (`range(len(scene.shows))`), the same loop as `_sets`, because a closing beat has no judged frame.

## Tried and abandoned
none

## Known risks
- The rule is only proved on the tiny real layout and the test scenes; the antikythera re-render is its first full-size run.
- Each plan beat draws its objects and labels once more (one draw each at a single time), a small cost next to the per-frame passes.

## Next step
Orchestrator: re-render antikythera (render.yml) and send the critic frames and golden frames to visual QA (beats 2, 3 and 12), then p3i-voice-wire.

## Docs
none (the RULES text for `stack` was already in `checks.py` from p3i-look-land; CLAUDE.md Status and the lessons.md entries named in the p3i-look-land handoff are applied at close-out).

## Evidence
- `ruff check pipeline/visuals/board/checks.py`: clean. `mypy --strict pipeline/visuals/board/checks.py`: clean.
- `pytest tests/visuals/board/test_checks.py`: 35 passed (21 min), including the stack test, the clean scene and the acceptance test.
- `pytest tests/visuals/board/test_render.py -k test_build_of_tiny_passes_the_real_layout_and_checks`: 1 passed, so the real layout meets the stack rule and no CONTRACT_CHANGE.md is needed.
