# Handoff: p3g-scene

## Goal
Implement `pipeline/visuals/toon/scene.py` to its docstrings (wave 9 of the toon port).

## Status
done locally, awaiting CI. The contract change was approved and the plan regenerated (p3g-scene-tests, PR #374); both golden tests pass with no code change. Gate 2 approved. Visual QA frame strip is still owed and moves to after p3g-compose-toon, when sprites can be drawn.

## What changed (and why)
- `pipeline/visuals/toon/scene.py`: full port of the spike's Scene, cameras, text helpers and `build`, on
  top of layout, effects and globe, with the deltas in the module docstring. The module docstring lost
  its "(contract; p3g-scene implements it)" note.
- `CONTRACT_CHANGE.md`: asks the Architect to regenerate the paint-demo plan.

## Decisions made
- The trail was not put back into framing or `fits` to get the golden test green: that would undo the
  owner's 2026-12-11 decision.
- The ice collar's border goes through `effects.line_w` (owner T3: every zoom-scaled line is capped). The
  spike's was uncapped.
- `diagram._statement`, `_px`, `_fit` and `_STATEMENT_Y` are imported as they are, so there is no second
  copy of the statement or width code.
- `build` adds "scene <n>" to a ToonError from a scene's constructor or events; `cue_times` already names
  its scene, so it is called outside that wrap.

## Tried and abandoned
none

## Known risks
- Visual QA frame strip of sample-65s and paint-demo was not produced. The sprite layer is
  p3g-compose-toon's, so only the ASS layers could be drawn today. It is still owed at the gate.

## Next step
1. Architect: rule on `CONTRACT_CHANGE.md` and regenerate `golden/paint-demo.json`.
2. Re-run `test_scene.py` and `test_golden.py` with `LOOM_TASK=p3g-scene`. It should pass with no code
   change, but that is inferred from the control run; the trail-free plan does not exist yet.
3. Delete `CONTRACT_CHANGE.md` once ruled on, then Gate 2 and visual QA.

## Docs
- Applied here: this handoff and `CONTRACT_CHANGE.md`.
- Owed at close-out, once the task is done: workflow.md (wave 9 row p3g-scene and its test map, already
  listed as owed by p3g-contracts-render), CLAUDE.md Status (p3g-scene merged).
- lessons.md, owed at close-out: a golden generator that emulates a removed feature by patching the
  function that draws it still keeps the feature wherever its geometry is read by another function
  (spike `trail` versus `trail_pts`). Rule: patch a removed feature at its data source and grep every
  reader before generating a locked plan.

## Evidence
- `LOOM_TASK=p3g-scene`, preload runner, test_scene.py and test_golden.py: 29 passed, 1 failed (golden
  paint-demo, above). All of test_scene.py passes, including the previously unproven tap-knock case.
- Same code with the spike's trail framing patched in memory, test_golden.py: 2 passed.
- Full light suite (`tests` and `.harness/tests`, `LOOM_TASK=p3g-scene`): 2930 passed, 361 skipped, 1 failed
  (the same golden case). Run before the last edits to scene.py (a line wrap, two float types and the
  headline format guard in `statement`).
- After those edits: test_scene.py and test_golden.py again 29 passed, 1 failed (same case), `ruff check .`
  clean, `mypy --strict pipeline/` no issues in 46 files. `python tests/docs_check.py`: passed.
