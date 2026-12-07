# p3e-pauses plan: silence between sentences

Architect, 2026-12-07. Owner-approved change.

## Problem

The narration runs sentences together: a question ("...what?") is followed at once by the next sentence. `kokoro._write_speech` passes the whole narration to one KPipeline call and joins the chunks with no gap, and Kokoro barely pauses at a sentence end on its own (the p3c-voice-liam fit gave -0.149 s, so `SPEECH_FULL_STOP_PAUSE_S` is 0.0).

## Fix

1. **One sentence rule, shared.** `validate.sentence_pauses(text, sentence_s, question_s)` splits the narration into sentences and gives the silence after each: `question_s` after a `?` or `!`, `sentence_s` after anything else, 0 after the last. A sentence ends at a run of `.!?` (plus closing quotes) followed by whitespace or the end, so "3.5" never splits. It lives in `validate.py` (domain, standard library) because the length model needs it; `kokoro.py` imports it, a new adapter-to-domain edge for architecture.md section 2.
2. **Voice.** `synthesize()` builds KModel and KPipeline once, calls the pipeline per sentence, and appends `round(pause * VOICE_SAMPLE_RATE)` zero samples after each sentence but the last. New keyword arguments `sentence_pause_s` and `question_pause_s` default to the constants (as `speed` does), so the listening run can try other values without touching constants.
3. **Length model.** `predicted_seconds = syllables / SPEECH_SYLLABLES_PER_MIN * 60 + sum(pauses)`, the same pauses the voice inserts. `full_stops` goes (nothing else uses it).
4. **Alignment and render.** Alignment runs on the final wav with the known text, so word timings, captions and scene timing follow the audio with no change. QA's silence limit (1.5 s) stays clear: 0.6 s plus Kokoro's edges, checked by a locked constant test with a 0.4 s edge allowance until measured.

## Numbers (contracts, this branch)

- `SPEECH_SENTENCE_PAUSE_S = 0.35`, `SPEECH_QUESTION_PAUSE_S = 0.6` (starting values).
- `TIKTOK_SYLLABLES` 262-380 becomes 234-338 and `TARGET_SYLLABLES` 275 becomes 245: the same seconds at 0.2655 s a syllable (60 / 253.5 plus the two spike scripts' 50 pauses over 607 syllables).
- `SPEECH_SYLLABLES_PER_MIN` (253.5), `SPEECH_WPM` (148), `TIKTOK_WORDS` and `TARGET_WORDS` stay until re-measured in CI (torch is never installed locally). `SPEECH_FULL_STOP_PAUSE_S` stays until p3e-pauses drops its import, then p3e-pause-numbers removes it.
- Approved scripts at the starting values, predicted: sample-65s 74.6 s becomes 85.1 s, demo-data 69.1 s becomes 76.1 s, the other five 62.5 to 75.3 s become 67.6 to 81.5 s. All stay inside 62 to 90 s.

## Locked tests

| File | Owner | Why it changes |
|---|---|---|
| `tests/script/test_sentence_pauses.py` (new) | p3e-pauses | The sentence rule and pause kinds |
| `tests/voice/test_kokoro_pauses.py` (new) | p3e-pauses | A question is followed by at least the question pause, sentences are never joined with no gap, no trailing silence, one model, per-call pause overrides; one heavy real-voice test (CI) |
| `tests/script/test_validate_length.py` | moves from p3c-syllables to p3e-pauses (last owner wins in conftest) | The formula now adds the inserted pauses and drops the last sentence's; `full_stops` tests removed; boundary helper uses one pause |
| `tests/test_speech_rate.py` | none (always runs) | Syllable sizes include the pause term; pause order and the silence limit |

All are under `tests/**`, and `pipeline/constants.py` is already locked, so `.harness/locks.yaml` needs no new line. Checked against a throwaway correct implementation (discarded): full suite 2386 passed with `LOOM_TASK=p3e-pauses`; on current code, 2319 passed without `LOOM_TASK` (main stays green) and only the 24 new-model tests fail with it.

## Tasks (`.harness/tasks/phase3e/`)

1. `p3e-pauses-contracts` (test_author, this branch): constants, tests, docs.
2. `p3e-pauses` (implementer): `validate.py` and `kokoro.py`. Gate 2 plus security review (validate.py is a trigger path). Heavy tests need a CI run.
3. `p3e-pause-audition` (architect spike, branch `spike/p3e-pauses`, push-triggered `spike_pauses.yml`): sample-65s and a question-bearing script voiced at A (0.25, 0.45), B (0.35, 0.6), C (0.45, 0.75); mp3s plus measured seconds, gaps and longest silence. A spike branch was picked over a `workflow_dispatch` input on render.yml: it keeps pause numbers out of a production workflow and needs no security review of a new input.
4. `p3e-pause-numbers` (test_author): locks the pick, re-fits the rate and word sizes from the measurements, removes `SPEECH_FULL_STOP_PAUSE_S`.

## Owner gates

- **P1 (after task 3):** pick the pause pair by ear.
- **P2 (now, default given):** with pauses, 160 words run longer than 65 s. Default: keep the 65 s target, so p3e-pause-numbers lowers `TARGET_WORDS` and `TIKTOK_WORDS` from the measured rate (scripts get fewer words). The other option is to keep 160 words and accept videos of about 72 to 78 s. Until task 4 lands, new scripts run a few seconds longer, still inside 62 to 90 s.

## Known risks

- "U.S. Navy" splits after "U.S." and gets a sentence pause. PLAN.md section 4 style rarely produces abbreviations; the splitter can learn them if a script shows it.
- Kokoro's per-call edge silence is unmeasured. sample-65s spoke in 71.22 s; 30 pauses add 10.5 s at B and 13.5 s at C, leaving about 0.28 s and 0.18 s a sentence of edge silence before it passes 90 s. The heavy render tests assert that limit on sample-65s, so the p3e-pauses PR's CI run is the first measurement: a fail on length alone goes back to the Architect as CONTRACT_CHANGE.md. The audition can branch from that PR to choose new values, and the go-live render.yml run should wait for p3e-pause-numbers.
- Per-sentence synthesis may shift Kokoro's intonation at sentence starts slightly; the owner hears it in the audition.
