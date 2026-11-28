# Handoff: p3c-voice-samples (Architect)

## Goal
Give the owner one mp3 per candidate deep male Kokoro voice for gate G1, and in the same run measure how fast each voice speaks, so p3c-contracts-voice can lock SPEECH_WPM, TIKTOK_WORDS, TARGET_WORDS and a syllable range for whichever voice is picked (`.harness/handoffs/p3c-plan.md`, "Voice" and "Syllable check").

## Status
done. The spike ran on the runner at VOICE_SPEED 0.9, and on 2026-11-28 the owner picked **bm_lewis at 0.9** (G1). Results below; closed out in p3c-wave1b-plan.
- The throwaway branch `spike/p3c-voice` (head `da6bf96`) is deleted after this handoff reaches main.
- The branch `docs/p3c-voice-samples` is superseded: this file goes to main on `plan/p3c-wave1b`. Do not push it.

## Results (run at speed 0.9, artifact `voice-samples`)
- The af_heart control spoke sample-65s in 69.83 s against 69.5 s in render run 43873059742, so the spike measures what a render does.
- Every bm_* voice ran with VOICE_LANG_CODE "b" on the pinned packages. That risk is closed.
- Text counts: sample-65s 167 words, 315 syllables, 31 full stops; demo-data 181, 292, 21; short-words 175, 194, 16; long-words 132, 465, 14.

| bm_lewis at 0.9 | Value |
|---|---|
| sample-65s, demo-data, short-words, long-words | 72.55 s, 69.58 s, 49.05 s, 103.38 s |
| SPEECH_WPM (sample-65s and demo-data) | 147 |
| syllables a minute | 275.9 |
| pause per full stop | 0.212 s |
| largest residual of the fit | 3.46 s (second largest of the 12 voices; check per text before locking) |
| TIKTOK_WORDS, TARGET_WORDS | (152, 220), 159 |
| syllable range, syllable target | (264, 381), 276 |
| sha256 (`voices/bm_lewis.pt`) | b5204750dcba01029d2ac9cec17aec3b20a6d64073c579d694a23cb40effbd0e |

The full table for all 12 voices is `table.md` in the artifact (the owner's copy is `out/spike-voice/`).

## What changed
- **Throwaway branch `spike/p3c-voice` (never merged):**
  - `spike/voice_samples.py`: for each voice, sets its sha256 and lang code (`a` for am_*, `b` for bm_*) on the module globals of `pipeline.voice.kokoro` at runtime and calls the production `synthesize()` on four narrations, so the numbers come from the same code path the pipeline uses. It records wav seconds, synth time, words, syllables, full stops and commas per text, makes the first 25 s of sample-65s into `<voice>.mp3`, then fits each voice and writes `results.json` and `table.md`. A failing voice becomes an error row and the rest still run. `af_heart` runs first as a control, not a G1 candidate: its sample-65s spoke in 69.5 s in render run 43873059742 (render_one passes `script.narration_text()` to `synthesize()` at the default speed, as the spike does). If its row lands near 69.5 s, the spike measures what a render does; if not, nothing gets locked from it. `--self-check` runs the counting and fit checks without Kokoro.
  - `spike/short-words.txt` (175 words, 194 syllables, 16 full stops) and `spike/long-words.txt` (132 words, 465 syllables, 14 full stops). Both are in-niche, digit-free, with about the same number of full stops but very different syllables per word, so the fit's two terms are not collinear.
  - `.github/workflows/spike_voice.yml`: runs on push to `spike/p3c-voice` only, same pinned actions and hashed torch install as `render.yml`, `contents: read`, 90 min timeout. Puts the table in the run summary and uploads artifact `voice-samples` (12 mp3s, `results.json`, `table.md`, kept 7 days). `SPEED` and `VOICES` are env values at the top, so a rerun at 0.85 on the top three is a one-line edit and a push.
- **This branch (`docs/p3c-voice-samples`):** this handoff only.

## Decisions made
- **One job, voices one after another**, not a matrix. Eleven jobs would install torch eleven times. synthesize() reloads the model on every call (44 loads of a few seconds each), which is accepted so the spike measures the real code path.
- **Counting rules the fit uses.** p3c-contracts-voice must lock exactly these, or the fitted rate does not apply:
  - words: `len(text.split())`, the same as `Script.narration_words()`.
  - syllables: digits are spelled out first, then each whitespace word containing a letter counts its `[aeiouy]+` groups (lowercased), minimum 1. No silent-e or other rules; their bias is absorbed by the fitted rate.
    ```python
    sum(max(1, len(re.findall(r"[aeiouy]+", w))) for w in spoken.lower().split() if re.search("[a-z]", w))
    ```
  - digits: `\d+(?:,\d{3})*(?:\.\d+)?` is spelled as Kokoro reads it. Four-digit numbers 1100 to 1999 and 2010 up, with no comma, are read as pairs ("1997" nineteen ninety-seven, "1905" nineteen oh five, "1900" nineteen hundred). Everything else is cardinal without "and" ("3,219" three thousand two hundred nineteen, "2005" two thousand five), and decimals read "point" plus digits.
  - full stops: runs of `[.!?]` not followed by a digit (`[.!?]+(?!\d)`), so "..." counts once and "3.5" counts none. Commas (`,(?!\d)`) are recorded but are not in the fit.
- **Fit:** least squares with no intercept, `seconds = syllables / rate + full_stops * pause`, over all four texts per voice. Residuals per text are in `results.json`; the table shows the largest.
- **Proposed constants, computed for every voice** so a rerun after G1 is not needed:
  - SPEECH_WPM = words / seconds over sample-65s and demo-data only (the two real scripts), rounded.
  - TIKTOK_WORDS = (ceil(62 * wpm / 60), floor(90 * wpm / 60)) and TARGET_WORDS = round(65 * wpm / 60), the same rounding as the constants.py comment.
  - syllable range = (ceil(62 / k), floor(90 / k)) and target = round(65 / k), where k = 1 / rate + d * pause seconds per syllable and d is the real scripts' full stops per syllable (52 / 607). This assumes a script has about the real scripts' full-stop density; the predicted-seconds rule in p3c-syllables uses the real full-stop count, so the range is only a size guide.

## Tried and abandoned
none.

## Known risks
- **No digits-to-words normaliser exists in `pipeline`.** p3c-plan says "digits read as words through the existing normaliser", but `pipeline/factcheck/normalise.py` only goes from words to numbers. p3c-syllables needs a speller like the spike's `spoken_number`, and p3c-contracts-voice must specify it. The Architect should fix that line in p3c-plan and the p3c-syllables YAML when planning wave 3.
- **The year rule is a guess at how misaki reads numbers.** If Kokoro says "one thousand nine hundred ninety-seven", sample-65s gains a few syllables. That is small against 315, and the mp3s let the owner hear it.
- **bm_* voices** use misaki's British G2P with espeak-ng `en-gb`. If lang `b` fails with the pinned packages, those rows say "failed" with the error. That answers the plan's question, and the am_* voices are unaffected.
- **Four points for two parameters per voice.** A large residual on one text means the model misses something (commas, say); check the residuals before locking.
- The fit's largest residual for bm_lewis is 3.46 s. p3c-contracts-voice reads the per-text residuals in `results.json` before it locks the syllable rule.

## Next step
Steps 1 to 4 are done (G1: bm_lewis at 0.9; numbers in Results and in the p3c-contracts-voice YAML). Step 5 is replaced by pushing `plan/p3c-wave1b`. Step 6 stays.
1. **Owner: push the spike** (from the main checkout, which shares these branches):
   ```
   git push -u origin spike/p3c-voice
   ```
   The push starts the `spike-voice` workflow. Nothing else triggers on that branch (ci.yml runs on push only for `main` and `scripts/**`).
2. **Owner: wait for the run and fetch the results:**
   ```
   gh run list --branch spike/p3c-voice --limit 1
   gh run watch <run-id>
   gh run download <run-id> -n voice-samples -D out/spike-voice
   ```
   The numbers table is also on the run's summary page in the Actions tab. `out/` is git-ignored, so check with `git status` that nothing from the download shows up.
3. **Owner, gate G1:** listen to `out/spike-voice/<voice>.mp3` and pick one. For a 0.85 try on the top three, edit `SPEED: "0.85"` and `VOICES: a,b,c` in `.github/workflows/spike_voice.yml` on `spike/p3c-voice`, commit, push, and repeat step 2.
4. **Architect (close-out of this task):** copy the picked voice's row (rate, pause, residuals, proposed constants) into a "Results" section here, set Status to done, and update p3c-contracts-voice's YAML with the numbers, the counting rules above and the speller gap.
5. **Owner: push this branch** (`git push -u origin docs/p3c-voice-samples`) and merge its PR once step 4 is in.
6. **Cleanup once this handoff is on main:**
   ```
   git push origin --delete spike/p3c-voice
   git branch -D spike/p3c-voice
   ```

## Docs
- This handoff is the only doc change now.
- At close-out (step 4): the p3c-contracts-voice YAML (numbers and counting rules), the p3c-plan "Syllable check" line about the normaliser, and the orchestrator State block.
- PRD.md and spec.md change in p3c-contracts-voice, not here.

## Evidence
- `python spike/voice_samples.py --self-check`: passed (number speller, syllable, stop and comma counts, and the fit recovers a known rate of 240 syllables a minute and a 0.5 s pause exactly).
- `ruff check spike`: clean.
- Text counts from `load_texts()`: sample-65s 167 words, 315 syllables, 31 full stops; demo-data 181, 292, 21; short-words 175, 194, 16; long-words 132, 465, 14.
- `table()` checked with fake rows, including an error row.
- `spike_voice.yml` parses with `yaml.safe_load`. actionlint was not run locally.
- Not run: Kokoro, ffmpeg and the workflow itself (heavy, runner only).
