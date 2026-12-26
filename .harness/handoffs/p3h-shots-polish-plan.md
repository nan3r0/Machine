# Handoff: p3h-shots-polish-plan (Architect)

## Goal
Rule on the visual QA flaws of the shot library and define one small task, p3h-shots-polish, that fixes them.

## Status
Done. The branch has `origin/main` merged in. Round 2 rules on two shots found weak in visual QA of the
built task (7fe3424).

## What changed (and why)
- `.harness/tasks/phase3h/21_shots_polish.yaml`: the task, with the rulings and docstring wording.
- `tests/visuals/shots/test_polish.py` (new, owned by the task, so it skips until the task is active or done).
- `pipeline/constants.py`: new `SHOT_FOCUS` (540, 728.4) and `SHOTS_ERROR_CHARS` (300). `SHOT_SUBJECT_BOX` is the
  free rows, 780 x 880.8 (was 940), and now bounds the end of the push. `SHOT_MARK_SIZE` 130 (was 170),
  `SHOT_MARK_OFFSET` (290, -270) (was -470), `SHOT_VERSUS_FIT` 0.95 at the end of the push (was 0.85 before it).
- `20_retire.yaml` depends on this task too, since both may edit `toon/sprites.py`.
- `.harness/backlog.md`: three rows.

## Decisions made
1. Point sparkle: deleted. Moved clear of the lens it would still be a loose graphic.
2. Captions, every kind: one cause. Shots were centred on y 810 in a box of 940 px and then grew by 3% a second
   without limit. They are now centred on the free rows (288 to 1168) and the push ends at the box, whatever
   the beat's length. hero, many, versus, cause, xray, crack, travel and the timeline page all failed; many of
   2 copies and act passed. The rule covers the hard shadow as well.
   `detail` (it overflows on purpose) and the globe itself are exempt. The globe's lit place is tested.
3. Hero mark: smaller, and on the subject's top right corner, under SAFE_TOP_PX.
4. Lab floor: an outlined strip along the wall and scrolling seams below the captions. The caption rows stay
   one colour.
5. Sit: the coat ends at the seat.
6. Walk and carry: the walk phase is counted from the critic time, so that frame is always a full stride. Run
   gets the same shift, untested because its puffs cover the back shoe.
7. Crack: an ink line along the cut, scaled with the sprite. The closing xray halves get it too.
8. Worker errors: cut in the worker. Sprite decode: taken here. `p3h-render-rulings.md` item 10 lists it for
   p3h-workflow-a, but `architect/p3h-workflow-a-tests` (d9eab98) does not give that task `sprites.py`.
   `-max_pixels` caps the output; `-fs` would not stop one oversized frame.
9. Found on the way: a many shot's number (y 363 to 513) overlapped the top row of copies. It moves up and the
   copies stand under it.

10. Round 2 (visual QA of 7fe3424), many: copies were sized for 12 whatever the count, so 2 or 3 stood tiny and
    left of centre. Each count now gets the grid with the biggest copies, centred on x 540. This drops the
    p3h-shots-a rule that more copies cover more of the frame: 5 copies may cover less than 4. Every count
    from 2 to 12 covers at least 30% of the field. The number moves to x 540 too.
11. Round 2, versus: the cross is 0.6 of the struck subject's smaller side (was 0.7 of its width). It stays in
    the subject's box and hides at most 60% of it. A very flat subject gets a small cross.
12. Round 2, entrance overshoot: not one line (`posed._drop` and `moving._entrance`), so backlog.
13. Round 2, `-max_pixels`: the cap uses the width rounded up to 64. The test now uses a 660 px wide header, so
    plain w x h fails it.

## Tried and abandoned
- Capping the push instead of fitting its end: the zoom would stop in the middle of a long beat.
- Keeping the centre at y 810: the free height would drop from 880 to 717 px.

## Known risks
- The new constants act before the code does: until the task merges, the hero mark sits lower on the subject.
- Subjects are a little smaller: a square hero is 730 px wide at the critic frame of a 9 s beat (was 927).
- Stills used blob sprites only. The mark, the crack line and thin cause pairs need painted ones (backlog).
- FFmpeg did not run here: `-max_pixels` with a real JPEG waits for the heavy tests of `test_sprites.py` in CI.

## Next step
Merge this branch into `task/p3h-shots-polish`, apply round 2 in `posed.py`, then Gate 2 and visual QA of the
many and versus stills.

## Docs
- none. spec.md and architecture.md do not describe these sizes.

## Evidence
Round 2:
- `test_polish.py` with 7fe3424's code and the new constants: 12 failed, 43 passed. With an uncommitted scratch
  fix of `posed.py`: 55 passed, and the shot tests of p3h-render, p3h-shots-a, p3h-shots-b, p3h-act and p3h-look
  pass; ruff and mypy clean. 8 stills of many (2, 3, 5 copies) and versus (four shapes) looked at.

Round 1:
- `LOOM_TASK=p3h-shots-polish pytest tests/visuals/shots/test_polish.py`: 31 failed, 13 passed on the current code
  with the new constants. The 13 are guards. With the old constants the safe area and number cases also fail
  (16 of 28; marks from y 144).
- With an uncommitted scratch fix: 44 passed; `ruff` and `mypy --strict pipeline/` clean; the tests of
  p3h-render, p3h-shots-a, p3h-shots-b, p3h-act and p3h-look pass (heavy ones skipped). With the constants alone
  the first four pass too.
- Without `LOOM_TASK`: `tests/visuals` 569 passed, 163 skipped; full suite 3124 passed, 345 skipped (heavy, unbuilt
  tasks, Linux only); `tests/docs_check.py` passed.
- 24 stills of the scratch result were looked at with the safe rows marked, all kinds.
