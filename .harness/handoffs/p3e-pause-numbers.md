# Handoff: p3e-pause-numbers (Architect, test_author)

## Goal
Lock the owner's P1 pick (pair A) and the "insert only what is missing" rule as contracts, re-fit the speech rate and the word and syllable sizes from the audition, and plan the code change. Plan: `.harness/handoffs/p3e-pauses-plan.md`, "Revision 2026-12-07 (P1)".

## Status
done (contracts). The code is task p3e-pause-gap, not started.

## What changed
- `pipeline/constants.py`: `SPEECH_SENTENCE_PAUSE_S` 0.25, `SPEECH_QUESTION_PAUSE_S` 0.45, `SPEECH_WPM` 140, `SPEECH_SYLLABLES_PER_MIN` 246.0, `TIKTOK_WORDS` (145, 210), `TARGET_WORDS` 152, `TIKTOK_SYLLABLES` (255, 369), `TARGET_SYLLABLES` 266; `SPEECH_FULL_STOP_PAUSE_S` removed; comments give the derivation. The `NARRATION_MAX_CHARS` comment now says 7.1 characters a word (1500 / 210).
- `tests/test_speech_rate.py`: syllable sizes from the rate alone; `KOKORO_EDGE_S` is the measured worst gap (1.09 s) and the silence test is `max(question pause, edge) < MAX_SILENCE_S`.
- `tests/script/test_validate_length.py`: `predicted_seconds` is syllables at the rate with no pause term.
- `tests/voice/test_kokoro_pauses.py`: the gap rule in the docstring; the fake can give a token Kokoro's own near-silence before or after it, and its quiet sample is now 0.02 (above the floor, so it never counts as silence). New tests: a gap inside a Result, longer or shorter than the pause; a gap across a Result boundary (tail plus head), the acceptance test; quiet sound above the floor does not count. The heavy length test now runs on the seven measured texts (the six approved scripts by name, plus demo-data) and also asserts the longest silence is under `MAX_SILENCE_S`.
- `tests/voice/test_kokoro.py`: the heavy acceptance no longer adds the pauses (the word rate holds them).
- `tests/script/test_batch_hook.py`: the clipped-flag hook has 12 names instead of 16. With the new rate and the old pause term (main before p3e-pause-gap lands) that script predicted 90.6 s; now 88.6 s, and its reason is still about 146 characters, over `REASON_MAX_CHARS`.
- Tasks: `04_pause_numbers.yaml` updated; new `05_pause_gap.yaml` (implementer: `kokoro.py`, `validate.py`; owns the two changed test files).
- Docs: PLAN.md section 4, spec.md rows, PRD.md R12.1 and a log entry, backlog (loop-line row, the full-stop row closed), plan revision, and the audition handoff brought to main with status done.

## Decisions made
- No pause term in the length model. The fit with every pause counted gives a 6.8 % error on sample-65s (30 pauses) because Kokoro's gap swallows most of a 0.25 s pause; the syllables-only fit's largest error is 3.2 s (4.2 %). Table in the plan revision.
- No new constant: the gap is measured at the `SILENCE_NOISE_DB` floor, as the owner asked.
- The heavy voice check names the seven measured texts instead of globbing `queue/approved/`: the queue grows about 8 scripts a week and CI's check job (45 min timeout) runs heavy tests on every PR and every `scripts/**` push, so a glob would slow every run and could turn a weekly batch PR red. One synthesis per text serves both the length and the silence assertions.

## Tried and abandoned
none.

## Known risks
- The fitted lengths are simulated (Kokoro's audio plus `max(0, pause - edge_s)`), not voiced with the fix. The heavy test is the first real check; a fail on a number alone comes back as CONTRACT_CHANGE.md.
- The owner heard A with the pause added on top of Kokoro's gap. With the fix the voice will sound tighter (plan revision, "Risk for the owner").
- New scripts from later batches are not voiced by the heavy test; render QA's silence check still catches a long silence at render time.

## Next step
1. Owner: review and merge this branch.
2. Orchestrator: launch p3e-pause-gap; Gate 2 plus security review (validate.py); CI must run the heavy tests.
3. After that, the go-live render.yml run.

## Docs
- Done here: PLAN.md section 4, spec.md (speech rate, predicted length, 65 s format, voice length check, word target), PRD.md (R12.1, log), `.harness/backlog.md`.
- At close-out: CLAUDE.md Status (P1 decided: pair A, gap fix; p3e-pause-gap next). architecture.md section 7 if it names the pause numbers (not checked here, outside paths_allowed).

## Evidence
- Without `LOOM_TASK`: `pytest -q`, 2334 passed, 189 skipped (main stays green).
- `LOOM_TASK=p3e-pause-gap` on current code: 7 failures, all new-model cases (4 gap tests, 3 no-pause formula tests).
- With a throwaway implementation (joined audio, both-side quiet run, top-up; syllables-only predicted_seconds), discarded: `LOOM_TASK=p3e-pause-gap pytest -q`, 2395 passed, 128 skipped.
- Numbers computed from `out/spike-pauses/results.json` (pair A) with the repo's `syllables()` and `narration_words()`.
