# Handoff: p3h-shots-b (implementer, Phase 3h wave 5)

## Goal
Implement `pipeline/visuals/shots/moving.py` (locate, timeline, timeline_texts, xray, crack, travel) to
its docstrings, the locked tests in `tests/visuals/shots/test_moving.py` and the Gate 2 round 1 rulings
(task YAML notes, `.harness/handoffs/p3h-shots-b-round1.md`).

## Status
Done, ready for Gate 2 round 2. All 36 cases in `test_moving.py` pass. The task has no heavy tests.

## What changed (and why)
- `pipeline/visuals/shots/moving.py`
  - locate: `globe.find` / `globe.paths` rings. The sea is an `_ellipse` polygon whose chord count follows
    `draw.POLYGON_SUPERSAMPLE`. Land, marine caps, country and state go through a scratch mask and a
    vertical two-stop gradient (`_gradient_fill`); outlines are traced per segment with off-screen culling
    (`_trace`). A pop under 1 px returns an empty layer (`globe.paths` divides by r0).
  - timeline: page (TOON_CAL_SIZE fitted to SHOT_SUBJECT_BOX = 780 x 741, header TOON_CAL_HEAD share) with
    two hinge holes and an ink outline of SHOT_LINE_PX; falls in with look.pop + SHOT_ENTER_FALL_PX. With
    an end date it flips over SHOT_FLIP_S about the date's line (height |cos(pi p)|, never thinner than the
    outline), start header gold, end header red.
  - timeline_texts: `ass_kit.text_event`, `LOOK_RGB["line"]` ink at the page body centre, shot clock
    inverted with `look.shot_time`. The start date flattens (`\t \fscy0`) up to the halfway turn, the end
    date unfolds from it. Each date is one line, SHOT_TEXT_SIZE or smaller (`diagram._fit`) so it fits
    `_PAGE_W - 4 * SHOT_LINE_PX`.
  - xray: inner fitted to SHOT_XRAY_INNER_SHARE of the shell's width and height (`_inner_width`), shell
    halves close over SHOT_XRAY_CLOSE_S, scan bar of SHOT_LINE_PX, rows above it replaced by flat xray
    shell with the inner clipped inside.
  - crack: the fully opened crack (subject + column overlap + SHOT_PAIR_GAP) fits SHOT_SUBJECT_BOX, then
    push and pop scale all of it, gap included. Inner sized by `_inner_width` and held at the middle of the
    gap. Until the crack opens only the whole sprite is drawn.
  - travel: subject reaches TOON_FOCUS at SHOT_REVEAL_S on the shot clock and holds.
- The branch sits on `origin/architect/p3h-shots-b-round1`. The old cherry-picked constants and
  CONTRACT_CHANGE commits were dropped (all upstream). The line 87 test typo reported earlier in
  CONTRACT_CHANGE.md is resolved by the Architect; that file is gone.

## Decisions made
- Text style is `ass_kit.text_event` (CARD_STYLE), matching shots-a. CARD_STYLE margins leave 820 px, wider
  than the date limit, so no `\q2` is needed.
- `diagram._fit` is private; reused because the ruling names it.
- No new constants. Derived: scan bar half width is the shell's half width; hole radius scales
  TOON_CAL_HOLE[0] by page width; page headers are LOOK_TINTS gold then red.
- `_subject` is a copy of shots-a's private helper; fold the two once both are on main.

## Tried and abandoned
- `draw.disc` for the globe sea: unclipped grid, memory blow-up when zoomed.
- `draw.outline` per ring for globe outlines: seconds per frame.
- Turning the timeline page about its middle: the date does not move, so it left the squashing page (the
  earlier claim that it stayed inside was wrong). A hinge-at-top flip had the same problem.
- Inner at a share of the outer width only: it poked out of flat shells.

## Known risks
- Visual QA used blob sprites only. Stills in `out/qa/` (not committed). Date text in them is a Pillow
  approximation ("approx" in the name), not libass output. Real sprites and libass untested.
- The share rule hides the inner behind convex outer shapes; a sprite with holes or a deep notch in the
  middle can still show it early.
- A very flat shell with a tall inner gives a very small inner (visible in the x-ray still).
- A 24 character date shrinks a lot (all capitals to about 35 px). Typical dates stay large.
- A strongly slanted crack makes the subject smaller, since the opened width has to fit the box.
- Locate: the zoom ends at 3.2 s, past SHOT_REVEAL_S, so a short beat's critic frame shows it about 5 per
  cent short. A zoomed frame takes a few seconds; measure on CI.
- Travel is static after SHOT_REVEAL_S apart from the push.
- Crack draws no ink along the cut edges (`look.tinted` ignores `Sprite.stages`).
- The date text is ASS over the frame, so grain and vignette do not touch it, as with captions.

## Next step
Gate 2 round 2 with visual QA.

## Docs
- none. Once p3h-render lands, its `over_ass` header needs the Card style that `ass_kit.text_event` uses.

## Evidence
- `pytest tests/visuals/shots/test_moving.py`: 36 passed.
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 58 files.
- Full `pytest`: 3160 passed, 243 skipped (heavy and other tasks' stubs). `tests/docs_check.py`: passed.
- `tests/scope_check.py task/p3h-shots-b origin/architect/p3h-shots-b-round1`: no violations.
