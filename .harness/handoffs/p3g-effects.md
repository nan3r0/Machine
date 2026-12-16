# Handoff: p3g-effects (implementer)

## Goal
Implement `pipeline/visuals/toon/effects.py` to its docstring contract (wave 8 of the toon port).

## Status
done. All 37 locked cases pass locally; the task has no heavy tests. Committed, not pushed.

## What changed (and why)
- `pipeline/visuals/toon/effects.py`: the stub is replaced by the port of the spike's effects code (render.py 181 to 207 and 811 to 1144, and the drawing helpers of its sprites.py), with numbers from constants.py and the T3 deltas: `line_w` caps backdrop, ice and glint widths, `line_cuts` builds the headline band, no trail.
- Private helpers split the longer spike functions (ground, particles, calendar, ice). Random draw order and draw count are the spike's.

## Decisions made
- The module docstring lost its "(contract; p3g-effects implements it)" note, now that it is implemented.
- The `ground_shapes` docstring listed the land grounds as "plain", "cracked", "ice". `TOON_GROUNDS` has "flat" and no "plain", so the docstring says "flat" now. The code treats anything that is not none, sky or water as land, as the spike does, so the locked test's "plain" and the real "flat" both work.

## Tried and abandoned
none

## Known risks
- `tests/visuals/toon/test_effects.py` calls `ground_shapes("plain", ...)`, a name that is not in `TOON_GROUNDS`. It passes through the land fallback, so no case exercises "flat" by name. The `TOON_GROUND_MARKS` comment in constants.py (locked) also says "(plain, cracked)". One Architect item for both; nothing blocks.
- Golden parity with the spike is not run here; test_golden.py belongs to p3g-scene.
- No frames were rendered: effects has no scene or render entry yet, so the look is unseen until p3g-scene and p3g-wire.

## Next step
Gate 1 in CI, then Gate 2 (and visual QA if triggered for `visuals/`).

## Docs
- Applied here: this handoff and the module's docstrings.
- At close-out: workflow.md wave 8 row for p3g-effects and CLAUDE.md Status, as already listed in the p3g-contracts-render handoff. Nothing else.

## Evidence
- `LOOM_TASK=p3g-effects`, `pytest -q --tb=short tests/visuals/toon/test_effects.py`: 37 passed.
- `pytest -q --tb=short tests .harness/tests --cov=pipeline`: 2938 passed, 354 skipped.
- conftest runs owned tests only for tasks in status.yaml `done` or for `LOOM_TASK`, so the task PR's CI will show test_effects.py skipped until close-out. The local run above is the run of these 37 cases.
- One-off check: calendar, ring and ice event text holds no character below 0x20.
- Both pytest runs used the `tests` preload shim (lessons 2026-11-27).
- `ruff check pipeline/visuals/toon/effects.py`: clean. `mypy --strict pipeline/`: no issues in 46 files. `python tests/docs_check.py`: passed.
