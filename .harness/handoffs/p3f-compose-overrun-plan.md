# Handoff: p3f-compose-overrun-plan (Architect)

## Goal
Plan the fix for the backlog item "Solid-background compose path (diagram scripts) can overrun the voice": toon spike T1d ran 0.21 s past voice_s (run 47478593988), over DURATION_MATCH_TOLERANCE_S (0.2 s).

## Status
done (plan and contracts). Branch `plan/p3f-compose-overrun` from origin/main. One implementer task: `.harness/tasks/phase3f/01_compose_overrun.yaml`. Its test file is listed under `tests`, so `tests/conftest.py` skips it until the task is done and main stays green if this branch merges first.

## Root cause
`compose.build_ffmpeg_args` without shots uses `-f lavfi -i color=...` with no duration, so the video stream is endless and only `-shortest` ends it. `-shortest` stops at the muxer, which buffers, so the video can run past the audio by a fraction of a second. `compose()` reads the wav length only when there are shots (compose.py:289), so the solid path never knows the voice length. The painted path is not affected: its graph trims to `round(voice_s * FPS)` frames.

Callers: `compose.compose` is the only caller of `build_ffmpeg_args`; `pipeline/render_one.py:55` is the only caller of `compose`, and goes through the fix.

## What changed (and why)
- `tests/render/test_compose_overrun.py` (new): `build_ffmpeg_args` with `voice_s` and no shots caps the video with one `-frames:v round(voice_s * FPS)` output option, after the last input and before the output; acceptance: `compose()` with no shots and a real 2.51 s wav sends that cap in the render call; an unreadable wav raises ComposeError ("voice length") before FFmpeg runs, with the log already created.
- `tests/render/test_compose_exact.py`, `test_compose_layers.py`, `test_render_constants.py`: the compose fixtures wrote `b"RIFF"` as the voice. Once compose reads the wav on every render they would fail on the read, so they now write a real 1 s wav (`tests.wavs.write_wav`). `test_compose_exact.py::test_acceptance` now expects the render call built with `voice_s`. All three still pass on current main.
- `.harness/tasks/phase3f/01_compose_overrun.yaml`: paths `pipeline/render/compose.py` only.
- `.harness/locks.yaml` unchanged: `tests/**` already locks every test file.

## Decisions made
- `-frames:v` as an output option, not a `d=` or `trim` on the lavfi source: one argument, exact frame count, and it leaves the `-vf` subtitles chain alone. The test pins the option name because the existing exact-args tests already pin the argument list.
- `build_ffmpeg_args` without `voice_s` keeps today's arguments, so the locked exact-args tests (test_compose_exact, test_compose_layers, test_compose_stills) stay as they are. `compose` is the only caller and always passes it.
- The wav is read after the log is created, so the heavy corrupt-voice test (it asserts the log exists) keeps passing; the new light test pins that order so the implementer sees it without CI.
- `-shortest` stays: the audio is the voice, so the shorter stream is still the right cut.

## Tried and abandoned
A trial fix (cap plus an unconditional wav read) was applied locally to find the locked tests it breaks: 10 failures, all from the `b"RIFF"` fixtures and the exact expected call. After the fixture edits, the trial fix with the read moved after the log passed the whole light suite (2386 passed). The trial code was reverted; compose.py is unchanged on this branch.

## Known risks
- No heavy end-to-end test reproduces the overrun: the existing heavy `test_compose.py::test_acceptance` (align_sample.wav) passed before the fix, so the overrun depends on length and muxer timing. The frame cap removes the cause; the existing heavy duration checks and qa.py's DURATION_MATCH_TOLERANCE_S check stay the backstop.
- With `-frames:v` the video can be up to half a frame (17 ms) shorter than the voice; `-shortest` then trims the audio tail by the same amount. Well inside tolerance.
- Local pytest needs the repo `tests` dir preloaded as `sys.modules['tests']` (lessons.md 2026-11-15). CI is unaffected.

## Next step
Orchestrator: launch p3f-compose-overrun (Sonnet, security and visual QA alongside Gate 2) on a branch from `plan/p3f-compose-overrun`; merge this branch right before or with it.

## Docs
At close-out: backlog.md line 90 marked done with the task id; CLAUDE.md Status names p3f-compose-overrun; workflow.md status row. The compose.py docstrings are in the task. PRD.md, spec.md and architecture.md need no change (no requirement or number moves).

## Evidence
- On current main, `pytest tests/render/test_compose_overrun.py`: 6 failed (5 on "the video needs exactly one frame cap", 1 on "Regex pattern did not match" because FFmpeg ran on an unreadable wav).
- With the trial fix: full light suite 2386 passed, 114 skipped, 31 deselected.
- Edited fixtures on current main: test_compose_exact, test_compose_layers, test_render_constants 38 passed.
