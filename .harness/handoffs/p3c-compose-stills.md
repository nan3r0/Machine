# Handoff: p3c-compose-stills (implementer)

## Goal
compose renders painted shots (F1 crop, K1 4x zoompan, C1 chained zoom, T1 xfade zoomin) under scenes.ass and captions.

## Status
partial, awaiting CI. The heavy `test_acceptance` skips locally (no FFmpeg by rule); every other test passes.

## What changed
- `pipeline/render/compose.py` only. `compose(..., shots=())` and `build_ffmpeg_args(..., shots=(), voice_s=None)`, both keyword-only. Without shots the arguments are unchanged.
- With shots: each image is its own `-i` input (never in the graph text), one `-filter_complex` builds the clips and the xfade chain into `[painted]`, the subtitles layers follow, `-map [v] -map <n>:a`.
- Frame arithmetic in whole frames: clip i runs from `cut_i - overlap//2` to `cut_(i+1) + (overlap - overlap//2)` (first starts at 0, last ends at the voice's frame count), xfade offset is the clip's begin frame, so the video has exactly `round(voice_s * FPS)` frames.
- zoompan: C1 surge easing from `shot.zoom`, centred; pan_left and pan_right drift `x` across the margin the zoom leaves, others sit at 0.5.
- `_check_shots` (first at 0, increasing, each shot at least SHOT_MIN_S, last up to the voice's end) and the missing-image check run in `compose` before any FFmpeg call. The voice length comes from the wav via `wave`.

## Decisions made
- The zoom progress is `on / clip_frames` (the last frame stops one frame short of the end value); well inside the test's 4% tolerance.
- `-shortest` kept, so the audio still ends the video.
- compose imports `Shot` from `pipeline.visuals.router` (no import cycle: router does not import compose).

## Tried and abandoned
none

## Known risks
- The graph has never run in FFmpeg. The zoompan expressions (commas inside single-quoted values, `on`, `zoom` in x), xfade offsets and the pan sign are checked by reading and by a printed example (2 shots, 5 s: clips of 83 and 82 frames, 83 + 82 - 15 = 150). If CI shows a pixel mismatch, send the numbers.
- zoompan at 4320x7680 per frame is heavy; the spike measured it inside budget.

## Next step
Push and run CI for the heavy `test_acceptance`. Then p3c-compose-motion builds on this graph (`[painted]` is the hook).

## Docs
none (compose.py docstrings updated in the code).

## Evidence
- `pytest tests/render` (repo tests preloaded, LOOM_TASK set): 146 passed, 12 skipped (heavy).
- `ruff check .` clean; `mypy --strict pipeline/` no issues.

## CI follow-up (run 46776732476)
test_acceptance failed in the locked probe `stills_kit.row`: `crop=1080:1:0:300` on the decoded yuv420p frame rounds the height to 0 (chroma step 2), so ffmpeg exits 234 on the first pixel read. The frame count and duration asserts before it passed, so compose's output is fine. Output must stay yuv420p, so compose.py is unchanged. Wrote CONTRACT_CHANGE.md: use `format=rgb24,crop=...` in the kit. Status stays partial until the kit is fixed and the heavy test passes. The pixel, zoom and pan checks are still unverified.
