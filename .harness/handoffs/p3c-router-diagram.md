# Handoff: p3c-router-diagram

## Goal
Router renders chart and steps scripts that carry a `diagram` key as diagram videos: background, one diagram per keyed scene (held over keyless scenes), and every scene's statement line. No set, no overlays, no images.

## Status
partial: awaiting CI. Light tests pass locally; the acceptance test `tests/render/test_diagram_render.py::test_acceptance` is heavy and skips locally.

## What changed
- `pipeline/visuals/router.py`: `build_scenes_ass` returns early with `diagram_lines` when the template is in `DIAGRAM_TEMPLATES` and any scene has a `diagram` key. New `diagram_lines(script, spans, last)` calls `diagram.background_events(0, last)`, then `diagram.diagram_events(kind, items, start, end)` per keyed scene (end is the next keyed scene's span start or `last`), then `diagram.statement_events(on_screen_text, span start, span end)` per scene (last scene ends at `last`). `last` is `timings[-1].end + SCENE_TAIL_S`. Module docstring mentions the diagram path.

## Decisions made (and why)
- The diagram check runs before `art.load_set`, so a diagram video never loads a set, whatever `painted` is. A chart or steps script with no key falls through to the existing set fallback unchanged.
- All three diagram calls go through the `diagram` module attribute so tests can replace them, as the task requires.
- `render_one` and `captions_ass.py` untouched, per the task notes.

## Tried and abandoned
none

## Known risks / fragile spots
- Overlay keys on a diagram script's scenes are ignored by design (the plan says no overlays on diagram videos).
- Compose time on the real render is only measured by the heavy test in CI (`out/logs/diagram-render.json`).

## Next step for whoever picks this up
Push the branch and open a PR so CI runs the heavy acceptance test. Then visual QA, and the owner dispatches render.yml on diagram-demo (M1b).

## Docs
none beyond the router module docstring (updated in this task). CLAUDE.md status line moves p3c-router-diagram to done at close-out.

## Evidence
- `ruff check pipeline/visuals/router.py`: all checks passed
- `mypy --strict pipeline/`: no issues in 34 files
- `pytest tests/visuals/test_router_diagram.py tests/render/test_diagram_render.py`: 7 passed, 1 skipped (heavy)
- full `pytest -q`: 2151 passed, 234 skipped
- `python tests/docs_check.py`: passed
