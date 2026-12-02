# Handoff: p3c-contracts-diagram-render (Architect, test_author)

## Goal
Lock the render side of diagram scenes (task YAML `06b_contracts_diagram_render.yaml`, with the G6 overrides of 2026-12-01): constants, a `diagram.py` stub with docstring contracts, unit tests for p3c-diagram, router tests and the heavy M1b render for p3c-router-diagram.

## Status
done, on branch `plan/p3c-contracts-diagram-render` (from origin/main 2689aef), committed, not pushed. Main stays green: the three new test files belong to unbuilt tasks, so conftest skips them. `tests/test_render_constants_diagram.py` runs now and passes.

## Amendment 2026-12-02: the statement line (owner decision)
The owner decided that diagram scenes show each scene's `on_screen_text` across the top, as in the approved D3 frames. A second commit on this branch adds it:
- **Separate function, not a `diagram_events` argument.** The coordinator asked for a slot in `diagram_events`. I added `diagram.statement_events(text, start, end)` instead, because the statement belongs to the scene, not the diagram:
  - scene 1 has no diagram but has a statement ("Racetrack Playa");
  - a scene holding the diagram before it has its own statement.

  A slot in `diagram_events` would show the held diagram's statement and none on scene 1. The router calls it once per scene, keyed or not, with the scene's own span; the last scene runs to `timings[-1].end + SCENE_TAIL_S`. The flat set fallback shows no statement, as today.
- **Constants:**
  - `DIAGRAM_STATEMENT_ZONE` (300, 450), `DIAGRAM_STATEMENT_FONT_SIZE` 64 (the spike's), `DIAGRAM_STATEMENT_MIN_PX` 44 and `DIAGRAM_STATEMENT_LINES` 2;
  - `DIAGRAM_AREA`'s top moves from 320 to 460, so the area is 550 px tall (the spike's box was 480);
  - `DIAGRAM_FILL_MIN` stays 0.75, now 412 px of drawings.
- **The rule (stub docstring), pinned by the tests:**
  - text shown as written, whitespace collapsed, last word in the accent;
  - one centred event per line, at most 2 lines, every line inside the zone and the area's x, by font-measured widths;
  - one size for all lines, shrunk from 64 down to 44 before anything is cut;
  - then cut at a word, or at a character for an over-long word, with the last line ending in "...";
  - blank text draws nothing; the text is escaped; the output is deterministic.
- **Tests:**
  - test_diagram.py gains 20 statement tests (91 in all) and covers the fixture's seven statements in `test_acceptance`;
  - test_router_diagram.py fakes `statement_events` and checks one call per scene with its own span. Its real-modules test checks that each scene's statement shows mid-scene;
  - the heavy test adds a pixel check that scene 1 (no diagram) shows statement pixels in the zone;
  - test_render_constants_diagram.py checks that the zone sits under SAFE_TOP_PX and above the area and holds two lines.
- **Evidence:** a scratch implementation with the new layout passed 91 diagram tests and 7 router tests, and was reverted. All 12 mutants failed, including six statement ones:

  | Mutant | Failed |
  |---|---|
  | no shrink | 2 |
  | no "..." | 4 |
  | no escape on line 1 | 1 |
  | no accent | 7 |
  | upper case | 16 |
  | lines below the zone | 17 |

  Against the stub: 91 failed. Full suite: 1829 passed, 646 skipped. ruff on the changed files, `mypy --strict` and docs_check are clean, and every phase3c YAML parses.
- **First guesses for the owner at M1b:** the zone (300 to 450), the 44 px floor, two lines and the cut rule. The area's new top (460), the 0.75 fill share and the label size 60 were already first guesses and still are. Only the 64 px statement size is a spike value.

## What changed
- `pipeline/constants.py`, a "Diagram render" block:
  - the D3 palette: `DIAGRAM_BG_RGB` 12302F, `DIAGRAM_LINE_RGB` F1E6CF, `DIAGRAM_TEXT_RGB` (the line colour) and `DIAGRAM_ACCENT_RGB` (= CARD_ACCENT_RGB, E3A332);
  - `DIAGRAM_OUTLINE_PX` 6;
  - `DIAGRAM_AREA` (84, 320, 888, 1010) and `DIAGRAM_FILL_MIN` 0.75;
  - `DIAGRAM_LABEL_FONT_SIZE` (= OVERLAY_LABEL_FONT_SIZE, 60) and `DIAGRAM_LABEL_MIN_PX` 30;
  - `DIAGRAM_DELAY_S` 0.4, `DIAGRAM_STEP_S` 1.6 and `DIAGRAM_COMPARE_MAX_RATIO` 5.
- `pipeline/visuals/diagram.py` (new stub, not locked):
  - `DIAGRAM_PALETTE` (an overlays.Palette of accent, text and background) and `BACKGROUND_LAYER` 0;
  - `background_events(start, end)` and `diagram_events(kind, items, start, end)`, which raise NotImplementedError.
  - The module docstring pins how the tests read geometry, text, the count-up and "accent shape".
- `tests/visuals/test_diagram.py` (new, p3c-diagram, 71 tests):
  - events inside the window and the area, with no control byte, and drawings in absolute coordinates;
  - the settled diagram fills `DIAGRAM_FILL_MIN` of the area's height;
  - labels show in capitals and steps values show as given;
  - determinism; short scenes; unknown kinds and wrong item counts are refused; the background covers the frame;
  - the count-up goes through `overlays.count_up_events` with `DIAGRAM_PALETTE` (a spy), never goes down, and ends on the value by the overlay format;
  - percent lights exactly round(value) cells, in order, for 0, 1, 40, 99 and 100;
  - compare areas follow the values within 10%, with the cap and equal or zero values;
  - steps for 2 to 4 boxes: in order, `DIAGRAM_STEP_S` apart, each sliding at least 20 px, with an arrow drawing between each pair;
  - 24 W labels (and 12 W steps values) fit the area or their box at 30 px or more;
  - model text shows literally and never becomes a tag;
  - `test_acceptance` runs on diagram-demo's five diagrams.
- `tests/visuals/test_router_diagram.py` (new, p3c-router-diagram):
  - background once, from 0 to `timings[-1].end + SCENE_TAIL_S`;
  - one diagram call per keyed scene, from its span start to the next diagram's start;
  - a keyless scene holds the diagram before it, and scene 1 without a key shows the bare background;
  - no set and no overlays;
  - chart and steps with no key take the set fallback;
  - the real modules give a clean scenes file.
  It is written against router-paint's `build_scenes_ass(..., *, painted)` and spans read by `.index`.
- `tests/render/test_diagram_render.py` (new, heavy, p3c-router-diagram's acceptance):
  - renders diagram-demo through `render_one.render`;
  - QA passes; the diagram route is taken (the five kinds in order);
  - compose seconds scaled to 90 s stay under RENDER_BUDGET_S. The 65 s and 90 s figures are printed and written to `out/logs/diagram-render.json`;
  - golden frames through `media.extract_golden_frames`;
  - the corner pixel is `DIAGRAM_BG_RGB` at three times, and the counter scene's accent pixels more than double (plus 2,000) from its start to its settled frame.
- `tests/test_render_constants_diagram.py` (new, runs on main): the D3 palette, the area inside the safe zone and above the caption band and bigger than the spike's box, a 24 W label fitting at the floor, and the ratio.
- Task YAMLs:
  - `20_diagram.yaml` notes rewritten. They cover the G6 look, the geometry rules, reusing overlays' font reader, and a layout that passed the tests. Its context file is now this handoff instead of `p3c-diagram-spike.md`, which is not on main.
  - `21_router_diagram.yaml` notes now carry the interface the tests pin. This handoff is added to its context files.
- PRD.md: a new section "Phase 3c: diagram scenes (render side)", rows R20d.1 to R20d.4. workflow.md: the matching criterion-to-test rows.
- `.harness/locks.yaml`: no edit. `tests/**` and `pipeline/constants.py` already cover every new path.

## Decisions made
- **No statement line.** The spike drew each scene's `on_screen_text` on top, and the YAML signature `diagram_events(kind, items, start, end)` has no place for it. The painted path does not show it either. It is left out (YAGNI); see the owner items.
- **The bigger layout** keeps the spike's x (30 px inside the safe zone). It runs y 320 to 1010 instead of 500 to 980, which is 690 px against 480. Everything a diagram draws stays inside it, so the captions are never covered. The settled drawings must span 75% of its height, which turns "the content filled only the top half" into a check.
- **Label floor 30 px holds.** The spike's "24 W fits only at 28 px" left out libass's ascent-plus-descent scaling (1.219). Measured with `tests/visuals/font_widths.py`, 24 W fits 792 px at about 35 px. A single line is enough, with no wrapping.
- **Measured widths are not a constants table.** overlays.py (task branch) already reads advances from the font file. p3c-diagram is told to import that reader, not copy it.
- **The count-up is shared.** Counter, percent and compare values all call `overlays.count_up_events` through the module, and fills and bars grow over the same `COUNTER_STEPS * COUNTER_STEP_S` (3.0 s). The spike's 1.5 s is not used.
- **The compare size is area,** so bars and 2D shapes read the same way. Item order is top to bottom when stacked, else left to right, not "nearest the label": the scratch run showed that centre distance mismaps a short left-aligned bar.
- **Positions are read at a time.** A `\move` is followed in time (`anchor_at`). Box membership and arrows use the settled positions, and the area check uses the whole move envelope.
- **Hold by extension.** A keyless scene extends the previous diagram call's `end`, as a scene without a painting extends its shot. No extra function.
- **No caption test.** G6 kept the current captions, so `captions_ass.py` stays out of p3c-router-diagram.
- **No particle or cut-in constants.** G6 dropped particles, and the spike has no cut-in value. A scale cut-in on an absolute `\pos(0,0)` drawing would also pivot on the frame origin (lessons.md 2026-11-27).

## Tried and abandoned
- Mapping compare shapes to items by the nearest centre: it mismapped stacked, left-aligned bars in the scratch run. Replaced by reading order.
- A whole-event bounding box for steps boxes: the slide envelope swallowed the arrow between two boxes. Replaced by positions at the settled time.
- A constants table of glyph advances (the advisor's suggestion): overlays.py already measures them from the font, so a table would be a second source.

## Known risks
- **New numbers with no measurement behind them:** the area's top and bottom, DIAGRAM_FILL_MIN 0.75, the label size 60, and the 20 px minimum slide. They come from G6's "bigger, with motion", not from the spike. Visual QA and M1b judge them. If one blocks a good layout, the implementer writes CONTRACT_CHANGE.md.
- **The heavy pixel thresholds are estimates:** corner tolerance 12, accent growth "twice plus 2,000 px", and the settled time at count-up end plus 0.3 s. They have never run.
- **The spike's `sync_ok` was false for every variant.** Streams were 70.0 s against a 69.925 s voice, which is over the spike's own 2-frame check. Production QA compares against DURATION_MATCH_TOLERANCE_S, which the painted renders pass, so `report.passed` is reachable. The heavy test has not run.
- **The router tests assume p3c-router-paint's interface** (the `painted` keyword, one span per scene with `.index`). If router-paint lands differently, these tests need the Architect.
- **The test helpers read geometry as the docstring states.** An implementation that draws through another form (`\an5` drawings, `\org`, rotation) fails even if it looks right. This is deliberate (lessons.md 2026-11-27) and stated in the stub.
- **Overlays' font reader is private** (`_advance_em`) on its task branch. Importing it from diagram.py crosses a private name. If the reviewer objects, the fix is to make it public in a later overlays change.

## Next step
1. Owner: push and merge before p3c-diagram.
   ```
   git push -u origin plan/p3c-contracts-diagram-render
   gh pr create --base main --head plan/p3c-contracts-diagram-render --title "p3c-contracts-diagram-render: diagram render contracts, unit, router and heavy M1b tests" --fill
   ```
2. Orchestrator: add p3c-contracts-diagram-render to `done`. p3c-diagram launches once p3c-overlays is done (wave 9). p3c-router-diagram follows p3c-diagram and p3c-router-paint.
3. Owner decisions (none block the build):
   - **Statement line:** answered 2026-12-02 (yes), see the Amendment.
   - **New layout numbers:** the area (y 320 to 1010), the fill share, the label size 60 and the slide. These are first guesses at "bigger", to be checked at M1b.

## Docs
- Applied: PRD.md section 4 (R20d.1 to R20d.4); workflow.md criterion-to-test rows; task YAMLs 20 and 21.
- Owed at close-out (orchestrator or Scribe):
  - CLAUDE.md Status: wave 7 p3c-contracts-diagram-render done.
  - `.harness/handoffs/orchestrator.md` State.
  - status.yaml and the workflow.md Phase 3 status row.
  - Bring `.harness/handoffs/p3c-diagram-spike.md` to main with its Results filled from `out/spike-diagram/results.json`:

    | Variant | compose s | share | events | MB |
    |---|---|---|---|---|
    | D1 | 19.03 | 0.063 | 3171 | 3.57 |
    | D2 | 18.55 | 0.062 | 3171 | 3.42 |
    | D3 | 19.07 | 0.064 | 3171 | 3.54 |
    | D1p | 21.1 | 0.070 | 3171 | 4.56 |
    | D1m | 17.48 | 0.058 | 3719 | 3.57 |

    D1n did not run. Voice 69.9 s.
  - p3c-replan-animation.md "Diagram scenes": no particles, and the label floor holds (see Decisions).
- Owed at phase close-out: PLAN.md sections 3, 6 and 11 and architecture.md (the diagram path), as p3c-replan-animation lists.
- lessons.md (owed at close-out, not in this task's paths): 2026-12-02. While writing task YAML notes through a Python string, `\an7` and `\fscx` turned into BEL and form feed bytes, and the YAML loader caught it. This is the same mistake as 2026-11-26, in docs rather than code. Rule: write text containing backslashes with the Edit tool or raw strings, and parse every YAML after editing it.

## Evidence
- Scratch reference `diagram.py`, built on the overlays task branch's `count_up_events` and reverted afterwards: test_diagram.py and test_render_constants_diagram.py, 75 passed.
- Six mutants of the scratch were all caught:

  | Mutant | Failed |
  |---|---|
  | one extra lit cell | 5 |
  | uncapped compare | 2 |
  | no slide | 4 |
  | reversed step order | 4 |
  | labels not uppercased | 31 |
  | a small counter box | 3 |

- Scratch router (router-paint spans plus the diagram route, reverted): test_router_diagram.py, 7 passed.
- Against the stub: test_diagram.py, 71 failed (NotImplementedError). Against today's router, test_router_diagram.py fails all 7 on the missing `painted` keyword (router-paint is not built yet). The fakes' parameter names match the stub (`items`), so a keyword call works.
- Full suite without LOOM_TASK, with the repo `tests` shim (lessons.md 2026-11-27): 1828 passed, 626 skipped. `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 38 files. `python tests/docs_check.py`: passed. Every phase3c YAML parses.
- Not run: the heavy test (CI only).
