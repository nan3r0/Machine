# Handoff: p3g-globe (implementer)

## Goal
Wave 7 of `.harness/handoffs/p3g-toon-port-plan.md`: implement `pipeline/visuals/toon/globe.py` to its docstrings, porting `spike/toon/globe.py` from `archive/p3d-toon`.

## Status
done. No heavy tests in this task.

## What changed (and why)
- `pipeline/visuals/toon/globe.py`: the spike's globe under the contract's signatures and docstrings. Every spike number now comes from constants, `ease` comes from `toon/types.py`, and world.json is read from `GEO_WORLD_PATH`, anchored on the repo root as validate does.
- The three contract changes: `find` returns a frozen `Place` and raises `ToonError`; `paths` returns a `GlobeFrame` with every field set; the disc is one "m ... l ..." ring.

## Decisions made
- A state's rings are looked up by name and country, not by name alone, since `Place` carries names only and state names can repeat across countries.
- A state or country radius is clamped at both ends of `GLOBE_RADIUS_DEG`, as the `Place` docstring says (the spike clamped only the low end). A marine radius is `ocean_cap` unclamped.
- The disc goes through the same `_drawing` helper as the outlines.
- The numbers still inline (the 180 meridian, the grid's lon and lat bounds, the 1e-9 divide guard) are geometry, not tunables.

## Tried and abandoned
none

## Known risks
- `GEO_WORLD_PATH` still duplicates `_WORLD` in `pipeline/script/validate.py`, which is outside this task's paths.
- No frame was rendered: the globe's look is first seen once p3g-scene draws it (window and mask are that task's work).

## Next step
Gate 1 (CI), then Gate 2.

## Docs
- Applied here: this handoff.
- Owed at close-out (orchestrator): CLAUDE.md Status (p3g-globe done) and the p3g-globe row in workflow.md, as listed in the p3g-contracts-render handoff.

## Evidence
- `LOOM_TASK=p3g-globe`, pytest with the repo `tests` folder preloaded as the `tests` module (lessons 2026-11-27): `tests/visuals/toon/test_globe.py` 28 passed; `tests .harness/tests` 2835 passed, 457 skipped.
- `ruff check pipeline/visuals/toon/globe.py`: clean. `ruff format` applied.
- `mypy --strict pipeline/visuals/toon/`: no issues (10 files).
- `python tests/docs_check.py`: passed.
- world.json check: every state's country is in `countries`, so a found state always has its country's rings.
