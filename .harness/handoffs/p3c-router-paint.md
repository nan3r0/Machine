# Handoff — p3c-router-paint
## Goal
The router plans painted shots and overlays with no host, render_one passes the shots to compose, and the host code (character, cards, charts, voice levels) is deleted.

## Status
partial (awaiting CI: the acceptance test `tests/test_render_one_visuals.py::test_acceptance` is heavy and skips locally; then visual QA and the owner's render.yml dispatch on this branch for the M1 re-render)

## What changed
- `pipeline/visuals/router.py`:
  - `scene_spans` has no intro or outro. It returns one `Span(index, start, end)` per scene, scene 0 from 0 and the last to `timings[-1].end`. `Span.kind` is gone.
  - `plan_shots` is implemented. It walks the paintings in scene order (a scene needs an `image` key and an `images/<n>.jpg` file). The first painting found shows from 0. A later picture change is skipped when it comes less than SHOT_MIN_S after the kept shot's start or less than SHOT_MIN_S before the last word's end. Every shot gets zoom (CHAIN_OPEN_ZOOM, CHAIN_END_ZOOM). camera and motion come from the painting's own scene. A percent overlay adds a Reveal to the shot that holds its scene. It returns [] outside PAINTED_TEMPLATES or when no painting exists.
  - `build_scenes_ass(script, timings, *, painted)`:
    - Painted: the header plus `overlays.overlay_events` per overlay scene.
    - Fallback: one `art.load_set(DEFAULT_SET[template])` for every scene (scene camera, dimmed under an overlay, SCENE_FADE_S fade at every scene start but the first), plus the same overlays.
    - The last scene's events run SCENE_TAIL_S past the last word.
  - Removed: `ScenePlan`, `scene_plan`, `_layout`, `_CARDS` and the host imports. `Shot` and `Reveal` are unchanged, because compose imports them.
- `pipeline/render_one.py`: `shots = router.plan_shots(script, timings, Path(IMAGES_DIR) / script.id)`, then `build_scenes_ass(..., painted=bool(shots))`, then `compose(..., scenes=..., shots=shots)` with that same list. The voice levels step is gone.
- Deleted `pipeline/visuals/character.py`, `cards.py`, `charts.py` and `pipeline/voice/levels.py`. No other module or test imported them.
- `pipeline/visuals/__init__.py`: the docstring now describes the new import direction (router to overlays and sets).

## Decisions made (and why)
- Overlays on the last scene run to `end + SCENE_TAIL_S` in both modes, like the set events, so one rule covers both. compose's `-shortest` cuts them, and the locked test allows either end.
- On the fallback the set is dimmed only under an overlay. That matches the plan ("the overlays still draw over the dimmed set") and the old data-scene behaviour.
- Scene 0 gets no fade on the fallback. The old code used HOST_TRANSITION_S there, and p3c-retire-host deletes that constant, so the new code references no HOST_* constant.
- The percent share is `int(value.rstrip("%")) / 100`. The script is trusted as validated (an integer 0 to 100 followed by `%`).

## Tried and abandoned
- none

## Known risks / fragile spots
- A percent overlay on a scene shorter than OVERLAY_DELAY_S gives a Reveal whose start is after its end. compose does not check reveals, and validated scenes are far longer, so this is left as is.
- `tests/test_render_one.py` now runs the real `plan_shots` against `queue/images/<id>` (its fakes do not replace the router). It passes locally.
- Constants that only the host used (HOST_*, DEFAULT_POSE, MOUTH_*, ...) stay in constants.py until p3c-retire-host removes them.

## Next step for whoever picks this up
- Push the branch and open a PR so CI runs the heavy acceptance on sample-65s and paint-demo. Then visual QA on out/frames, and the owner dispatches render.yml on this branch (M1 re-render).
- After merge: p3c-retire-host can remove the host constants, HostArt and load_host. Nothing in `pipeline/` references them outside constants.py and art.py now.

## Docs
- architecture.md line 134: the Phase 3b lip sync / MOUTH_* weak point no longer applies, because the host is retired. Drop it or mark it closed. The `\move` anchoring note still applies to the flat sets.
- PLAN.md line 294: the tree comment lists `charts.py` under visuals/. It should list router.py, overlays.py, sets.py and flux_cf.py.
- workflow.md: add the p3c-router-paint status row. Row 369 (p3b-lipsync-wiring) is history and stays.
- CLAUDE.md Status: move p3c-router-paint from "Next" to done or in flight.

## Evidence
- tests: full suite 2147 passed, 238 skipped (heavy, CI only). Target files plus tests/test_render_one.py: 36 passed, 3 skipped (the heavy acceptance cases). Harness tests: 90 passed. `python tests/docs_check.py`: passed.
- Acceptance pre-check: run from the repo root at a synthetic 147 wpm, `plan_shots` gives 6 shots for sample-65s and 6 for paint-demo (IMAGES_PER_VIDEO[0] is 4). Both are story template, and no painting file is missing.
- commands run: `ruff check pipeline/visuals/router.py pipeline/render_one.py pipeline/visuals/__init__.py` (clean), `mypy --strict pipeline/` (no issues, 34 files), and `pytest -q --tb=short --cov=pipeline tests`, with the repo `tests` package preloaded because a stray site-packages `tests` package shadows it.
