# Handoff: p3h-shots-polish

## Goal
Fix the visual QA flaws of the shot library: safe rows for every kind, the act and crack drawing flaws, the
worker error and sprite decode limits, and (round 2) small copies in many and a cross that hid its subject.

## Status
partial: awaiting CI. The code of both rounds is complete and local gates pass. The new FFmpeg options have not
run against a real FFmpeg; the heavy tests of `tests/visuals/toon/test_sprites.py` do that in CI.

## What changed (and why)
Round 2 (`shots/posed.py` only):
- many: takes the column count that lets the copies be biggest, on a grid centred on SHOT_FOCUS's x, so 2 or 3
  copies fill the field. The number is centred on the same x.
- versus: the cross is sized from the struck subject's smaller drawn side, so a wide subject still shows.

Round 1:
- `shots/look.py`: `push` takes the beat's length and is 1 at its end, so a fitted subject ends inside its box.
  `tinted` inks a part along the cut, sized from the sprite so it is about SHOT_LINE_PX on screen.
- `shots/posed.py`, `shots/moving.py`: centred on SHOT_FOCUS, every push but detail's gets the length. versus
  uses SHOT_VERSUS_FIT alone. A many shot's number starts at the top safe line and its copies stand under it.
- `shots/act.py`: no point sparkle, a sitting coat ends at the seat, the walk phase is counted from the critic
  frame so that frame is a full stride.
- `shots/act_stage.py`: the lab has an outlined strip along the wall and scrolling seams under the captions.
- `shots/__init__.py`: a worker's error is cut to SHOTS_ERROR_CHARS and sent without its cause.
- `toon/sprites.py`: `decode` reads one frame and caps its pixels.

## Decisions made
- many: equally big copies go to the grid with fewer columns, which leaves fewer gaps in the last row.
- Against the Architect's round 2 patch: one helper gives a cell's size and both the choice of grid and the
  layout use it, so rows are counted in one place. The drawing is meant to be the same.
- `-max_pixels` uses the width rounded up to 64. FFmpeg compares the cap with the aligned width
  (`ff_get_buffer`, libavcodec/decode.c), so plain w x h would refuse a valid 660 px wide image. The exact byte
  count check still refuses any other size. The 64 is a private constant in `sprites.py`: a fact about FFmpeg,
  not a tunable.
- Against the round 1 patch: `_drop` gets a width with the push already in it; the sit hem needs no `min`; the
  lab floor starts at the ground line, since the stroke that hid its first 4 px is gone.

## Tried and abandoned
- Plain w x h for `-max_pixels`: dropped before running, for the reason above.

## Known risks
- Entrance overshoot (kept by ruling, in the backlog): `look.pop` peaks at 1.10 and the fall dips below its
  end, so for a few frames after the cut a subject can leave the free rows. Measured on blobs in a 2.1 s beat:
  a tall hero reaches y 1201 for 3 frames, so its shadow is about 25 px into the caption rows. many and versus
  went at most 5 px past y 1168 and their shadows stayed off the captions. In a 9 s beat nothing passed 1168.
- Copies that are still falling in can pass behind the lower edge of a many shot's number (12 wide copies
  reach y 423, the number's line box ends at 438).
- A very flat struck subject gets a small cross (ruled).
- Run puffs: their hard shadow reaches the caption rows (backlog).
- Stills use blob sprites, so the hero mark, the crack line and thin cause pairs still need painted sprites
  (backlog).
- The closing xray halves lose their ink line at the moment they become the whole shell, as ruled.

## Next step
CI, then visual QA of `out/qa/round2/`. Merge after p3h-render.

## Docs
- `lessons.md`: add "FFmpeg checks -max_pixels against the aligned width, so allow for the alignment (64)".

## Evidence
Round 2, on the merge of `architect/p3h-shots-polish` (0811bd2):
- `ruff check .`, `mypy --strict pipeline/` (59 files), `python tests/docs_check.py`: clean.
- `test_polish.py`: 55 passed. Under their own LOOM_TASK: test_look 19, test_act 11, test_posed 10,
  test_moving 36 passed; test_render, test_render_one_shots and test_sprites_ink_edge 29 passed, 2 skipped
  (heavy).
- Sprites, preflight and paint sprites: 74 passed, 4 skipped (2 heavy, 2 ink edge, run above).
- Full suite with LOOM_TASK=p3h-shots-polish: 3262 passed, 314 skipped (35 heavy, 184 that need Linux tools,
  95 of tasks not done).
- 68 stills through `frame_at`, plain and marked, in `out/qa/round2/` (not committed): many with 2, 3, 5, 7 and
  12 copies, with and without a number, and versus. Numbers are ASS text and do not show in them.

Round 1 (7fe3424): 44 of 44 in `test_polish.py`, full suite 3168 passed, 301 skipped; 89 stills in `out/qa/`.
