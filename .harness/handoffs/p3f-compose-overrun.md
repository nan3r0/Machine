# Handoff: p3f-compose-overrun

## Goal
Stop the solid-background render (diagram scripts, no shots) from running past the voice: cap the video at round(voice_s * FPS) frames instead of relying on `-shortest` alone.

## Status
partial, awaiting CI. Light suite green; the heavy compose tests (including test_compose.py::test_corrupt_voice_raises_with_ffmpeg_output) run in CI only.

## What changed (and why)
- `pipeline/render/compose.py`, `build_ffmpeg_args`: with no shots and `voice_s` given, the output option `-frames:v round(voice_s * FPS)` follows `-vf` (after every input, before the output path). With `voice_s` None the argument list is unchanged, so the locked exact-args tests still hold. The painted path already trims to the same frame count and is untouched.
- `compose`: reads `voice_s` with `_wav_seconds` for every render, after the log file is created (so an unreadable wav raises ComposeError with the log present), then runs the shot checks, then FFmpeg. `compose` is the only caller of `build_ffmpeg_args`; `render_one.py` is the only caller of `compose` and needs no change.
- Docstrings of both functions updated (frame cap; voice length read for every render; unreadable wav listed as a ComposeError cause).

## Decisions made
- Shot checks moved after the log creation, alongside the wav read. They still run before FFmpeg; the only difference is that a bad shot list now leaves an empty log behind. No test asserts the log is absent.

## Tried and abandoned
none

## Known risks
- No heavy test reproduces the 0.21 s overrun itself (it depends on length and muxer timing). The cap removes the cause; qa.py's DURATION_MATCH_TOLERANCE_S check stays the backstop.
- The video can be up to half a frame shorter than the voice; `-shortest` then trims the audio by that much. Inside tolerance.
- Security and visual QA reviews apply (compose.py is a trigger).

## Next step
Owner pushes the branch and opens a PR so CI runs the heavy compose tests; then Gate 2 with security and visual QA reviews.

## Docs
- compose.py docstrings: done in this task.
- At close-out (outside paths_allowed): `.harness/backlog.md` mark the solid-background overrun item done with p3f-compose-overrun; CLAUDE.md Status names p3f-compose-overrun; workflow.md status row. PRD.md, spec.md and architecture.md need no change.

## Evidence
- `pytest -q tests/render/test_compose_overrun.py`: 6 passed.
- `pytest -q tests/render`: 152 passed, 14 skipped.
- Full light suite (LOOM_TASK=p3f-compose-overrun): 2402 passed, 155 skipped.
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 35 files. `python tests/docs_check.py`: passed.
- Local pytest ran through a gitignored shim in `out/` that preloads the repo `tests` dir as `sys.modules['tests']` (lessons.md). The worktree venv install was refused by the permission classifier, so the system Python (which already has the pinned light deps) was used.
