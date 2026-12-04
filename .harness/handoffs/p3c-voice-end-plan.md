# p3c-voice-end-plan (Architect ruling)

## Goal
Rule on the p3c-qa-lead rank 1 risk: a picture change that passes `router.plan_shots` (which measures the last shot against `timings[-1].end`) could fail `compose._check_shots` (which measures it against the wav length), because qa.py tolerates timings up to ALIGNMENT_SLACK_S past the voice.

## Status
done. Refuted. No task 25_voice_end, no new tests, no code change.

## What changed
Only this handoff.

## Decisions made
Refuted, because on the only production path timings can never end after the voice:
- `render_one.render` (pipeline/render_one.py:50-55) is the only caller of `plan_shots` and of `compose.compose`. It aligns and composes the same `voice.wav`.
- `align.align_words` (pipeline/voice/align.py:31) reads the duration as `getnframes() / getframerate()`, the same formula `compose._wav_seconds` (compose.py:283-288) uses on the same file, so both see the same float.
- `align.to_word_timings` (align.py:73-74, 87) clamps every piece to that duration and keeps ends at or below it. Its contract (docstring, PRD R3.2 "timings lie inside the audio duration") is pinned by the locked property test `tests/voice/test_align.py::test_any_split_and_any_times_give_valid_timings`, which asserts `0 <= start <= end <= duration` for any aligner output, including times past the audio.
- So `timings[-1].end <= voice_s` always holds. The router's guard `end - start >= SHOT_MIN_S` then implies `voice_s - start >= SHOT_MIN_S`, and `_check_shots` cannot raise on the last shot. The router check is the stricter one, never the looser.
- `scene_spans`, the percent Reveal end and the `+ SCENE_TAIL_S` overlay ends: they end at or past the voice on purpose and `-shortest` cuts them (Shot docstring, build_scenes_ass docstring). Since timings never pass the voice, nothing there can end the video early or late either.
- qa.py's ALIGNMENT_SLACK_S (qa.py:55) is a tolerance in an independent check, not a promise that timings may exceed the voice. Widening compose to match it, or passing voice_s into plan_shots, would add code for a state R3.2 already rules out (YAGNI).

## Tried and abandoned
none

## Known risks
- The ruling rests on R3.2. If timings ever come from anywhere but `align.to_word_timings` on the same wav (a timing cache, a resampled voice, a second voice file), the gap opens. The locked align property test fails first if `to_word_timings` stops clamping; a new timing source would need the same clamp.
- The QA lead's proposed property test, with voice_s drawn below timings end, tests an input R3.2 forbids; it would fail today but describes no reachable bug, so it is not added.

## Next step
Orchestrator: drop the rank 1 item from the p3c-qa-lead follow-ups (or record it as refuted in `.harness/backlog.md` with a link here) and continue with p3c-phase-review.

## Docs
none

## Evidence
- Read: pipeline/visuals/router.py:61-119, pipeline/render/compose.py:70-77, 199-205, 283-289, pipeline/render_one.py:50-64, pipeline/voice/align.py:18-90, pipeline/render/qa.py:47-57, PRD.md R3.2.
- `grep -rln "plan_shots|compose.compose"` outside tests: only pipeline/render_one.py calls them.
- `python -m pytest -q --tb=short tests/voice/test_align.py -m "not heavy"`: 8 passed, 3 deselected (heavy).
- The p3c-qa-lead handoff branch `origin/docs/p3c-qa-lead` was not on the remote after `git fetch origin`; the ruling uses the risk as stated in the brief.
