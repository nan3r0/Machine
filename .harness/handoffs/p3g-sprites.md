# Handoff: p3g-sprites (implementer)

## Goal
Implement `pipeline/visuals/toon/sprites.py` to its docstrings (port of the spike's sprite code).

## Status
partial, awaiting CI. The code is complete and the light tests pass. The two heavy decode tests run
in CI only and have not run anywhere yet; the branch is not pushed, so no draft PR exists.

## What changed (and why)
- `pipeline/visuals/toon/sprites.py`: the stubs are filled with the port of
  `archive/p3d-toon:spike/toon/sprites.py`, without the glyphs, palettes B and C, `use_palette`,
  `load_keyed` and the `real` flag. All `SPRITE_*` and `TOON_RGB` numbers come from constants.
- The two deltas in the docstrings: `erode` keeps the cross steps, and `draw` clips u and v to just
  under w + 1 and h + 1, so samples outside the sprite read the clear pad.
- `decode` raises `ToonError` for a bad JPEG header, a Flux size bound, a failed, slow or missing
  FFmpeg, and a wrong byte count (the spike used an assert).
- `key` returns a `KeyReport` with `failures` in `CHECKS` order; values keep the spike's 4-decimal
  rounding.
- `key` and `draw` are split into small private helpers (`_key_colour`, `_check`, `_sample_grid`,
  `_sample_points`).

## Decisions made
- The card band (3 and 8 px erode), `SPRITE_KEY_CHROMA / 2`, `2 * SPRITE_KEY_STEP_MAX`, the 2 px rim
  and the 0.05 and 0.3 alpha cuts have no constant, so they stay inline as in the spike.
- `load` calls `decode` and `key`, and its message is one line with all four check values.

## Tried and abandoned
none

## Known risks
- The FFmpeg decode and a real JPEG round trip are unproven until CI runs the two heavy tests.
- `crack_split` keeps the spike's random call order because the golden plans came from the spike.
  They are checked only once p3g-scene lands.

## Next step
Orchestrator: push, open a draft PR, confirm the heavy tests are green, then Gate 2.

## Docs
- `CLAUDE.md` Status: p3g-sprites implemented (close-out).
- `workflow.md`: wave 7 row, p3g-sprites (close-out).
- `.harness/status.yaml`: mark p3g-sprites done once CI is green (close-out).

## Evidence
- Before the port: `test_sprites.py` with `LOOM_TASK=p3g-sprites` gave 50 failed, 2 skipped.
- After: 50 passed, 2 skipped (heavy).
- `pytest tests .harness/tests` (preload runner, `LOOM_TASK=p3g-sprites`): 2857 passed, 435 skipped.
- `ruff check .`: passed. `mypy --strict pipeline/`: no issues in 46 files.
  `python tests/docs_check.py`: passed.
