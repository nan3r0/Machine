# p3e-pauses handoff

## Goal

Voice each sentence on its own and put a pause after it (0.6 s after `?` or `!`, 0.35 s otherwise, none after the last), and make the length model count the same pauses. Plan: `.harness/handoffs/p3e-pauses-plan.md`.

## Status

partial: awaiting CI. All non-heavy tests pass locally; the heavy tests (`test_real_voice_pauses_after_a_question`, the Kokoro acceptance, the render length tests) run in CI only.

## What changed (and why)

- `pipeline/script/validate.py`: new `sentence_pauses(text, sentence_s, question_s)`. A regex finds sentence ends (a run of `.!?`, then closing quotes or brackets, then whitespace or the end), so "3.5" never splits. A `(?<![.!?])` lookbehind keeps it linear on a long run of dots (the narration cap is reported, not enforced, before the length is predicted). `predicted_seconds` is now syllables at `SPEECH_SYLLABLES_PER_MIN` plus the sum of those pauses at `SPEECH_SENTENCE_PAUSE_S` and `SPEECH_QUESTION_PAUSE_S`. `full_stops`, `_FULL_STOP` and the `SPEECH_FULL_STOP_PAUSE_S` import are gone (nothing used them).
- `pipeline/voice/kokoro.py`: `synthesize()` takes keyword arguments `sentence_pause_s` and `question_pause_s` (defaults are the two constants). It builds KModel and KPipeline once, calls the pipeline once per sentence and appends `round(pause * VOICE_SAMPLE_RATE)` zero samples after each sentence but the last. A sentence's chunks stay back to back. Docstring updated.

## Decisions made

- "Kokoro produced no audio" is still raised only when the whole narration yields no speech (checked as no non-zero chunk, so pause silence alone does not count), not per sentence. A punctuation-only sentence such as "..." that Kokoro voices as nothing does not stop the run.
- No silence chunk is appended when the pause is 0, so a single sentence writes exactly Kokoro's audio.

## Tried and abandoned

- Raising VoiceError per sentence when one sentence gave no audio: dropped for the reason above (a stray "..." would have killed a whole render).

## Known risks

- The heavy render tests (`tests/test_render_one.py`, `tests/test_render_one_visuals.py`) assert sample-65s is at most `TIKTOK_SECONDS[1]`. It spoke in 71.22 s and its 30 pauses add 10.5 s, so Kokoro's own edge silence per sentence has about 0.28 s of room. If CI fails there on length alone, it is a contract value: write CONTRACT_CHANGE.md with the measured voice.wav seconds.
- Per-sentence Kokoro calls lose any cross-sentence prosody Kokoro had; the owner's listening run (p3e-pause-audition) judges that.
- `SPEECH_FULL_STOP_PAUSE_S` in `pipeline/constants.py` is now unused (constants.py is a contract, outside this task's paths).

## Next step

Owner pushes `task/p3e-pauses` and opens a PR so CI runs the heavy tests. Then Gate 2 review (validate.py is a security-review path).

## Docs

- architecture.md section 2: name the new adapter-to-domain edge, `pipeline/voice/kokoro.py` imports `pipeline/script/validate.py` (`sentence_pauses`) so the voice and the length model share one sentence rule.
- architecture.md line 175 (Phase 3c length check): say the prediction now adds the inserted sentence pauses (`SPEECH_SENTENCE_PAUSE_S`, `SPEECH_QUESTION_PAUSE_S`) instead of `SPEECH_FULL_STOP_PAUSE_S`.
- PLAN.md line 183 ("Pauses come from full stops and commas, not ellipses or dashes"): now false. Any sentence end gets a pause, including "Wait..." before a space (0.35 s), `?` and `!` get the longer 0.6 s, and commas get no inserted pause. Reword at close-out. The writer prompt has no ellipsis rule (grep of `pipeline/` found none). PRD.md line 294 is a dated decision and stays.
- `pipeline/constants.py`: drop the unused `SPEECH_FULL_STOP_PAUSE_S` at close-out (contract owner), unless kept on purpose.
- None of these are inside paths_allowed; all apply at close-out.

## Evidence

- `pytest -q` (full suite, LOOM_TASK=p3e-pauses): 2386 passed, 122 skipped (heavy).
- Task and regression set (`tests/script tests/voice tests/test_queue_scripts.py`): 1197 passed, 7 skipped.
- `ruff check pipeline/script/validate.py pipeline/voice/kokoro.py`: clean.
- `mypy --strict pipeline/`: no issues in 35 files.
- `python tests/docs_check.py`: passed.
