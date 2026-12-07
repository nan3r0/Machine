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

## Revision 2026-12-07 (p3e-pauses-fix): one Kokoro call, pauses spliced in

This section replaces Fix step 2 and the last two Known risks above.

**What CI showed.** PR #311, run 47913100048: the pause test passed, but every heavy length test failed. align_sample (16 words) gave 11.90 s against 6.49 s expected; sample-65s gave 122.05 s against 71.22 s before the change. With the inserted pauses taken out, voiced length was about 1.6 to 1.7 times the baseline for every script. That is a ratio, not a fixed cost per call, so the premise of about 0.28 s of edge silence a sentence was wrong.

**Cause, from the pinned kokoro 0.9.4 wheel.**
- `pipeline.py:232`, `KPipeline.infer`: `return model(ps, pack[len(ps)-1], speed, return_output=True)`. The style vector is the voice pack row picked by the phoneme count of the call's chunk.
- `model.py`, `forward_with_tokens`: `s = ref_s[:, 128:]` feeds the duration predictor, and `model.py:108` computes `duration = torch.sigmoid(duration).sum(axis=-1) / speed` from it. The style row therefore sets the durations.
- `pipeline.py:195-222`, `en_tokenize`: a whole-narration call is cut into chunks of up to 510 phonemes, so the baseline (and the 253.5 syllables a minute fit) used rows near 510. One call per sentence uses rows of about 30 to 100, which speak slower for am_liam. The source proves the mechanism; the size (1.6x) is a property of the am_liam pack and matches CI. Each call's bos/eos frames (`model.py` `forward`, `[0, *input_ids, 0]`) add a smaller fixed part.

**Fix.** `_write_speech` goes back to one `pipeline(text, voice=..., speed=...)` call with the whole narration, as before this task. The speech is the same audio that SPEECH_SYLLABLES_PER_MIN was fitted on, so no rate re-fit is needed, and validate.py's length model (syllables plus the inserted pauses) stays as the implementer wrote it.
- Each Result carries misaki tokens with `end_ts`, seconds into that Result's audio (`join_timestamps`, `pipeline.py:285`).
- The pause after a sentence goes after the last token whose text ends at or before that sentence's end in the narration. Offsets come from `str.find` walking forward, so a token whose text misaki changed is skipped, not fatal.
- If that token ends its Result (common, since `waterfall_last` prefers sentence ends), the pause goes after the Result. Otherwise the cut is the quietest sample within `VOICE_CUT_SNAP_S` (0.05 s) of the token's `end_ts`: `join_timestamps` starts about 3 frames (75 ms) early (`pipeline.py:296`), and a cut on loud audio clicks.
- A token with no `end_ts` (no phonemes, or `join_timestamps` stopped early) uses the nearest earlier timed token of its Result; with none, the pause goes at the Result's start. A sentence end no found token reaches gets its pause at the start of the first Result. None of these fail the voice step.
- No sample is dropped or repeated. Text with one sentence needs no tokens, so the older voice test fakes still hold.
- The intonation risk (sentence starts voiced in isolation) goes away.

**Rejected.**
- A fixed style vector passed to each per-sentence call (`load_voice` accepts a tensor): the rate under that row is unmeasured, the per-call edges stay, and the locked voice-path assertion breaks.
- A CI diagnostic first: not needed, because the fix reuses the measured synthesis. Cut quality is heard in the P1 audition.

**Contracts changed (branch `plan/p3e-pauses-fix`).**
- `pipeline/constants.py`: `VOICE_CUT_SNAP_S = 0.05`, `SPEECH_LENGTH_TOLERANCE = 0.1`.
- `tests/voice/test_kokoro_pauses.py`: the fake yields Results with tokens and a quiet sample in each sentence-end token. The tests require one call with the whole narration, the snap to the quiet sample, a pause after a Result that ends on a sentence, no split at "3.5", and a skipped unknown token. New heavy test `test_real_voice_length_matches_the_length_model`: sample-65s voiced within SPEECH_LENGTH_TOLERANCE of `predicted_seconds` (about 81.7 s expected against 85.1 s predicted). The old locked tests only caught the slowdown at the 90 s cap.
- `tests/voice/test_kokoro.py::test_acceptance`: the expected seconds add align_sample's two pauses.
- No new lock line: both test paths are under `tests/**`, and constants.py is already locked.

**Owner gates.** P2 is unchanged because the speech rate does not change. P1 (the audition) still picks the pause pair.

## Revision 2026-12-07 (P1): owner's pick, insert only what is missing

**Owner decisions (2026-12-07).**
- Gate P1: pause pair A. `SPEECH_SENTENCE_PAUSE_S = 0.25`, `SPEECH_QUESTION_PAUSE_S = 0.45`.
- Silence fix approved: at each cut, measure the silence Kokoro already left there (contiguous near-silent samples on both sides of the cut, below `SILENCE_NOISE_DB`, the floor render QA uses) and insert `max(0, pause - existing)`. The gap after a sentence becomes the larger of the pause and Kokoro's own gap, never the sum.
- Loop-line task approved for the backlog, not this change: `.harness/backlog.md`, proposed id p4f-loop-line.

**What the audition showed (run 47934021942, `out/spike-pauses/results.json`).** Kokoro is not silent at a sentence end after all. Its own gap (`edge_s`: the silence run around a cut minus the pause) has a median of 0.2 to 0.54 s per text, and is about 1.03 to 1.09 s where Kokoro splits its output into Results. At A, blood-falls' longest silence was 1.54 s (a question at a Result boundary: 1.09 s plus 0.45 s), which reaches `MAX_SILENCE_S`. With the fix the worst gap is the 1.09 s Kokoro leaves on its own.

**Length model: no pause term.** validate.py cannot know Kokoro's gaps, so the choice was between two fits over the seven audition texts. Each length is simulated as Kokoro's own audio (wav minus the inserted A pauses; the same for A, B and C to 0.01 s) plus `max(0, pause - edge_s)` per pause:

| Model | Rate | Largest error |
|---|---|---|
| syllables / rate plus every pause (as now) | 264.5 | +6.8 % on sample-65s (30 pauses), -4.2 % on the 14-pause texts |
| syllables / rate, no pause term | 246.0 | +3.2 s, 4.2 % (sample-65s) |

Pair A adds only 0 to 2.4 s a script once Kokoro's gap counts, so a term of 0.25 s a sentence over-predicts the texts with many sentences, and over-prediction is the risky direction near the 62 s floor. So `predicted_seconds = syllables / SPEECH_SYLLABLES_PER_MIN * 60`, with the rate fitted on lengths that include the pauses. The lengths are simulated from the spike's measured gaps, not voiced with the fix: `test_real_voice_fits_the_length_model_and_the_silence_limit` checks them in CI on the seven measured texts, within `SPEECH_LENGTH_TOLERANCE` (0.1).

**Numbers** (1165 words, 2052 syllables, 500.88 s over the six approved scripts and demo-data):
- `SPEECH_WPM` 140 (139.6). `TIKTOK_WORDS` (145, 210), `TARGET_WORDS` 152.
- `SPEECH_SYLLABLES_PER_MIN` 246.0 (245.95). `TIKTOK_SYLLABLES` (255, 369), `TARGET_SYLLABLES` 266.
- `SPEECH_FULL_STOP_PAUSE_S` removed. No new constant: the gap fix uses `SILENCE_NOISE_DB`.
- Approved scripts: 155 to 174 words, 64.4 to 77.6 s predicted, all inside the new limits.

**Tasks.**
- p3e-pause-numbers (test_author, branch `plan/p3e-pause-numbers`): constants, locked tests, docs.
- p3e-pause-gap (implementer, new, `05_pause_gap.yaml`): `kokoro.py` measures and tops up, `validate.py` drops the pause term. It now owns `tests/voice/test_kokoro_pauses.py` and `tests/script/test_validate_length.py`, so those files skip on main until it is done. Acceptance: `test_kokoro_gap_across_results_counts_toward_the_pause`, the Result-boundary case behind the 1.54 s flag.

**Risk for the owner.** The owner picked A by ear with the pause added on top of Kokoro's gap (a typical gap of 0.45 to 0.8 s). With the fix most sentence ends keep Kokoro's own gap and get little or nothing added, so the voice will sound tighter than what was heard. If it sounds rushed, the next step is a larger pair, not going back to adding.
