# Handoff: p3i-trace

## Goal
Implement `pipeline/visuals/board/trace.py` (`rings`, `simplify`, `trace`) to its docstrings: a keyed sprite as
vector rings, by the method measured in `p3i-plan.md` ("Objects the library does not have").

## Status
done: sprite list added by the orchestrator, see Next step. Code and locked tests are done locally; the heavy sprite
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

Sprite list, measured by the orchestrator on 2026-12-27 (51 trace; `mechanical-turk/journal` is refused
for match 0.52 as planned; the other refusals are key check failures):

- antikythera-mechanism/bronze-gear: 2408 points, match 0.95, 0.23 s
- antikythera-mechanism/crusted-lump: 5210 points, match 0.94, 0.36 s
- antikythera-mechanism/diver: 6095 points, match 0.92, 0.43 s
- antikythera-mechanism/historian: 3781 points, match 0.88, 0.25 s
- antikythera-mechanism/magnifier: 2244 points, match 0.93, 0.20 s
- antikythera-mechanism/mechanism-model: 3264 points, match 0.94, 0.19 s
- antikythera-mechanism/rear-dial: 3557 points, match 0.90, 0.31 s
- antikythera-mechanism/rock-lump: 3407 points, match 0.92, 0.22 s
- antikythera-mechanism/shipwreck: 4435 points, match 0.85, 0.34 s
- antikythera-mechanism/xray-beam: 1058 points, match 0.79, 0.16 s
- blood-falls/algae-cluster: 1857 points, match 0.92, 0.14 s
- blood-falls/blood-plume: 1840 points, match 0.99, 0.18 s
- blood-falls/brine-droplet: 1239 points, match 0.90, 0.10 s
- blood-falls/early-explorer: 2347 points, match 0.85, 0.20 s
- blood-falls/glacier-cliff: 1494 points, match 0.87, 0.12 s
- blood-falls/glacier-tongue: 2420 points, match 0.86, 0.24 s
- blood-falls/glacier-valley: raises ToonError: sprite glacier-valley: key check failed (border): border_opaque_px=9535, opaque_share=0.0986, residue_share=0.0001, rim_ink=0.5697, hollow_share=0.0218
- blood-falls/oxidized-stain: 3253 points, match 0.95, 0.47 s
- blood-falls/oxygen-particle: 471 points, match 0.92, 0.04 s
- blood-falls/polar-explorer: 2819 points, match 0.92, 0.19 s
- blood-falls/red-algae: 890 points, match 0.88, 0.10 s
- blood-falls/red-plume: 1984 points, match 0.94, 0.16 s
- blood-falls/rising-brine: raises ToonError: sprite rising-brine: key check failed (border): border_opaque_px=13349, opaque_share=0.419, residue_share=0.0001, rim_ink=0.9046, hollow_share=0.0004
- blood-falls/subglacial-lake: 1951 points, match 0.87, 0.13 s
- blood-falls/subglacial-pocket: 3385 points, match 0.86, 0.23 s
- clever-hans/audience-member: 2842 points, match 0.94, 0.18 s
- clever-hans/audience: 4104 points, match 0.91, 0.25 s
- clever-hans/blinders: 1576 points, match 0.84, 0.16 s
- clever-hans/blindfold: 1865 points, match 0.92, 0.16 s
- clever-hans/commissioner: 2781 points, match 0.91, 0.19 s
- clever-hans/horse: 2821 points, match 0.96, 0.21 s
- clever-hans/investigator: 2402 points, match 0.92, 0.18 s
- clever-hans/researcher: 1638 points, match 0.91, 0.10 s
- clever-hans/scroll: 664 points, match 0.93, 0.06 s
- clever-hans/teacher: 2622 points, match 0.90, 0.16 s
- face-on-mars/alien-monument: 5277 points, match 0.95, 0.40 s
- face-on-mars/ancient-monument: 3077 points, match 0.92, 0.22 s
- face-on-mars/face-mesa: 1210 points, match 0.92, 0.08 s
- face-on-mars/modern-orbiter: 2828 points, match 0.88, 0.27 s
- face-on-mars/natural-hill: 6524 points, match 0.85, 0.50 s
- face-on-mars/orbiter: 2507 points, match 0.89, 0.16 s
- face-on-mars/rock-mound: 3189 points, match 0.86, 0.30 s
- face-on-mars/scientist: 1618 points, match 0.91, 0.11 s
- face-on-mars/space-camera: 2049 points, match 0.95, 0.16 s
- face-on-mars/sun-rays: raises ToonError: sprite sun-rays: key check failed (opaque_share, hollow): border_opaque_px=0, opaque_share=0.0239, residue_share=0.0065, rim_ink=0.5296, hollow_share=0.187
- face-on-mars/viking-orbiter: 917 points, match 0.77, 0.10 s
- mechanical-turk/cabinet: 5711 points, match 0.88, 0.44 s
- mechanical-turk/chess-piece: 2231 points, match 0.96, 0.20 s
- mechanical-turk/journal: raises ToonError: trace matches the ink at 0.52, under 0.7
- mechanical-turk/lever-system: 4881 points, match 0.90, 0.32 s
- mechanical-turk/mannequin: 2588 points, match 0.95, 0.18 s
- mechanical-turk/onlookers: 1862 points, match 0.90, 0.14 s
- mechanical-turk/operator: 4261 points, match 0.93, 0.30 s
- perytons/microwave-oven: 960 points, match 0.96, 0.13 s
- perytons/radio-dish: 3121 points, match 0.88, 0.28 s
- perytons/signal-wave: raises ToonError: sprite signal-wave: key check failed (opaque_share, hollow): border_opaque_px=0, opaque_share=0.0109, residue_share=0.0, rim_ink=0.3948, hollow_share=0.2136
- perytons/spark: raises ToonError: sprite spark: key check failed (opaque_share, rim_ink, hollow): border_opaque_px=0, opaque_share=0.0083, residue_share=0.0028, rim_ink=0.1756, hollow_share=0.168

## Docs
none. The module existed as a stub with its contract docstrings and no doc describes its behaviour beyond
`p3i-plan.md`, which this matches.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_trace.py -q`: 13 passed.
- `pytest tests/visuals/board tests/docs_check.py -q`: 13 passed, 46 skipped (other locked tests of modules
  not built yet).
- `ruff check` on the module and test: clean. `mypy --strict pipeline/visuals/board/trace.py`: clean.
