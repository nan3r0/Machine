# Contract change request: p3g-scene

## Test
`tests/visuals/toon/test_golden.py::test_dry_build_matches_its_golden_plan[paint-demo]`, through the locked
plan `tests/fixtures/toon/golden/paint-demo.json`. First failure: scene 1, frame 139, field `cam`: got
`[2.4, 293.1, 874.8]`, plan says `[2.4, 279.4, 874.8]`.

## Why it contradicts the contract
The owner removed the slide trail (2026-12-11). `toon/layout.py` ("subject boxes, follow zoom and slider
speed ignore it") and `toon/scene.py` ("no slide trail, no trail layer and no trail in `fits`") both say so.

The plan was generated from the spike with only `R.trail` patched out (generator in the
p3g-contracts-render handoff: `R.trail = ... (lambda *a: "")`). `trail` only draws the groove. The spike's
`subject_box` and `Scene.fits` read the groove through a second function, `trail_pts`, which was not
patched. So the plan still frames and pulls back cameras around an invisible trail.

## Evidence
- Every differing field is the camera, and the ground slider's box seen through it, in paint-demo:
  scene 1 frames 139, 184, 229, 332, 336, 340; scene 2 frames 491, 681; scene 6 frames 2055, 2099, 2143,
  2144, 2188, 2232. Largest: scene 6, about 61 px in `cx`; scene 1 frames 332 to 340, 78 px.
- All other plan fields match: every scene's home, region, top line, shots and cells, all event counts,
  and the whole of sample-65s.
- Control run: the same port, unmodified except for an in-memory patch that puts the spike's `trail_pts`
  back into `layout.subject_box` and into the safe-x test of `Scene.fits`, passes both golden tests
  (2 passed). The trail is the only difference.

## What it should say
Regenerate `tests/fixtures/toon/golden/paint-demo.json` with the trail removed from the spike's geometry
as well as its drawing. In the handoff's generator, add next to the existing `R.trail` patch:

```python
R.trail_pts = lambda *a: []
```

(`R.trail` calls `trail_pts`, so this also covers the drawing.) `sample-65s.json` should come out unchanged.
No change to the test code or its tolerances is needed.

After regenerating, please run `test_golden.py` with `LOOM_TASK=p3g-scene` against this branch, not only the
generator's `test` mode on the spike. The control run shows that this port plus the trail equals the current
plan; that the port equals the trail-free spike is inferred from it and has not been run.
