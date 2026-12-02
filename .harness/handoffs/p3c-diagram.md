# Handoff: p3c-diagram (implementer)

## Goal
Implement `pipeline/visuals/diagram.py` against the stub contracts and the locked tests in `tests/visuals/test_diagram.py`. That means the background, the statement line and the four diagram kinds (counter, percent, compare, steps), drawn as libass events in the G6 D3 look.

## Status
done, on branch `task/p3c-diagram` (from origin/main 9502683), committed, not pushed. test_diagram.py has no heavy tests, so nothing waits on CI for this task. Visual QA happens on p3c-router-diagram's golden frames.

## What changed
`pipeline/visuals/diagram.py` (only file):
- **`background_events`:** one full-frame `DIAGRAM_BG_RGB` drawing on layer 0.
- **`statement_events`:**
  - Words are split on any whitespace, then wrapped greedily within the area's width (804 px), trying sizes from 64 down to 44. The first size that fits in two lines or fewer wins.
  - If no size fits, the text is cut at 44 px. It keeps the longest run of leading words that still fits with "..." after it. A word too long for a line alone, or a first word that leaves no room for the dots, is cut at a character.
  - One line sits at the zone's middle (y 375). Two lines sit 0.55 of the size above and below it.
  - The last word is set in the accent through an inline `\1c` block. The rest is escaped with `escape_ass_text`.
- **`diagram_events`:** dispatches to `_counter`, `_percent`, `_compare` and `_steps`, and raises ValueError for an unknown kind or an item count outside `DIAGRAM_ITEMS`. Layout follows the task YAML's hint:
  - **counter:** label row at y 490, container from x 124 to 444 and y 540 to 1000, fill rising to 0.75 of the box, number at (680, 770);
  - **percent:** 40 px cells on a 46 px pitch from (100, 540). Cell k lights when the eased count reaches k, as one accent event per cell. The number is at (721, 767);
  - **compare:** bars at y 540 and 810, 180 px thick, on tracks from x 90 to 560. A bar's length is the full length times max(v/top, 1/MAX_RATIO), and equal when top is 0. Labels are `\an4`, 40 px above each bar. The numbers count up at x 744;
  - **steps:** boxes from y 530 to 1000 with 50 px gaps. Each box, label and value slides 40 px down by `\move` and fades in.
    - An arrow (shaft plus head) in each gap draws in by an animated `\clip` when the next box appears.
    - The last box's outline is in the accent.
    - With a value, the label sits at 0.32 of the box and the value at 0.72.
- **Fills and bars:** they grow per frame with the count-up's own cubic ease-out, over the count-up's own duration (`_count_s` mirrors its step maths for short scenes). A single settled event then holds to `end`.
- **Numbers:** all go through `overlays.count_up_events` (called through the module) at `OVERLAY_NUM_FONT_SIZE`, with `palette=DIAGRAM_PALETTE`. Its safe-edge fit shrinks them.
- **Text events:** every one sets `\q2`, so Card style's DATA_PANEL margins cannot wrap a fitted line, plus an inline `\fs`, `\bord0` and `\shad0`. Sliding text is written with `dialogue` directly and carries a `\move` and no `\pos`, because libass keeps only the first of the two.

## Decisions made
- **Label fit:** a local `_fit` fits labels to the AREA width, or to the box's inner width minus the outline. `overlays._fit_size` fits to the safe edges, which are wider than the area.
- **Slide distance:** 40 px, not the YAML's 60. At 60 a box starts 10 px over the box above it. The test asks for at least 20.
- **Local `_shape` and `_text` instead of ass_kit's helpers:**
  - `shape_event` needs an `art.Shape` and a palette key, and has no plain-colour or `\an7` form.
  - `text_event` always writes `\pos` and escapes the whole body. So it can neither slide nor put the statement's accent block mid-line.
- **Number column:** compare bars stop at x 560, so the widest value at x 744 does not overlap the longest bar.

## Tried and abandoned
none

## Known risks
- **Private font reader:** diagram.py imports `overlays._advance_em` and `overlays._LIBASS_EM_SCALE`, as the task required (import, do not copy). This crosses a private name in overlays.py. The fix is to make the reader public in a later overlays change, which is outside this task's paths.
- **Layout numbers outside constants.py:** the pixel positions, gaps, the slide distance, the outline widths 2 and 3, the fill alpha and the statement spread are named private module constants in diagram.py, derived from `DIAGRAM_AREA` where possible. CLAUDE.md says numbers live in `pipeline/constants.py`, but that file is outside paths_allowed. A later constants task can move them.
- **Borrowed timings:** fade-in and slide durations reuse `OVERLAY_FADE_S`, and the number size reuses `OVERLAY_NUM_FONT_SIZE`. Neither has a DIAGRAM_ constant.
- **Unchecked visual details:** the look is unverified on a real render. Visual QA should check:
  - the arrow `\clip` draw-in;
  - number placement against the counter box and the percent grid;
  - the steps text size in a four-box scene with values (32 px);
  - `\fad` on the outline drawings.
- **Number fade and drift:** `count_up_events` fades each number out over the last `OVERLAY_FADE_S` before `end` and drifts it up 24 px over the span. The diagram's boxes, fills and labels hold solid.
  - When the router extends `end` over held scenes, the drift stretches out, and the number vanishes just before the next diagram.
  - This comes from the contract, which requires the shared counter, so it is not a diagram.py bug. A fix would need a hold or no-drift option in overlays.
- **Lengthened labels:** `label.upper()` can lengthen a label (for example "ß" becomes "SS"). The fit then shrinks it, and an extreme case could go under DIAGRAM_LABEL_MIN_PX. validate's length cap counts the raw label.

## Next step
1. Owner: push and open the PR.
   ```
   git push -u origin task/p3c-diagram
   gh pr create --base main --head task/p3c-diagram --title "p3c-diagram: diagram scenes as libass events" --fill
   ```
2. Gate 2 review, then p3c-router-diagram (visual QA on its golden frames).

## Docs
- None inside paths_allowed.
- Owed at close-out: CLAUDE.md Status (p3c-diagram done); status.yaml; `.harness/handoffs/orchestrator.md` State.
- Backlog candidates for the orchestrator:
  - make overlays' font reader public;
  - move diagram layout numbers into constants.py if the reviewer wants them there.

## Evidence
- `tests/visuals/test_diagram.py`: 91 passed, including test_acceptance, run with LOOM_TASK=p3c-diagram and a namespace `tests` shim (lessons.md 2026-11-27).
- Full suite (same shim): 2215 passed, 170 skipped.
- `ruff check pipeline/visuals/diagram.py`: clean. `mypy --strict pipeline/`: no issues in 38 files. `python tests/docs_check.py`: passed.
