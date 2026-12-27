# Handoff: p3i-trace

## Goal
Implement `pipeline/visuals/board/trace.py` (`rings`, `simplify`, `trace`) to its docstrings: a keyed sprite as
vector rings, by the method measured in `p3i-plan.md` ("Objects the library does not have").

## Status
partial: awaiting CI for the sprite list only. Code and locked tests are done locally; the heavy sprite
measurement (points and match per painting in `queue/images`) was not run, because the task says never to decode
an image in a test and the orchestrator or a CI step does the decoding.

## What changed (and why)
- `pipeline/visuals/board/trace.py` only. No constants added: `TRACE_TOLERANCE_PX`, `TRACE_RING_MIN_PX2`,
  `TRACE_MATCH_MIN` and `TRACE_POINTS_MAX` were already in `pipeline/constants.py`.
- `rings`: all unit edges between a mask pixel and a clear one (or the mask's edge) are built with numpy,
  directed so the mask is on the right hand, then chained corner to corner through a dict. Every pixel corner on
  the boundary is a point (no merging of straight runs). A corner shared by two areas is left to whichever
  edge is popped first, which the docstring allows.
- `simplify`: each point becomes the middle of its unit edge (takes the stairs out), then Douglas-Peucker,
  iterative, on the two halves of the ring split at the point farthest from the first.
- `trace`: alpha over 0.5 is the shape, `line & shape` is the ink. Each is traced, rings under
  `TRACE_RING_MIN_PX2` of area (measured on the simplified ring) are dropped, largest first, then moved so the
  bottom centre is (0, 0). `match` is IoU of the ink mask and the ink rings filled with `shots/draw.polygon`,
  the same way the acceptance test measures it. Errors, in order: no shape, no ink, too many points, match
  under `TRACE_MATCH_MIN`; each message carries the number measured.

## Decisions made
- Midpoints are taken per unit edge, so `simplify` expects a ring from `rings` (unit steps). A ring with long
  straight edges would lose its corners (a rectangle would turn into a diamond). Noted in a comment; not guarded,
  since `rings` is the only producer (YAGNI).
- Order of the empty checks: shape before ink, so a tiny alpha reports "no shape".

## Tried and abandoned
none

## Known risks
- Measured speed and point counts on real Flux sprites are not checked here. The plan measured 0.4 s at most
  and 300 to 6,600 points; `TRACE_POINTS_MAX` is 12,000.
- The area filter runs after `simplify`, so thousands of tiny rings in a noisy sprite each pay a small numpy
  call cost. Fine for the measured sprites; revisit only if the real run is slow.

## Next step
Orchestrator or a CI step: decode every sprite in `queue/images` that passes the key check (`sprites.load`),
run `trace.trace` on it and add one line per sprite to this handoff: points and match, and each one that
raises. Then Gate 2 review.

Sprite list (points, match, raises): not run in this session. Pending the step above.

## Docs
none. The module existed as a stub with its contract docstrings and no doc describes its behaviour beyond
`p3i-plan.md`, which this matches.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_trace.py -q`: 13 passed.
- `pytest tests/visuals/board tests/docs_check.py -q`: 13 passed, 46 skipped (other locked tests of modules
  not built yet).
- `ruff check` on the module and test: clean. `mypy --strict pipeline/visuals/board/trace.py`: clean.
