# Handoff: p3e-pause-numbers (Architect, test_author)

## Goal
Lock the owner's P1 pick (pair A) and the gap cap as contracts, re-fit the speech rate and the word and syllable sizes from the audition, and plan the code change. Plan: `.harness/handoffs/p3e-pauses-plan.md`, "Revision 2026-12-07 (P1)".

## Status
done (contracts). The code is task p3e-pause-gap, not started.

## What changed
- `pipeline/constants.py`: `SPEECH_SENTENCE_PAUSE_S` 0.25, `SPEECH_QUESTION_PAUSE_S` 0.45, new `GAP_CAP_S` 1.2, `SPEECH_WPM` 132, `SPEECH_SYLLABLES_PER_MIN` 249.6, `TIKTOK_WORDS` (137, 198), `TARGET_WORDS` 143, `TIKTOK_SYLLABLES` (241, 349), `TARGET_SYLLABLES` 253; `SPEECH_FULL_STOP_PAUSE_S` removed; comments give the derivation. The `NARRATION_MAX_CHARS` comment says 7.5 characters a word (1500 / 198).
- `tests/test_speech_rate.py`: syllable sizes with the pause term over the seven audition texts; pauses below the cap, Kokoro's worst own gap (1.09 s) below the cap, the cap below `MAX_SILENCE_S`.
- `tests/voice/test_kokoro_pauses.py`: the cap rule in the docstring. The fake can give a token Kokoro's own near-silence before or after it, and its quiet sample is now 0.02 (above the floor). New tests: a gap inside a Result (short keeps the full pause, long is cut back to the cap, one over the cap gets no zeros); tail plus head across a Result boundary count as one gap (acceptance); quiet sound above the floor does not count. The heavy test voices the seven audition texts and checks length and longest silence.
- `tests/voice/test_kokoro.py`: the heavy acceptance no longer adds the pauses (the word rate holds them).
- Tasks: `04_pause_numbers.yaml` updated; new `05_pause_gap.yaml` (implementer, `kokoro.py` only; owns `test_kokoro_pauses.py`).
- Docs: PLAN.md section 4, spec.md rows, PRD.md log entry, backlog (loop-line row p4f-loop-line, new batches only; the full-stop row closed), plan revision, and the audition handoff brought to main with status done.

## Decisions made
- First version of this branch (44b30b8) used "insert only what is missing" with no pause term. The owner replaced it the same day with the full pause and a cap; this commit supersedes it. `test_validate_length.py` and `test_batch_hook.py` are back to main's versions: the length formula keeps its pause term, and the 16-name hook fixture predicts 89.3 s, under 90 s, in the window before p3e-pause-gap lands.
- `GAP_CAP_S` 1.2: the largest in-Result gap plus the question pause is 1.15 s, so the cap only touches the 13 Result-boundary cuts (of 135). Details in the plan revision.
- The heavy voice check names the seven audition texts (owner accepted): `queue/approved/` grows each week and CI runs heavy tests on every PR and `scripts/**` push.

## Tried and abandoned
- No pause term with "insert only what is missing" (rate 246.0, worst error 4.2 %): dropped by the owner, it would have erased most of the audible pause.

## Known risks
- The lengths behind the fit are simulated (Kokoro's audio plus the capped pauses), not voiced with the cap. The heavy test is the first real check; a fail on a number alone comes back as CONTRACT_CHANGE.md.
- Worst predicted error is 5.6 % (sample-65s, Kokoro's own pace), inside the 10 % tolerance.
- New scripts from later batches are not voiced by the heavy test; render QA's silence check still catches a long silence at render time.

## Next step
1. Owner: review and merge this branch.
2. Orchestrator: launch p3e-pause-gap; Gate 2; CI must run the heavy tests.
3. Then the go-live render.yml run.

## Docs
- Done here: PLAN.md section 4, spec.md (speech rate, predicted length, 65 s format, voice length check, word target), PRD.md log, `.harness/backlog.md`.
- At close-out: CLAUDE.md Status (P1 decided: pair A with a 1.2 s gap cap; p3e-pause-gap next).

## Evidence
- Without `LOOM_TASK`: `pytest -q`, 2380 passed, 145 skipped (main stays green).
- `LOOM_TASK=p3e-pause-gap` on current code: 3 failures, all capped-gap cases (long gap inside a Result, gap over the cap, tail plus head over the cap).
- With a throwaway implementation (joined audio, both-side quiet run, capped insert), discarded: `LOOM_TASK=p3e-pause-gap pytest -q`, 2396 passed, 129 skipped.
- ruff on the changed files, `mypy --strict pipeline/`, `tests/docs_check.py`, `pytest .harness/tests`: see the commit's run.
- Numbers computed from `out/spike-pauses/results.json` (pair A) with the repo's `syllables()` and `narration_words()`.
