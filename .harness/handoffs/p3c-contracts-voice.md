# Handoff: p3c-contracts-voice (Architect, test_author)

## Goal
Lock the deep male voice picked at G1 (bm_lewis at 0.9) and the length contract that comes with it: the new VOICE_* pin, the 147 wpm word sizes, and a syllable-based predicted-seconds rule that p3c-syllables builds in validate.py (p3c-plan.md, "Voice" and "Syllable check").

## Status
partial, awaiting CI. Branch `plan/p3c-contracts-voice`, committed, not pushed. The heavy tests (the bm_lewis sha256 pin and lang `b` through the production KPipeline, the golden render of sample-65s) skip locally, and a skipped heavy test is not a pass. Done once heavy CI is green on the PR. The owner merges the contracts PR before p3c-syllables starts.

## What changed
- `pipeline/constants.py`:
  - VOICE_NAME "bm_lewis", VOICE_LANG_CODE "b", VOICE_SPEED 0.9 (unchanged). The af_heart sha256 entry is replaced by `voices/bm_lewis.pt` b5204750...bd0e. Weights entry and revision unchanged.
  - SPEECH_WPM 147, TIKTOK_WORDS (152, 220), TARGET_WORDS 159. The comments now cite the spike (sample-65s 167 words in 72.55 s, demo-data 181 in 69.58 s), not af_heart's run 43873059742.
  - New: SPEECH_SYLLABLES_PER_MIN 275.9, SPEECH_FULL_STOP_PAUSE_S 0.212, TIKTOK_SYLLABLES (264, 381), TARGET_SYLLABLES 276. TIKTOK_SECONDS (62, 90) and the 65 s target stay.
- `tests/script/test_validate_length.py` (new, owned by p3c-syllables, so it is skipped until that task runs). Its module docstring is the contract:
  - public `spell_numbers`, `syllables`, `full_stops` and `predicted_seconds` in validate.py;
  - `problems()` reports a miss with a message that starts "narration" and contains "seconds".
  - It locks exactly the spike's counting rules (words by `split()`, the number speller, `[aeiouy]+` groups with a minimum of 1 and no silent-e rule, `[.!?]+(?!\d)`), plus the formula. It also asserts that sample-65s and demo-data count 167/315/31 and 181/292/21, as the fit counted them.
  - It has boundary scripts 0.5 s inside and outside 62 s and 90 s at the word-range ends, a check that the hook and loop line count, and a long-word script inside the word range that is rejected.
  - `test_acceptance` is the regression: the old Phase 2 filler (short words, 180 words) passes the word rule, predicts about 54 s and is rejected for its seconds alone.
- `tests/test_speech_rate.py` (new, no owner, always runs): TIKTOK_WORDS and TARGET_WORDS derive from SPEECH_WPM, and TIKTOK_SYLLABLES and TARGET_SYLLABLES derive from the fitted rate and pause at the real scripts' density (52 full stops per 607 syllables).
- `tests/test_pins.py`: two new tests. Exactly one `voices/*.pt` pin, the chosen voice's, which catches a stale af_heart entry the subset check missed. And VOICE_LANG_CODE equals VOICE_NAME's first letter (a bm_* voice needs "b").
- Fixtures changed so the existing tests keep passing once the seconds rule lands:
  - `tests/script/scripts.py` FILLER: 22 longer words, 44 syllables, so `make_script()` predicts about 69 s. The old filler predicted 48 s.
  - `test_survivors.py` `at_cap_script`: "harbour" (2 syllables) replaces "sound".
  - `test_batch_hook.py`: the clipped-hook test uses 16 unknown names instead of 40 years. The years added about 47 s and pushed the script to 116 s.
  - `test_validate.py`: the inside-bounds word tests check the word message only, because `script_with_words` uses a one-syllable filler. Its acceptance test still asserts `make_script()` has no problems.
- `.harness/tasks/phase3c/11_syllables.yaml`: notes name the public functions and the message shape.
- PLAN.md section 4, spec.md (speech rate, a new predicted-length row, format, voice, voice length check, word target, voice package line) and PRD.md (R2.1, R12.1, a 2026-11-28 decision).

## Decisions made
- **Residuals, per text (measured minus predicted, bm_lewis):** short-words +3.46 s, sample-65s -2.55 s, demo-data +1.61 s, long-words -0.73 s. **short-words dominates.** The fit under-predicts short-word text, which is the safe direction at the floor: a short-word script is rejected a little early. The unsafe case is sample-65s at -2.55 s (predicted 75.07 s, spoke 72.55 s). A real script predicted at 62 to 64.5 s may speak about 59.5 to 62 s and fail post-render QA. I kept 62 to 90 s as specified. The pattern (short words long, real scripts short) suggests a per-word cost the two-term model lacks. A third term would need more texts than the spike's four.
- Constant names: SPEECH_SYLLABLES_PER_MIN (as in the YAML), SPEECH_FULL_STOP_PAUSE_S, TIKTOK_SYLLABLES, TARGET_SYLLABLES.
- Locked only what the spike's rules force: the spec examples plus 1100, 2000, 2009, 2010, 2013, 1099, 1,900, 2.75 and the hyphen ("twenty-one" counts 4, because the hyphen splits "y" from "o"). Left open: decimal zero, accented letters, digits glued to letters ("1990s").
- The tests were run against a scratch reference implementation (git-ignored `out/ref/`, monkeypatched into validate through a pytest plugin) before locking (lessons 2026-11-27). The reference reproduces the spike's counts on both real scripts exactly.
- The existing scripts' predicted lengths: `queue/approved/sample-65s.json` 75.1 s and `tests/fixtures/scripts/demo-data.json` 68.0 s. Both are inside 62 to 90 s and not near the floor.

## Tried and abandoned
- A filler for `script_with_words` that passes the seconds rule at both word bounds. The window is 1.861 to 1.871 syllables a word, too narrow to hit at every count, so those tests now check the word rule only.

## Known risks
- **A rule changes meaning (owner):** "accepted 152 to 220 words" is no longer an acceptance range. It is a size cap, and the decision is the predicted seconds. At sample-65s density (1.89 syllables a word) about 200 words already predicts 90 s, and at demo-data density a script needs about 165 words to reach 62 s. PLAN.md, spec.md and PRD.md R12.1 now say so.
- `pipeline/script/generate.py` still asks the writer for TARGET_WORDS and TIKTOK_WORDS only (lines 36 to 38). Once p3c-syllables lands, a writer answer that fits the words but not the seconds fails validate. Workflow A then retries or leaves the script out, which costs Gemini calls under the 20 a day writer limit. A prompt change (target syllables, or "long words take longer") needs its own task. generate.py is outside this task.
- The fit floor margin is above (sample-65s -2.55 s).
- PRD R12.2 and R12.3 still say "TIKTOK_WORDS" and "word bounds". render_one and the queue check call `validate.problems`, so after p3c-syllables they also enforce the seconds. The text is not wrong, only incomplete; I left it to the p3c-syllables close-out.
- `pipeline/voice/kokoro.py` has no hard-coded voice or language; it reads the constants.

## Next step
1. Owner: push `plan/p3c-contracts-voice` and open a PR (a draft is enough to start CI). When CI, heavy jobs included, is green, set this handoff to done and merge. The heavy voice tests run bm_lewis through this branch's code for the first time; the spike already ran it on the runner. Every workflow that voices installs espeak-ng, which lang `b` needs.
2. Then p3c-syllables (wave 6 in p3c-plan) can run against the locked tests.
3. Consider a writer-prompt follow-up task (see Known risks).

## Docs
- Done here: PLAN.md section 4 (table and tone bullets), spec.md (speech rate, predicted length, format, voice, voice length check, word target, voice package), PRD.md (R2.1, R12.1, decision 2026-11-28), the p3c-syllables YAML notes.
- At close-out (outside paths_allowed):
  - workflow.md criterion map: R12.1 adds `tests/script/test_validate_length.py`, and the R2.1 row adds `tests/test_speech_rate.py` next to the pins.
  - architecture.md: section 7 weak points, the fit's -2.55 s on sample-65s.
  - CLAUDE.md Status: p3c-contracts-voice done. Its "speech-rate constants fix (144 wpm, ...)" is a Phase 1 history line and can stay, or gain "(now 147 wpm, bm_lewis)".
  - lessons.md: the 2026-11-27 Kokoro syllables entry can note that the syllable rule is now locked.
  - orchestrator State block.
- p3c-plan.md: nothing; its Syllable check correction is already in.

## Evidence
- `ruff check .`: All checks passed.
- `mypy --strict pipeline/`: no issues in 35 files.
- `python tests/docs_check.py`: passed.
- Full suite without LOOM_TASK (repo `tests` preloaded as `sys.modules['tests']`): 1793 passed, 244 skipped.
- Full suite with LOOM_TASK=p3c-syllables and the reference validator: 1842 passed, 195 skipped. The new file alone: 49 passed with the reference, 49 failed against the current validate.py.
- `pytest .harness/tests`: 90 passed.
- Heavy tests (Kokoro) skipped locally; they run in CI.
