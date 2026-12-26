# Handoff: p3h-shots-b (implementer, Phase 3h wave 5)

## Goal
Implement `pipeline/visuals/shots/moving.py` (locate, timeline, timeline_texts, xray, crack, travel) to
its docstrings and the locked tests in `tests/visuals/shots/test_moving.py`.

## Status
Partial: code done, 11 of 12 locked tests pass. `test_crack_opens_a_gap` cannot pass as written: line 87
reads `area(with_inner)` on a `Picture` (needs `.front`), which raises TypeError for any drawer.
`CONTRACT_CHANGE.md` has the one-line fix. With `.front` the assertion holds (areas 583002 > 542829,
checked by hand). The acceptance test (`test_xray_scans_the_shell_...`) passes. Not run: heavy tests (none
in this task).

## What changed (and why)
- `pipeline/visuals/shots/moving.py`: all six functions, using the Architect's rulings (SHOT_LINE_PX,
  SHOT_GLOBE_LINE_PX, SHOT_GLOBE_CAP_ALPHA, SHOT_FLIP_S, derived page size and header).
  - locate: `globe.find` / `globe.paths` rings. The sea is an `_ellipse` polygon whose chord count follows
    `draw.POLYGON_SUPERSAMPLE` (not `draw.disc`, which does not clip its grid and would allocate about 6.5k
    x 6.5k at full zoom). Land, marine caps, country and state are filled into a scratch mask per call and
    composited through a vertical two-stop gradient (`_gradient_fill`); outlines are traced per segment
    with off-screen culling (`_trace`). A pop under 1 px returns an empty layer (`globe.paths` divides by r0).
  - timeline: page (TOON_CAL_SIZE fitted to SHOT_SUBJECT_BOX = 780 x 741, header TOON_CAL_HEAD share) with
    two hinge holes (TOON_CAL_HOLE scaled to the page), ink outline SHOT_LINE_PX, falls in with look.pop +
    SHOT_ENTER_FALL_PX. With an end date it turns about its middle over SHOT_FLIP_S (height
    |cos(pi p)|, never thinner than the outline), start page header gold, end page header red.
  - timeline_texts: `ass_kit.text_event` (like shots-a's `many_texts`), `LOOK_RGB["line"]` ink at the page
    body centre. The shot clock is inverted with `look.shot_time(1.0, end - start)`. Dates appear when the
    page has landed; the start date flattens (`\t \fscy0`) up to the halfway turn, the end date unfolds
    (`\fscy0 \t \fscy100`) from it.
  - xray: inner at SHOT_XRAY_INNER_SHARE (entrance pop + fall), shell halves close over SHOT_XRAY_CLOSE_S
    from WIDTH apart (a whole shell once closed, to avoid a seam), scan bar `draw.stroke` of SHOT_LINE_PX
    across the shell's width, rows above it replaced by flat xray shell with the inner clipped inside.
  - crack: halves moved apart by (measured column overlap of main and piece + SHOT_PAIR_GAP) over
    SHOT_CRACK_S; `inner` behind them at SHOT_XRAY_INNER_SHARE of the subject's width.
  - travel: subject reaches TOON_FOCUS at SHOT_REVEAL_S on the shot clock and holds; before that it is
    `SHOT_TRAVEL_PX_S x (SHOT_REVEAL_S - ts)` back along the direction.
- `CONTRACT_CHANGE.md`: the test typo above.
- The branch carries the cherry-picked constants commit bffbae4 (from `origin/architect/p3h-shots-a-constants`,
  e424692: `SHOT_ENTER_FALL_PX`, PR #403). It is a dev-only commit: drop it when the branch is rebased onto main
  after #403 merges. `scope_check.py` flags it (and the Architect's two task YAML edits) as violations: expected.

## Decisions made
- Text style is `ass_kit.text_event` (CARD_STYLE), matching shots-a, not `captions_ass.STYLE_NAME` as the
  earlier partial handoff planned: p3h-render's `over_ass` then needs one style header for both texters.
- No new constants. Numbers I derived: scan bar half width is the shell's half width (its round caps add
  half the bar thickness, no spike overhang); hole radius scales TOON_CAL_HOLE[0] by page width over
  TOON_CAL_SIZE[0]; header colours of the two timeline pages are LOOK_TINTS gold then red (the page must
  look different after the flip or the numpy frame would repeat, which the locked test also needs).
- The globe uses the shot clock like every shot (`ts = look.shot_time`), so a short beat plays it faster.
- `_subject` is a copy of shots-a's private helper (posed.py is not merged yet); fold the two once both
  tasks are on main (a one-line move into `look` or `types`).

## Tried and abandoned
- `draw.disc` for the globe sea: unclipped grid, memory blow-up when zoomed. Replaced by an `_ellipse` polygon.
- `draw.outline` per ring for globe outlines: seconds per frame. Replaced by per-segment `_trace` with culling.
- A hinge-at-top page flip: the date text (ASS, scaled about its own centre) would drift off the page.
  Turning about the page middle keeps the squashing text inside it.
- Writing module-local line widths and flip spans: dropped for the Architect's constants (earlier round).

## Known risks
- Visual QA (stills at critic times with blob sprites, `out/qa/`, not committed): locate, timeline,
  xray, crack, travel look right in the toon look (flat fills, ink outline, hard shadow, no glow, no dust).
  Real sprites untested. The blob fixture draws small nubs at four points; that is the fixture, not the drawer.
- Locate: `GLOBE_ZOOM_AT + GLOBE_ZOOM_S` = 3.2 s is past SHOT_REVEAL_S = 3.0, so on a short beat the critic
  frame shows the zoom about 5 per cent short. Untested.
- Locate cost: about 3 s for a fully zoomed Greece frame in the test (many rings); a 4 s beat is about 120
  frames, spread over SHOTS_WORKERS. Measure on CI.
- Travel is static after SHOT_REVEAL_S apart from the push; a long beat has no motion after 3 s.
- Crack draws no ink along the cut edges (`look.tinted` ignores `Sprite.stages`).
- A long timeline date (up to 24 chars, SHOT_TEXT_SIZE 150) is wider than the page; libass wraps it inside
  the CARD_STYLE margins. Judge on real dates at the first render.
- The date text is ASS over the frame, so grain and vignette do not touch it, as with captions.

## Next step
Architect applies the one-line change in `CONTRACT_CHANGE.md` to the locked test, then this task passes
Gate 1 in full. Rebase onto main after #403 merges and drop commit bffbae4.

## Docs
- none (spec.md and architecture.md list SHOT_* by the Architect already). Once p3h-render lands, its
  `over_ass` header needs the Card style that `ass_kit.text_event` uses.

## Evidence
- `pytest tests/visuals/shots/test_moving.py`: 11 passed, 1 failed (the line 87 typo). `pytest
  tests/visuals/shots`: 1 failed, 11 passed, 47 skipped (the other tasks' stubs).
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 56 files.
- Full `pytest`: 3059 passed, 319 skipped, 1 failed (the same test).
- `scope_check.py task/p3h-shots-b origin/main`: violations only for the two Architect YAML edits and the
  cherry-picked `pipeline/constants.py` (expected).
