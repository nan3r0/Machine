# Handoff: p3g-sprites (implementer)

## Goal
Implement `pipeline/visuals/toon/sprites.py` to its docstrings (port of the spike's sprite code).

## Status
partial. Stopped before writing code: a locked test cannot be passed as written. See
`CONTRACT_CHANGE.md`. Waiting for an Architect ruling.

## What changed (and why)
- `CONTRACT_CHANGE.md`: the heavy decode test encodes a 420x540 JPEG, and `decode` must call
  `flux_cf.image_size`, which refuses sides under 512 px.
- `sprites.py` is still the stub.

## Decisions made
None.

## Tried and abandoned
none

## Known risks
- The ruling has to reach main first (a `plan/p3g-sprites-tests` branch), then main is merged into
  `task/p3g-sprites`.

## Next step
1. Architect rules on `CONTRACT_CHANGE.md`.
2. Implementer ports `archive/p3d-toon:spike/toon/sprites.py` into the stub. Notes from the reading:
   - Keep `crack_split`'s random call order (`random.Random(seed)`, then 9 `uniform` calls); the golden
     plans came from the spike. The attribute is `stages`, not the spike's `crack_path`.
   - `draw`: clip u to just under w + 1 and v to just under h + 1, before the separable/rotated branch.
   - The card band (3 and 8 px erode), `KEY_CHROMA / 2`, `2 * STEP_MAX` and the 2 px rim have no
     constant; keep them inline as the spike does.
   - Run tests with `LOOM_TASK=p3g-sprites` and the `tests` preload shim, or they all skip.

## Docs
none yet. When the task finishes: CLAUDE.md Status and the workflow.md wave 7 row.

## Evidence
- `flux_cf.image_size` on a 420x540 JPEG header: `FluxError: Flux image is 420x540, outside 512 to 2048`.
- No tests run, no code changed.
