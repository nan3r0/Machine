# p3e-pauses-fix (Architect escalation)

## Goal
Find out why PR #311 (p3e-pauses) voiced every script about 1.6 times too long, and re-plan the voice change so the length model and the voice stay in step.

## Status
done (contracts and plan). The implementer's rework on `task/p3e-pauses` is next.

## What changed (and why)
- Cause, read from the pinned kokoro 0.9.4 wheel: `pipeline.py:232` `model(ps, pack[len(ps)-1], speed, ...)` selects the style row by the call's phoneme count. `model.py` `forward_with_tokens` feeds `ref_s[:, 128:]` into the duration predictor (`model.py:108`). `en_tokenize` (`pipeline.py:195-222`) chunks a whole-narration call at 510 phonemes, so the measured baseline used rows near 510. Per-sentence calls use rows of 30 to 100, which run slower for am_liam.
- `.harness/handoffs/p3e-pauses-plan.md`: new section "Revision 2026-12-07". One KPipeline call with the whole narration, with pauses spliced in at sentence-end token timestamps (snap to the quietest sample within VOICE_CUT_SNAP_S).
- `pipeline/constants.py`: `VOICE_CUT_SNAP_S = 0.05` and `SPEECH_LENGTH_TOLERANCE = 0.1`.
- `tests/voice/test_kokoro_pauses.py`: rewritten fake (Results with tokens and `end_ts`, a quiet sample in each sentence-end token, one Result per line). New tests cover one call, the snap, a pause after a Result, the "3.5" case and a skipped unknown token. The new heavy test `test_real_voice_length_matches_the_length_model` ties sample-65s to `predicted_seconds`.
- `tests/voice/test_kokoro.py::test_acceptance`: the expected seconds add align_sample's question and sentence pauses.
- `.harness/tasks/phase3e/02_pauses.yaml`: the kokoro.py notes are revised; validate.py is unchanged.
- `lessons.md`: a new entry.

## Decisions made
- One call plus splicing, rather than a fixed style vector per sentence. The speech is the audio the rate constants were fitted on, so no re-measure is needed and Gate P2 does not change.
- Sentence-to-token mapping uses `str.find`, walking forward, and skips a token it cannot find. A misaki text change never fails the voice step.
- No CI diagnostic first: the fix reuses the measured synthesis.

## Tried and abandoned
- A fixed style vector per sentence call. Its rate is unmeasured, the per-call edges stay, and it breaks the voice-path assertion.

## Known risks
- `end_ts` comes from kokoro's `join_timestamps`, which carries a "-3 frames" TODO. The 0.05 s snap window covers the 75 ms offset only partly; the P1 audition judges the cut placement by ear.
- A token merged across a sentence end (for example "U.S." handled as one token) puts the pause after that token, the same place the length model counts it.
- The test_kokoro acceptance baseline for align_sample in a single call is unmeasured. Expected is 7.44 s with a 40% tolerance, so anything from 4.5 to 10.4 s passes.

## Next step
The implementer, on `task/p3e-pauses` after merging or rebasing on `plan/p3e-pauses-fix`, changes only `pipeline/voice/kokoro.py`: `_write_speech` makes one call and splices the pauses, following the docstring of `tests/voice/test_kokoro_pauses.py`. validate.py stays as it is at ec6a924. Then a CI run on PR #311: every heavy test should pass, with sample-65s at about 82 s.

## Docs
- architecture.md section 2: kokoro.py imports validate.py (adapter to domain), as already noted for p3e-pauses.
- spec.md: no change (no new dependency).
- CLAUDE.md Status: note p3e-pauses-fix at close-out.

## Evidence
- A throwaway correct implementation, since discarded: `LOOM_TASK=p3e-pauses` full suite gave 2390 passed, 123 skipped (after the end_ts rule was added).
- The ec6a924 per-sentence implementation fails 6 of the new tests. A no-snap variant fails 5.
- Main code without LOOM_TASK: 2319 passed, 194 skipped.
- `ruff check`, `mypy --strict pipeline/constants.py`, `python tests/docs_check.py` and `pytest .harness/tests` (90 passed) all pass.
- Local runs needed a temporary `tests/__init__.py`, not committed, because a `tests` package in the user site-packages shadows the repo's.
