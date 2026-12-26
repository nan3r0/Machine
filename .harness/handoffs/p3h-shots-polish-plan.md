# Handoff: p3h-shots-polish-plan (Architect)

## Goal
Rule on the visual QA flaws of the shot library and define one small task, p3h-shots-polish, that fixes them.

## Status
Done. The branch starts from `task/p3h-render` (a3eccd4) and merges after it. The task is built next.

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

## Tried and abandoned
- Capping the push instead of fitting its end: the zoom would stop in the middle of a long beat.
- Keeping the centre at y 810: the free height would drop from 880 to 717 px.

## Known risks
- The new constants act before the code does: until the task merges, the hero mark sits lower on the subject.
- Subjects are a little smaller: a square hero is 730 px wide at the critic frame of a 9 s beat (was 927).
- Stills used blob sprites only. The mark, the crack line and thin cause pairs need painted ones (backlog).
- FFmpeg did not run here: `-max_pixels` with a real JPEG waits for the heavy tests of `test_sprites.py` in CI.

## Next step
Merge after p3h-render, then launch p3h-shots-polish. Visual QA of its stills with painted sprites.

## Docs
- none. spec.md and architecture.md do not describe these sizes.

## Evidence
- `LOOM_TASK=p3h-shots-polish pytest tests/visuals/shots/test_polish.py`: 31 failed, 13 passed on the current code
  with the new constants. The 13 are guards. With the old constants the safe area and number cases also fail
  (16 of 28; marks from y 144).
- With an uncommitted scratch fix: 44 passed; `ruff` and `mypy --strict pipeline/` clean; the tests of
  p3h-render, p3h-shots-a, p3h-shots-b, p3h-act and p3h-look pass (heavy ones skipped). With the constants alone
  the first four pass too.
- Without `LOOM_TASK`: `tests/visuals` 569 passed, 163 skipped; full suite 3124 passed, 345 skipped (heavy, unbuilt
  tasks, Linux only); `tests/docs_check.py` passed.
- 24 stills of the scratch result were looked at with the safe rows marked, all kinds.
