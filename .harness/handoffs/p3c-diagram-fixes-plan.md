# Handoff: p3c-diagram-fixes-plan (Architect)

## Goal

Plan the owner decisions of 2026-12-03 as implementer tasks with locked tests:
- A: threat model v4 finding P3c-1. The diagram statement line is drawn but has no PR body line, no fact-check and no length cap.
- B: the M1b visual QA of render run 47031673688 (diagram-demo):
  - 5a: a big statement on keyless scenes.
  - 5b: a keyless scene clears the diagram.
  - 5c: labels keep their written case.
  - 5d: one unit per compare.

## Status

done (plan). Two tasks:
- `p3c-statement-check` (23) can start now.
- `p3c-diagram-scenes` (24) depends on `p3c-render-fixes`, which owns router.py.

Both new test files fail on main's code for the right reasons when LOOM_TASK names their task, and skip without it. Main stays green: full suite 2262 passed, 181 skipped.

A throwaway implementation of both tasks, since reverted and never committed, passed:
- every new test;
- every done suite, including `tests/script/`, `tests/visuals/` and `tests/render/` (light);
- the full suite.

So the tests are passable, and the done suites are neutral to the change.

## What changed

**Contract, `pipeline/constants.py`:**
- `ON_SCREEN_TEXT_MAX_CHARS = 40` (new).
- `DIAGRAM_TEXT_MAX_CHARS` goes from 280 to 320 and now covers the statements too.
- `DIAGRAM_BIG_STATEMENT_FONT_SIZE = 110`, `DIAGRAM_BIG_STATEMENT_MIN_PX = DIAGRAM_STATEMENT_FONT_SIZE` (64) and `DIAGRAM_BIG_STATEMENT_LINES = 3`.

**New locked tests:**
- `tests/script/test_statement_check.py` (task 23, acceptance `test_acceptance`). It covers:
  - the statement cap, any template;
  - statements sharing the summed diagram text cap;
  - mixed-unit compare rejected, one unit passes;
  - the prompt naming the cap and the one-unit rule;
  - generate dropping a mixed compare without a call, and counting statements first when it drops diagrams;
  - the batch number check (a miss is flagged and kept, words are not checked, painted scripts are not checked, one flag with diagram misses);
  - the PR body "Text: " line, absent for a blank statement and for painted scripts;
  - injection safety;
  - the real body at every cap with statements, measured at 59,484 of 60,000 with the throwaway implementation.
- `tests/visuals/test_diagram_scenes.py` (task 24). It covers `diagram.big_statement_events`: inside DIAGRAM_AREA, centred in x and y, size range, line count, cut with "...", escaping, accent on the last word, deterministic, and 40-character texts showing whole. It also covers labels as written, with units keeping their case.
- `tests/visuals/test_router_diagram_clear.py` (task 24, acceptance `test_acceptance`), covering the router:
  - each diagram runs over its own span only;
  - the top statement line is drawn for keyed scenes only;
  - `big_statement_events` is called for keyless scenes;
  - with the real modules, a keyless scene shows only the background and its statement inside the area.

**Done suites, made neutral.** Each passes on main and after the change, and each edit is commented with the date:
- `tests/visuals/test_diagram.py`: a `labelled()` helper accepts a label as written or in capitals. This covers six call sites plus the counter test's label filter, which the prototype showed would break.
- `tests/visuals/test_router_diagram.py`:
  - the docstring records the owner decision;
  - the hold test is removed;
  - `check()` no longer pins diagram end times or keyless-scene statements;
  - `fake_modules` also fakes `big_statement_events` (`raising=False`).
- `tests/render/test_diagram_render.py` (heavy): the scene-1 statement band now runs from the statement zone top to DIAGRAM_AREA's bottom.
- `tests/test_render_constants_visuals.py`: `diagram_script(flag)` (the unused `span` parameter is gone) now counts the body as batch.py writes it:
  - the Diagram line label, compact 2-tick spans and the "; " joins;
  - plus the new "Text: " line.
  - It gives 1160 per script against 1222 of room.
- `tests/script/test_validate_diagram.py`:
  - the mixed `"1,200 kg"` / `"$3.5"` compare pass case becomes `"3.5 kg"`;
  - the text cap test blanks the statements.
- `tests/script/test_generate_diagram.py`: the drop test blanks the statements, and its docstring no longer says the renderer sets the case.
- `tests/script/test_batch_diagram.py`: `capped_diagram` blanks the statements, since with the cap at 320 its items alone fill the cap.
- Stale "holds the previous diagram" wording is fixed in the docstrings of `test_batch_diagram.py` and `test_validate_diagram.py`, in PRD R20d.1 and in p3c-replan-animation.md (line 134, dated). Task 24's notes list the three source docstrings it must fix (diagram.py module and `diagram_events`, router.py `diagram_lines`).

**Tasks:**
- `.harness/tasks/phase3c/23_statement_check.yaml`
- `.harness/tasks/phase3c/24_diagram_scenes.yaml`

**Docs:**
- `PRD.md`: R19d.2 to R19d.4, R20d.1, R20d.3, R21d.2 and R21d.3, plus a 2026-12-03 decision line.
- `workflow.md`: wave 12c and two status rows.
- `.harness/backlog.md`:
  - the mixed-units row links to p3c-statement-check;
  - the painted-ignored row links to p3c-diagram-scenes;
  - the upper() "ß" row notes it goes away;
  - two new rows: P3c-1 (high) and the M1b QA (medium).
- `.harness/handoffs/p3c-replan-animation.md`: a dated note that the hold rule is replaced.

## Decisions made

**PR body room was the binding constraint.**
- Measured on main, the real diagram body at every cap is 58,574 characters. That leaves about 200 characters per script.
- A separate statement cap could not fit. So statements share `DIAGRAM_TEXT_MAX_CHARS`, which is the per-script budget that cap already exists for.
- The cap goes to 320. That is the most that keeps `capped_diagram` divisible by 40 items and the arithmetic under the room. Statement misses join the existing diagram flag instead of adding one.
- diagram-demo uses 259 of 320. If real scripts come out with few diagrams, the levers are raising `PR_BODY_MAX_CHARS` (which shrinks P3c-2's headroom) or lowering `REASON_MAX_CHARS`. Both are owner calls.

**Exact check: yes, numbers only.**
- It is cheap: no Gemini call, and the same `normalise.numbers` comparison the narration check uses.
- Words are not checked. `proper_nouns` reads every word of a title-case line as a name ("Scientists Still Cannot Explain It" gives 4 misses) and "Playa" in "Racetrack Playa". The owner now reads the line in the body, which also covers meaning problems that no exact check catches.
- A miss keeps the text and flags it. Blanking it would bring back the empty frame that 5a removes on a keyless scene. A narration-style failure would trigger a rewrite that only changes narration.
- Only DIAGRAM_TEMPLATES scripts are shown and checked, since painted videos do not draw the line.

**The cap applies to every template:**
- It is one simple rule for the writer prompt.
- The fixtures and the approved queue are all at 36 characters or under.
- 40 fits the big statement at full size on three lines (checked on cap-length texts) and the top line at two.

**Unit rule:**
- A unit is the "$" prefix plus the letters after the number (`_COUNTER`), compared in exact case, with a space ignored ("m" is not "M"; "2 kg" matches "5kg").
- The rule goes in `_item_problems`, so generate drops a mixed compare in code with no extra call.
- Units written in labels ("Slowest, m a minute") cannot be checked; that is a known ceiling.

**5c: labels as written, the whole label.**
- There is no unit field, and a behaviour test cannot say what a unit is without a unit list.
- The writer is already asked for sentence case.
- This changes the G6 look (capitals) and is flagged for visual QA in task 24.

**5a and 5b together:**
- With no hold, every keyless scene in a keyed diagram video gets the big statement and no top line.
- Each diagram ends at its own span's end, and the last at `last`.
- The big statement reuses the statement rules with its own sizes. Task 24's notes ask the implementer to share the wrap and cut code.
- The prototype showed that the current two-line spacing formula is wrong for three lines. The centring test catches it.

**Other choices:**
- router.py is not edited here, because p3c-render-fixes is in flight on it. Its rules sit in the new test docstring and in the task notes.
- `tests/**` is already in `.harness/locks.yaml`, so the locks file is unchanged.

## Tried and abandoned

- Separate per-scene and per-script statement caps: no room in the PR body (see above).
- A "Scene N, `text`: `narration`" format, to save characters: dropped because the room fits a clear "Text: " line once the statements share the cap.
- Upper-casing only the part before a comma, to keep the G6 capitals: a heuristic that only fits diagram-demo.

## Known risks

- The arithmetic and the real-body tests ignore backticks in statements, which make spans longer. The existing tests do the same.
- Statements eat the diagram budget, so a wordy writer gets fewer diagrams. generate drops diagrams, never statements. Statements alone over 320 make the script fail validate and cost a retry; the prompt cap should prevent that.
- `tests/render/test_diagram_render.py` is heavy, so its widened band is only proven in CI. Main's top line falls inside the band, and so does the big statement in the prototype geometry (y about 614 to 856).
- The prototype's numbers (59,484 body, sizes 110 on three lines) depend on its layout. The implementer's code must meet the same tests.

## Next step

The orchestrator merges this plan branch, then:
- dispatches `p3c-statement-check` now (Sonnet implementer, security review);
- dispatches `p3c-diagram-scenes` after p3c-render-fixes merges (Sonnet implementer, visual QA).

After that, the owner re-dispatches render.yml on diagram-demo (M1b), and the CSO marks P3c-1 closed in threat model v4 once task 23 merges.

## Docs

- Done here: PRD.md, workflow.md, `.harness/backlog.md`, the p3c-replan-animation.md note.
- At close-out of p3c-statement-check:
  - `docs/threat-model.md`: P3c-1 closed. This is the CSO's file, and v4 is still on `task/p3c-cso`, not on main.
  - `docs/runbook.md`: one line saying the PR body's "Text:" line is what shows on screen.
- At close-out of p3c-diagram-scenes:
  - the workflow.md rows go to done;
  - architecture.md section 7: no weak point unless visual QA finds one;
  - lessons.md: a rule that a layout formula written for two lines must be checked at the new line count, if the implementer hits it.
- CLAUDE.md Status: add both tasks at close-out.

## Evidence

- Main's code, no LOOM_TASK, full suite: 2262 passed, 181 skipped.
- `LOOM_TASK=p3c-statement-check`, `tests/script/test_statement_check.py`: 17 failed, 8 passed. The 8 are regression guards that already hold: one-unit pass cases, words not checked, painted not checked or shown, supported statements. Failure lines:
  - `test_statement_check.py:72: AssertionError: []`: no on_screen_text cap problem.
  - `:96`: the sum is not over the cap.
  - `:103`: no unit problem.
  - `:119: statement cap`: not in the prompt.
  - `:126`: the mixed compare is kept.
  - `:137`: 3 diagrams kept instead of 1.
  - `:163` and `:195: ValueError: not enough values to unpack`: no flag line, no Text line.
  - `:176`: the flag lacks scene 3 text.
  - `:209`: no Text line.
  - `:241`: the statement is not in the body.
- `LOOM_TASK=p3c-diagram-scenes`, both B files: 33 failed, 1 passed (the constants test). Failure lines:
  - `test_diagram_scenes.py:49: AttributeError: module 'pipeline.visuals.diagram' has no attribute 'big_statement_events'`.
  - `:144: AssertionError: 'Slowest, m a minute' as written`.
  - `:153: assert ('m a minute' in 'SLOWEST, M A MINUTE 2 km FASTEST, M A MINUTE 5 km')`.
  - `test_router_diagram_clear.py:51: a diagram runs over its own scene only` (got `(0.0, 74.4)`, expected `(0.0, 16.4)`).
  - `:110: scene 1 in the area`.
- Throwaway implementation (reverted): both LOOM_TASK runs green, `tests/visuals/` and `tests/render/` 408 passed, `tests/script/` 1113 passed, full suite 2262 passed. The B prototype was re-applied after the last edits to `test_router_diagram_clear.py` and `test_diagram_scenes.py`, and the final files pass against it (408 passed). The A files were unchanged after the A run.
- Later docstring-only edits (stale "holds the previous" wording in `test_batch_diagram.py`, `test_validate_diagram.py`, PRD R20d.1 and the p3c-replan-animation.md line 134), plus dropping the unused `span` parameter of `diagram_script`: full suite on main again, 2262 passed, 181 skipped.
- `ruff check` on every changed Python file: all checks passed. `mypy --strict pipeline/`: no issues in 34 files.
- `python tests/docs_check.py`: passed. `pytest .harness/tests`: 90 passed.
- Local runs preload `sys.modules['tests']` with the repo's `tests/` because a stray site-packages `tests` package shadows it.
