# p3e-pauses handoff

## Goal

Put a pause after each sentence of the narration (0.6 s after `?` or `!`, 0.35 s otherwise, none after the last), and make the length model count the same pauses. Plan: `.harness/handoffs/p3e-pauses-plan.md`, including its "Revision 2026-12-07" section (p3e-pauses-fix).

## Status

partial: awaiting CI (round 2). All non-heavy tests pass locally. The heavy tests run in CI only: `test_real_voice_pauses_after_a_question`, the new `test_real_voice_length_matches_the_length_model`, the Kokoro acceptance and the render length tests.

## What changed (and why)

- `pipeline/script/validate.py` (round 1, unchanged in round 2): new `sentence_pauses(text, sentence_s, question_s)`. A regex finds sentence ends (a run of `.!?`, then closing quotes or brackets, then whitespace or the end), so "3.5" never splits. A `(?<![.!?])` lookbehind keeps it linear on a long run of dots (the narration cap is reported, not enforced, before the length is predicted). `predicted_seconds` is now syllables at `SPEECH_SYLLABLES_PER_MIN` plus the sum of those pauses at `SPEECH_SENTENCE_PAUSE_S` and `SPEECH_QUESTION_PAUSE_S`. `full_stops`, `_FULL_STOP` and the `SPEECH_FULL_STOP_PAUSE_S` import are gone (nothing used them).
- `pipeline/voice/kokoro.py`: `synthesize()` takes keyword arguments `sentence_pause_s` and `question_pause_s` (defaults are the two constants).
  - Round 2: KPipeline is called once with the whole narration, as before this task, so the speech keeps the pacing the syllable rate was fitted on. The pauses are spliced into that audio. `_pause_cuts` finds each Result token in the narration with `str.find` walking forward (tokens it cannot find are skipped). Each pause goes after the last found token ending at or before its sentence end. `_cut_at` puts the pause after the Result when that token ends it. Otherwise it uses the token's `end_ts`, or the nearest earlier timed token's, or the Result's start, snapped to the quietest sample within `VOICE_CUT_SNAP_S`. `_splice` inserts the zero samples without dropping or repeating audio. Tokens are read only when some pause is non-zero, so one-sentence text needs none. The snap carries a `ponytail:` comment (no crossfade).

## Decisions made

- "Kokoro produced no audio" is raised only when the call yields no Result with audio, as before this task.
- A sentence end that no found token reaches gets its pause at the start of the first Result (per the plan), which never fails the voice step.

## Tried and abandoned

- Round 1: one KPipeline call per sentence with zero samples between calls. CI (PR #311, run 47913100048) showed every video about 1.6x long (sample-65s 122 s), because Kokoro picks the style row by phoneme count (`pack[len(ps)-1]`) and short calls get slow rows. Replaced by one call plus splicing (Architect's fix, PR #312).
- Raising VoiceError per sentence when one sentence gave no audio (round 1): dropped, since a stray "..." would have killed a whole render.

## Known risks

- The heavy render tests (`tests/test_render_one.py`, `tests/test_render_one_visuals.py`) assert sample-65s is at most `TIKTOK_SECONDS[1]`. With one call it should be about 81.7 s (71.22 s plus 10.5 s of pauses). If CI fails there on length alone, it is a contract value: write CONTRACT_CHANGE.md with the measured voice.wav seconds.
- Cut quality: misaki timestamps run about 75 ms early, and the snap only looks 50 ms around them. A cut that lands mid-word would be audible; the owner's audition (p3e-pause-audition) judges that.
- `SPEECH_FULL_STOP_PAUSE_S` in `pipeline/constants.py` is now unused (constants.py is a contract, outside this task's paths).

## Next step

Owner pushes `task/p3e-pauses` so CI reruns on PR #311. Then Gate 2 review (validate.py is a security-review path).

## Docs

- architecture.md section 2: name the new adapter-to-domain edge, `pipeline/voice/kokoro.py` imports `pipeline/script/validate.py` (`sentence_pauses`) so the voice and the length model share one sentence rule.
- architecture.md line 175 (Phase 3c length check): say the prediction now adds the inserted sentence pauses (`SPEECH_SENTENCE_PAUSE_S`, `SPEECH_QUESTION_PAUSE_S`) instead of `SPEECH_FULL_STOP_PAUSE_S`, and that the voice splices them into one Kokoro call by token timestamps.
- PLAN.md line 183 ("Pauses come from full stops and commas, not ellipses or dashes"): now false. Any sentence end gets a pause, including "Wait..." before a space (0.35 s), `?` and `!` get the longer 0.6 s, and commas get no inserted pause. Reword at close-out. The writer prompt has no ellipsis rule (grep of `pipeline/` found none). PRD.md line 294 is a dated decision and stays.
- lessons.md: per-call Kokoro style rows depend on phoneme count, so splitting a narration into calls changes its pace (probably already captured by the Architect's fix handoff; add it if not).
- `pipeline/constants.py`: drop the unused `SPEECH_FULL_STOP_PAUSE_S` at close-out (contract owner), unless kept on purpose.
- None of these are inside paths_allowed; all apply at close-out.

## Evidence

- `pytest -q` (full suite, LOOM_TASK=p3e-pauses, after merging origin/main): 2390 passed, 123 skipped (heavy).
- `tests/voice`: 52 passed, 8 skipped. `tests/voice tests/script tests/test_queue_scripts.py`: 1201 passed, 8 skipped.
- `ruff check pipeline/voice/kokoro.py`: clean.
- `mypy --strict pipeline/`: no issues in 35 files.
- `python tests/docs_check.py`: passed.
