# Handoff: p3c-contracts-voice-liam (Architect, test_author)

## Goal
Re-pin the voice to the owner's G1b pick (am_liam, speed 0.75, lang "a") and re-lock the speech rate, word and syllable ranges from the p3c-voice-liam spike's am_liam_0.75 row.

## Status
done. Branch `plan/p3c-contracts-voice-liam`, committed, not pushed.

## What changed
- `pipeline/constants.py`:
  - `VOICE_NAME` "am_liam", `VOICE_LANG_CODE` "a", `VOICE_SPEED` 0.75. `VOICE_FILE_SHA256` swaps `voices/bm_lewis.pt` for `voices/am_liam.pt` (hash from the task YAML, HF tree at the unchanged `VOICE_REPO_REVISION`).
  - `SPEECH_WPM` 148 (348 words in 141.14 s). `TIKTOK_WORDS` (153, 222), `TARGET_WORDS` 160.
  - `SPEECH_FULL_STOP_PAUSE_S` 0.0 and `SPEECH_SYLLABLES_PER_MIN` 253.5 (see Decisions). `TIKTOK_SYLLABLES` (262, 380), `TARGET_SYLLABLES` 275.
  - Every comment that cited bm_lewis, 0.9 or the old fit is rewritten.
- `tests/script/test_validate_length.py` (prose and one size only; the assertions read the constants):
  - The SHORT_WORDS comment uses the new short-words row (46.62 s). The regression script (180 words, 249 syllables) now predicts about 59 s, still below 61.5 s.
  - The hook test goes from 60 to 70 hook sentences. At 60 it would have landed at about 90.4 s, only 0.4 s past the 90 s ceiling. At 70 it lands at about 95 s.
  - Docstrings now give about 0.24 s a syllable and about 110 s for the long-words script.
- `tests/test_pins.py`: the docstrings name am_liam and lang "a".
- Docs: PLAN.md section 4 (the words column, the voice line and the speech-rate line), PRD.md R2.1 plus a new 2026-12-01 G1b entry in section 7 that supersedes 2026-11-28, and spec.md (speech rate, predicted length, 65 s format, voice, voice length check, word target, voice file name).

## Decisions made
- The two-term fit at 0.75 gave a pause of -0.149 s. That is not above zero, so per the YAML the pause is locked at 0 and the rate is refitted on syllables alone: least squares with no intercept over the four texts gives 253.46, kept as 253.5 a minute.
  - Residuals (measured minus predicted, at 253.5): sample-65s -3.34 s, demo-data +0.81, short-words +0.70, long-words +1.49.
  - The new largest residual is 3.34 s, up from 1.45 s with the negative pause. It is still below the bm_lewis fit's 3.46 s.
  - The spike's syllable range (267, 386) and target 279 came from the two-term fit. With the pause at 0 they become (262, 380) and 275.
- The `SPEECH_FULL_STOP_PAUSE_S` constant stays, set to 0.0, rather than being removed. The locked formula in test_validate_length.py and p3c-syllables both use it, so a later fit can give it a positive value again without a contract change.
- Range check (the stop condition holds):
  - Words: sample-65s (167) and demo-data (181) both lie inside (153, 222).
  - Predicted seconds: about 74.6 s for sample-65s and 69.1 s for demo-data, both inside 62 to 90 s.
  - Measured seconds: 71.22 s and 69.92 s.
- `.harness/locks.yaml` is unchanged: no new contract or test file, and `tests/**` and `pipeline/constants.py` are already locked.

## Tried and abandoned
- Running pytest directly: a stray `tests` package in global site-packages shadows the repo's `tests/` (lessons.md 2026-11-15 and 2026-11-27). Used the shim instead (`out/run_tests_shim.py`, gitignored, not committed).

## Known risks
- sample-65s is predicted 3.34 s slower than it spoke. A script predicted near 62 s could therefore speak at about 59 s and fail QA after rendering, the same weak point as before (architecture.md section 7). The heavy CI and render runs will show whether the syllable-only model holds.
- The am_liam hash is copied from the task YAML. Only a heavy CI run, which downloads the file, verifies it.
- The test_validate_length.py tests stay skipped until p3c-syllables is done, so their new sizes are checked by hand here, not run.

## Next step
Owner pushes the branch and opens a PR; heavy CI checks the voice pin and the synthesize length test. Then p3c-contracts-script and p3c-syllables can start.

## Docs
- Done here: PLAN.md section 4, PRD.md R2.1 and section 7 (G1b entry), spec.md (rows for speech rate, predicted length, 65 s format, voice, voice length check, word target; voice file name in section 7).
- For close-out (outside paths_allowed):
  - architecture.md:149: the weak point cites the bm_lewis fit (275.9 a minute plus 0.212 s, off by up to 3.5 s). It should now cite am_liam at 0.75: 253.5 a minute, no pause term, largest residual 3.34 s, with sample-65s 3.34 s faster than predicted.
  - workflow.md: add a status row for p3c-contracts-voice-liam.
  - CLAUDE.md Status: the voice is am_liam at 0.75 (G1b 2026-12-01).
  - `.harness/status.yaml`: mark the task done.
- Not changed: the phase3c task YAMLs that cite bm_lewis are done tasks and record history. One exception is 06_contracts_render.yaml, which already points to this task's voice.

## Evidence
- `LOOM_TASK` unset.
- `ruff check .`: all checks passed.
- `mypy --strict pipeline/`: no issues in 35 source files.
- `python tests/docs_check.py`: passed.
- `python out/run_tests_shim.py -q` (the full suite through the site-packages shim): 1841 passed, 196 skipped. The skips are heavy tests (CI only) and tests owned by tasks that are not done, including test_validate_length.py until p3c-syllables. `tests/test_speech_rate.py` and `tests/test_pins.py` pass with the new constants.
- Refit arithmetic (python, from results.json):
  - rate = 60 · Σs² / Σ(s·t) = 253.46.
  - k = 60 / 253.5 = 0.23669 s a syllable.
  - Syllable range: 62 / k = 261.95, rounded up to 262; 90 / k = 380.25, rounded down to 380. Target: 65 / k = 274.6, rounded to 275.
  - Words: 62 · 148 / 60 = 152.9, rounded up to 153; 90 · 148 / 60 = 222.0, rounded down to 222. Target: 65 · 148 / 60 = 160.3, rounded to 160.
