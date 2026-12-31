# Video brief: Face on Mars, old and new side by side

The owner asked (2026-12-31) for one video remade with two proposed rules, stitched beside the old one, to compare.
This is a hand-made trial in `.claude/worktrees/p3h-b9`. Do not upload anything. `docs/DESIGN.md` and the checks
stay unchanged: the two rules are not approved yet.

## The two rules on trial
1. Shot variety: no more than two beats in a row at the same size and layout, at least three true close-ups, and
   the reveal is the largest drawing.
2. Real evidence: the real 1976 Viking photo on the drawn easel, filled tile by tile where the pixel drawing is
   now, so nothing pops in. A real 2001 or 2007 image may go at the reveal, never earlier (no spoiler).
Still no grain, drop shadows, gradients or decorative frames. Keep one take, eased camera, clear captions and a
seamless loop.

## How
- Old side: `out/face-on-mars-post/mars-loop-v2-upload.mp4`. Check its length matches `voice.wav` there.
- Reuse the same `voice.wav`, `words.json` and `music.wav` (no voice quota, both sides stay in sync).
- Copy `mars.py` to a new name in the same folder (it finds assets relative to itself); change the output name and
  stills folder. Never overwrite an existing file: run FFmpeg with `-n` and new names, never `-y`.
- Photos: from NASA or JPL pages only, into a new empty folder; record each file's URL, credit and usage terms.
- Write the shot list first (size and layout per beat), then check one still per beat on a contact sheet against it
  and `docs/DESIGN.md` before the full render.
- Render time is in `render.log`; use fewer workers, run nothing else heavy (low memory on this PC).
- Stitch: old left, new right, labelled, one audio track, new filename.

## Deliver
The side-by-side file and the new video, with both paths, which old cut was used, the photo sources, then ask the
owner whether to add the two rules to `docs/DESIGN.md`.
