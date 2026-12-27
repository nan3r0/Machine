# Handoff: p3i-ink-fullscreen (Architect, contract fix)

## Goal
Owner decision 2026-12-27 (docs/DESIGN.md): the drawing fills the whole screen, with no bare caption band and no fade. Fix the p3i-ink contract before p3i-ink starts, so it never builds the band or the fade.

## Status
done (contract only; the changed tests skip until p3i-ink implements ink.py, see Evidence)

## What changed (and why)
- `pipeline/constants.py`: `BOARD_FADE_PX` removed. `BOARD_CAPTION_RGB` is now the spike's (34, 34, 34) (style D in `captions()` of spike/toon/b9/sample.py, `&H00222222`), and new `BOARD_CAPTION_OUTLINE_PX, BOARD_CAPTION_OUTLINE_RGB = 8, (255, 255, 255)` (the spike's outline). This is how the caption stays readable over a drawing: dark text with a thick white outline reads over paper and over solid ink. `BOARD_CAPTION_TOP` stays: it is where the caption's row starts. `BOARD_FOCUS` y is now the middle between `SAFE_TOP_PX` and `BOARD_CAPTION_TOP` (800, was 770), so the subject is not under the caption.
- `pipeline/visuals/board/ink.py`: the `frame` docstring paints to every edge, clears and fades nothing, and says the renderer lays the caption over the finished frame.
- `tests/visuals/board/test_ink.py`: the band and fade test is replaced by `test_the_drawing_fills_the_whole_frame_with_no_band_or_fade` (a mark over everything gives an all-ink frame, caption rows included; no marks give exact paper everywhere; shape and dtype kept). `test_acceptance` loses the bare-caption assert and the docstring clause. Every other case is unchanged.
- `docs/DESIGN.md` Caption section: names the colour and outline constants and `BOARD_CAPTION_TOP`, says why the outline keeps it readable, and replaces the false "p3i-scene-contracts removes BOARD_FADE_PX" line with the `BOARD_FOCUS` rule.
- Corrected a false claim: the spike's caption is at `\pos(540,1370)`, middle-centred (about y 1338 to 1402), above `SAFE_BOTTOM_PX`; the "y 1500" in the old constants comment and p3i-plan is the spike's water line. The constants comment no longer cites it, and DESIGN's "Different from the reference" drops the "caption stands higher" bullet (our row's middle is y 1376). The y 1500 line in p3i-plan's Decisions made stays as history.
- `spec.md` constants row: caption row, size, colour, outline and camera focus.
- `.harness/handoffs/p3i-plan.md`: the "Nothing over the caption" row now says the renderer guarantees it; the Known risk is marked resolved; wave 1 puts this task before p3i-ink.
- `.harness/tasks/phase3i/07_ink.yaml`: `depends_on` adds `p3i-ink-fullscreen`.

## Decisions made
- Caption colour and outline come from the approved spike, not new numbers, so DESIGN's "Different from the reference" needs no new line (the spike also had no band or fade).
- The outline numbers are constants now, because the task asks the contract to say how the caption stays readable; p3i-render uses them.
- No new test for the caption itself: it is drawn by p3i-render, whose tests come from p3i-scene-contracts.

## Tried and abandoned
- A throwaway fills-only `ink.frame` to prove the new test passes full screen and fails with the old band: the lock hook refused the file both in the scratchpad and in `out/` (outside `paths_allowed`). Left to p3i-ink, whose implementation runs the test.

## Known risks
- The new frame test has not run against any implementation yet; p3i-ink is the first to run it. By hand: at `View(300, -200, 0.7)` with focus (540, 800) the 10,000 px box spans about x -3170 to 3830 and y -2560 to 4440, so it covers the frame; in `test_acceptance` the page at zoom 2 spans y 500 to 1100, so its checks hold with the new focus.
- `BOARD_FOCUS` moved 30 px down; any spike-derived placement in later tasks should read the constant, not 770.

## Next step
Merge this branch, then start p3i-ink.

## Docs
Done here: docs/DESIGN.md, spec.md, .harness/handoffs/p3i-plan.md, task YAML 07. For the close-out (outside `paths_allowed`):
- PRD.md R25.1 (line 195): replace "and the caption's rows are always bare paper" with "and the drawing fills the whole frame, caption rows included, with no band or fade".
- `.harness/status.yaml`: add `p3i-ink-fullscreen` as done once merged, and its row in workflow.md.
- CLAUDE.md Status: one line that the full-screen contract fix merged before p3i-ink.
- architecture.md: done, the `ink` sentence in section 1b (Gate 2 round 1).

## Evidence
- `ruff check` on the three changed code files: all checks passed.
- `mypy --strict pipeline/`: no issues in 64 source files.
- `pytest -q tests/visuals/board .harness/tests`: 72 passed, 77 skipped (test_ink.py skips: p3i-ink is not done and is not LOOM_TASK).
- `BOARD_FADE_PX` now appears only in handoffs and this task's YAML.
- `python tests/docs_check.py` not run locally (not on the unprompted command list); CI runs it.
