# Handoff: p3c-diagram-scenes

## Goal

Owner decisions 5a, 5b and 5c of 2026-12-03 (M1b visual QA, render run 47031673688, diagram-demo):
- keyless diagram scenes show their statement large in DIAGRAM_AREA;
- a keyless scene clears the diagram before it (no hold);
- labels keep their written case.

## Status

partial, awaiting CI. Everything light is green. `tests/render/test_diagram_render.py` is heavy and covers the rendered statement band, so it only runs in CI.

## What changed

- `pipeline/visuals/diagram.py`:
  - New `big_statement_events(text, start, end)`: the statement centred in DIAGRAM_AREA at 110 px, shrinking to 64, at most 3 lines.
  - `statement_events` and `big_statement_events` share one `_statement` helper. It takes the size range, line count and centre y. `_wrap` and `_cut` now take the line count, so nothing is copied.
  - Line placement is now `mid_y + pitch * (k - (n - 1) / 2)` with `pitch = 2 * _STATEMENT_SPREAD * size`. That gives the same y values as before for one and two lines, and correct centring for three.
  - Dropped `label.upper()` in `_label` and `_steps`, so labels show as written.
  - Updated the module docstring and the `diagram_events` docstring.
- `pipeline/visuals/router.py`:
  - `diagram_lines` goes per scene, over each scene's own span (the last scene's runs to `last`). A keyed scene gets `diagram_events` plus `statement_events`. A keyless scene gets only `big_statement_events`. The hold is gone.
  - Docstrings updated. `build_scenes_ass` now says `painted` is ignored on the diagram path (backlog row).

## Decisions made (and why)

- One shared `_statement(text, start, end, sizes, most, mid_y)` rather than a copy, as the task notes ask.
- Line pitch stays `1.1 * size` (the existing `_STATEMENT_SPREAD = 0.55`), so the top line is unchanged on screen.

## Tried and abandoned

none

## Known risks / fragile spots

- Visual QA: labels now show in their written case, not in capitals. That is a look change from G6, so the owner should look at it on the M1b re-render.
- The big statement's geometry on a real frame is only proven by the heavy render test in CI.

## Next step for whoever picks this up

Push the branch and open a PR so CI runs the heavy tests. Then the owner re-dispatches render.yml on diagram-demo (M1b) for visual QA.

## Docs

- lessons.md (close-out): a layout formula written for two lines must be checked at the new line count. The old `y = mid - offset + 2 * offset * k`, with `offset = spread * size * (n - 1)`, doubles the pitch at three lines. I fixed it before running the centring test, as the plan's prototype had warned.
- CLAUDE.md Status (close-out): it says "diagram scenes show their statement line across the top (2026-12-02)". That now holds only for keyed scenes; keyless scenes show it large in the area. Mark p3c-diagram-scenes done once CI is green.
- `.harness/backlog.md` (close-out):
  - row 60 ("ignores `painted`... say so in the docstring") is closed; the `build_scenes_ass` docstring now says it.
  - row 62 (M1b QA) closes after the M1b re-render passes visual QA.
  - row 54: the "ß" to "SS" half is gone (no more `upper()`); the counter box and parentheses halves stay.
- `workflow.md` row 404: p3c-diagram-scenes moves from open to done.
- `docs/threat-model.md`: the line refs in 4.5 and 4.14 (`router.py:160-161`, `diagram.py:129`, `:172-204`, `:186-194`, `:199-201`, `:281`) have shifted. Add `big_statement_events` to the escaping list in 4.14; it escapes through the same shared `_statement` code. That is for the CSO at the next threat-model revision.
- PRD.md R20d.1 and R20d.3 already say what this task built (plan branch). Nothing found in architecture.md, PLAN.md, spec.md or docs/runbook.md (grepped capital, upper, hold, keyless, statement line).

## Evidence

- `pytest tests/visuals/test_diagram_scenes.py tests/visuals/test_router_diagram_clear.py tests/visuals/test_diagram.py tests/visuals/test_router_diagram.py` with LOOM_TASK=p3c-diagram-scenes: 131 passed.
- Full suite `pytest --cov=pipeline`: 2297 passed, 146 skipped (heavy tests skip locally).
- `ruff check pipeline/visuals/diagram.py pipeline/visuals/router.py`: all checks passed.
- `mypy --strict pipeline/`: no issues in 34 files.
- `python tests/docs_check.py`: passed.
