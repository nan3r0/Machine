# Handoff: p3g-layout (implementer)

## Goal
Wave 8: implement `pipeline/visuals/toon/layout.py` to its contract (places, spans, layout, fit, motion states, shots and cameras), ported from `archive/p3d-toon:spike/toon/render.py`.

## Status
done locally. Not pushed, so no CI run yet. The task has no heavy tests.

## What changed (and why)
- `pipeline/visuals/toon/layout.py`: every stub body implemented, plus private helpers to keep functions short. Public signatures, dataclasses and docstrings are unchanged.
- The contract's deltas are in: no slide trail, `fit` refuses a layout under `TOON_FILL_MIN`, and the motions tap, spin and colour.

## Review round 2
Fixed the two blocking findings of `.harness/reviews/p3g-layout-round1.md`, nothing else:
1. `_marks` stable-sorts the marks by time before picking the globe resume mark, so of marks at one time the last resumes.
2. The two-member side-by-side branch of `spans` ends at `right` for upper members. The spike ignored `right` here (a deliberate deviation from it); no locked test depends on that: the unit tests never pass `right` to `spans`, and the theory scenes in the two golden fixtures are a staggered pair (paint-demo) and a four-member scene (sample-65s).

Regression tests owed to the Architect (`tests/visuals/toon/test_layout.py` is locked):
- `shots_for([m], [(0.0, 'detail', 'm')], 0.0, 3.0, (1.0, 2.0))`: the shot at 2.0 is `detail` (was `wide`).
- `spans([a, b], right=800)`: with both members in `sky` the right-most span ends at 800 (was 990); with both on `ground` it still ends at 990.

## Decisions made
- colour persists: once a colour segment has started, later fact segments stay accent. A theory segment still shows ghost.
- The character refusal fires on any colour segment of the member, including one that has not started, so a dry build fails as early as possible.
- A tap leans by `TOON_TAP_TILT x ease(1 - d / TOON_TAP_HALF_S)`, with d the time to the nearest knock. No knocks means no lean.
- No numpy: the hero heights and the crack piece rotation are plain Python.

## Tried and abandoned
none

## Known risks
- tap, spin and colour have no spike reference. They are checked only by the locked unit cases, and nobody has looked at a rendered frame of them.
- The older motions, shots and the rng draw order in `fit` were ported to match the spike, but golden parity is first measured by p3g-scene (`tests/visuals/toon/test_golden.py`). This task did not run it.
- When `fit` falls back to the previous size, it re-measures the extent after that last layout; the spike reused the earlier measurement. Heights do not depend on the rng, so no difference is expected.
- A few spike tolerances have no constant and stay inline (constants.py is locked): 1% of size and 1 px in `fit`, `1e-9` in `shots_for`, `1e-3` in `settle`. The Architect can name them if wanted.

## Next step
Gate 2 review and visual QA as configured, then CI from a PR. p3g-scene builds on this module.

## Docs
- Applied here: this handoff.
- Owed at close-out (orchestrator): workflow.md wave 8 row for p3g-layout; CLAUDE.md Status (p3g-layout done); `.harness/status.yaml` done list.
- Also owed: the PLAN.md section 6 and spec.md toon motion entries should say that colour stays accent in later segments after its cue, and that a character with a colour segment anywhere is refused.
- lessons.md: none.

## Evidence
- Round 2: both findings reproduced before the fix and gone after it (throwaway `python -c` runs of the cases above). `pytest tests .harness/tests` with the `tests` shim: 2952 passed, 340 skipped. ruff and bandit on `layout.py` clean, `mypy --strict pipeline/` clean.
- Round 1:
- `tests/visuals/toon/test_layout.py` with `LOOM_TASK=p3g-layout` and the `tests` preload runner (stray site-packages `tests` package, lessons 2026-11-27): 51 passed, 0 skipped.
- `pytest tests .harness/tests`, same runner and task: 2952 passed, 340 skipped (run before a type-annotation-only edit to `layout.py`; `test_layout.py` was rerun after it, 51 passed).
- `ruff check pipeline/visuals/toon/layout.py`: clean.
- `mypy --strict pipeline/`: no issues (46 files).
- `bandit -q -r pipeline/visuals/toon/layout.py --severity-level high` (the Makefile's level): no findings.
- `python tests/docs_check.py`: passed.
- `pytest --cov` and `make check` were not run locally.
