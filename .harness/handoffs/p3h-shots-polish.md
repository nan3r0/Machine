# Handoff: p3h-shots-polish

## Goal
Fix the visual QA flaws of the shot library: safe rows for every kind, the act and crack drawing flaws, and the
worker error and sprite decode limits.

## Status
partial: awaiting CI. The code is complete and local gates pass. The new FFmpeg options have not run against a
real FFmpeg; the heavy tests of `tests/visuals/toon/test_sprites.py` do that in CI.

## What changed (and why)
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
- `-max_pixels` is not the plain w x h of the task YAML. FFmpeg compares it with the width rounded up to its
  buffer alignment (`FFALIGN(width, STRIDE_ALIGN)` in `ff_get_buffer`, libavcodec/decode.c, read in 4.4, 6.1,
  7.1 and master; at most 64). Plain w x h would refuse valid widths, such as the 660 px of the heavy decode
  test. The width is rounded up to 64; the exact byte count check still refuses any other size. The locked
  test passes as written because its image is 640 px wide.
- The 64 is a private constant in `sprites.py`: a fact about FFmpeg, not a tunable, and `constants.py` is
  outside `paths_allowed`.
- Against the Architect's scratch patch: `_drop` gets a width with the push already in it, not one more
  argument; the many grid uses SAFE_TOP_PX directly; the sit hem needs no `min` (every coat is longer); the lab
  floor starts at the ground line, since the stroke that hid its first 4 px is gone; the crack comment about
  the box now says "at the end of the push".

## Tried and abandoned
- Plain w x h for `-max_pixels`: dropped before running, for the reason above.

## Known risks
- Run puffs: their hard shadow reaches about 30 px into the caption rows (puffs end near y 1204, captions
  start at 1208). Not part of this task's rulings, and `test_polish.py` leaves run out.
- A later JPEG frame up to 63 px wider than the header can still be decoded; the byte count check then refuses it.
- Stills use blob sprites, so the hero mark, the crack line and thin cause pairs still need painted sprites
  (backlog). A wide struck side in versus is mostly hidden by its cross.
- The closing xray halves lose their ink line at the moment they become the whole shell, as ruled.

## Next step
CI, Gate 2, security review of `sprites.decode`, visual QA of the stills in `out/qa/`. Merge after p3h-render.

## Docs
- `lessons.md`: add "FFmpeg checks -max_pixels against the aligned width, so allow for the alignment (64)".
- `.harness/tasks/phase3h/21_shots_polish.yaml`: `-max_pixels <w x h>` should say the width rounded up to 64.
- `.harness/backlog.md`: the run puffs' shadow in the caption rows.

## Evidence
- `ruff check .`, `mypy --strict pipeline/` (59 files), `python tests/docs_check.py`: clean.
- `test_polish.py`: 44 passed. Under their own LOOM_TASK: test_look 19, test_act 11, test_posed 10,
  test_moving 36 passed; test_render 25 passed, 2 skipped (heavy); test_sprites_ink_edge 2 passed.
- Sprites, preflight and paint sprites: 74 passed, 4 skipped (2 heavy, 2 ink edge, run above).
- Full suite with LOOM_TASK=p3h-shots-polish: 3168 passed, 301 skipped (35 heavy, 136 that need Linux tools,
  130 of tasks not done).
- Ad hoc: beats of 0.3, 0.8 and 30 s with tall sprites stay in the safe rows and draw the same twice, all
  kinds of `test_polish.py`; only run failed, on its puffs.
- 89 stills through `frame_at`, plain and marked, in `out/qa/` (not committed). Dates and numbers are ASS text
  and do not show in them.
