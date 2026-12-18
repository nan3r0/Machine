# Handoff: p3h-spike-act (implementer)

## Goal
Shot 11 (`act`) spike: a code-drawn stickman on a flat stage, driven by a cue list, numpy only, in the
look the owner decided on 2026-12-18 (cartoon base with cinematic dust and glow, style 4a). This
overrides the task note that said the look was open.

## Status
Done. Smoke test 8 of 8 green, ruff and `mypy --strict pipeline/` clean. Not pushed.

## What changed (and why)
- `spike/act/raster.py`: numpy rasterizer. Capsules and discs use signed distance (exact edge
  coverage); polygons fill on a 2x grid and average down, bounding box only. Box blur by cumsum.
- `spike/act/motion.py`: `kf` (linear, out, back, elastic), `ik` (two-bone, optional `bend`), six poses
  as vectors, the cue schedule (an action starts at its word's onset, eased in over 0.25 s) and the
  stage scroll integral. Walk phase comes from the scroll, so feet follow the ground.
- `spike/act/figure.py`: outfits as data (palette names, hem, flare, torso paint clipped to the mask,
  trim, hat, held prop), face option set (eyes, brow, look, smile) and the speaking mouth.
- `spike/act/stages.py`: `street` and `lab`, flat fills with outlines, parallax layers.
- `spike/act/act.py`: `frame` and the look pass (hard shadow, soft glow, seeded dust, seeded grain,
  vignette). `spike/act/look.py`: `PALETTE` (colours only) and `LOOK` (grain, glow, shadow, dust).
- `spike/act/__main__.py` + `worker.py`: `python -m spike.act <out dir>` writes a 10 s mp4 per outfit
  and the three director stills. `spike/act/frames/`: 3 JPEGs (540 px wide, 53 to 58 KB) and
  `frames.json` (sentence each frame acts out).

## Decisions made
- PALETTE holds only colours (the test sets every entry to grey), so grain, glow and shadow live in
  `LOOK`. Palette starts at the owner's values; I added `cloth` (40,128,176) for outfit and stage blue.
- The stickman's skin and coat white come from the palette `text` colour.
- Pose changes in scroll speed are eased in, but the figure stays centred and the world scrolls.
- A cue whose word index is outside the timings raises ValueError, like an unknown action.
- Preview used dry timings only; I did not use the real voice from the local render (optional).

## Tried and abandoned
- Pool of 16 workers (about 400 MB each, hung); now 6. Pool functions in `__main__.py` could not be
  unpickled under `-m`, so they moved to `worker.py`.

## Known risks
- The figure is small (about 570 px of 1920 high); lots of empty road below. The director spike may
  want a closer framing.
- Walk legs look stiff; run and react read well. Scroll speed changes at a cut look abrupt on `walk` to `sit`.
- Not seen: the mp4s played back (only the three stills and six dev frames), the mouth motion across a
  word, blink timing, the lab stage with run or carry, any pose blend mid-transition, real-voice sync.
- Visual QA is by hand (spike/** is outside the visual_qa globs).

## Next step
Orchestrator: visual QA on `spike/act/frames/` and the mp4s in `out/act-preview/` (gitignored),
then launch the director spike.

## Docs
- CLAUDE.md Commands: the local FFmpeg exception should name `spike/act/` (already flagged in the
  wave 1 plan handoff).
- p3h-contracts: move `PALETTE` and `LOOK` into `pipeline/constants.py` as one `LOOK_*` block.
- Nothing else.

## Evidence
- `pytest tests/spike/test_spike_act.py -q`: 8 passed (about 15 s).
- `ruff check .`, `ruff format --check spike`, `mypy --strict pipeline/`: clean.
- Speed: about 0.5 s per frame on one core (1080x1920, 6 measured frames 0.47 to 0.57 s). 900 frames
  (3 clips) took 2 min 40 s on 6 workers, about 0.18 s per frame effective. A 65 s render (1950
  frames) is about 16 min on one core, about 6 min on 6 workers.
- Preview mp4s are about 52 MB each at crf 23; the grain costs bitrate.
