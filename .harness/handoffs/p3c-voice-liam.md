# Handoff: p3c-voice-liam (Architect)

## Goal
Re-run the p3c-voice-samples spike on the owner's new pick (am_liam, fallback am_fenrir, lang "a") at lower speeds, so the owner can listen and pick one voice and speed pair at gate G1b, and p3c-contracts-voice-liam can lock the length constants from measured numbers.

## Status
partial, awaiting the runner. The code is committed on the throwaway branch `spike/p3c-voice-liam` (head `b9aadcf`, on top of the kept p3c-voice-samples commit `da6bf96`). Nothing has run yet: the owner pushes that branch, which triggers `.github/workflows/spike_voice.yml`. After the run, the results go into this handoff and the owner listens (G1b).

## What changed
- **Throwaway branch `spike/p3c-voice-liam` (never merged):**
  - `spike/voice_samples.py`: `--speed` and `--voices` are replaced by `--pairs`, a list of `voice:speed` items. One run now covers every pair: af_heart 1.0 (control), am_liam 0.70, 0.75, 0.80 and am_fenrir 0.75. The four texts, the counting rules and the fit are unchanged.
  - Per pair the run records the four narrations' seconds, a 25 s mp3 of sample-65s named `<voice>_<speed>.mp3` (for example `am_liam_0.75.mp3`), the two-term fit (syllables a minute, pause per full stop) with every per-text residual, and `in_range`: whether sample-65s (167 words) and demo-data (181) land inside 62 to 90 s. All of it goes to `results.json` (keyed by pair) and `table.md`, whose table now lists all four residuals and the in-range result instead of only the largest residual.
  - `--self-check` gains asserts for the pair parser, the mp3 name and the 62 s edge of `in_range`.
  - `.github/workflows/spike_voice.yml`: triggers on push to `spike/p3c-voice-liam` (and `spike/p3c-voice-liam-run`, in case that fallback name is used); `PAIRS` replaces `SPEED` and `VOICES`. Still `contents: read`, no secrets, no Flux calls. It puts `table.md` in the run summary and uploads artifact `voice-samples` (five mp3s, `results.json`, `table.md`, kept 7 days).
- **This branch (`docs/p3c-voice-liam`, cut from origin/main):** this handoff only.

## Decisions made
- Pairs are one env string (`PAIRS`) rather than a voice list times a speed list, because the wanted set is not a grid (am_fenrir only at 0.75, af_heart only at 1.0).
- A failing pair becomes an error row and the rest still run, as before.
- The mp3 name uses two decimals (`af_heart_1.00.mp3`) so names sort and match the pair keys.

## Tried and abandoned
none.

## Known risks
- The model cache key hashes `spike/voice_samples.py`, so the first run downloads the Kokoro weights again (a few minutes, unmetered on the public repo).
- Kokoro's length scales about as 1/speed, but at 0.70 the voice may sound dragged; the owner's ear decides, not the numbers.
- At 0.80 the p3c-replan-animation estimate puts both real scripts right on the 62 s floor; the `in_range` column decides that.

## Next step
1. Owner pushes `spike/p3c-voice-liam`; the `spike-voice` run takes about 15 to 20 minutes.
2. Download artifact `voice-samples`, listen to the five mp3s, check the af_heart control lands near 69.5 s on sample-65s, and pick one pair (G1b).
3. p3c-contracts-voice-liam locks VOICE, VOICE_SPEED and the length constants from that pair's row in `results.json`, after reading its per-text residuals.
4. Delete `spike/p3c-voice-liam` once this handoff reaches main with the results.

## Docs
none yet. After G1b the picked pair and its numbers go into this handoff, and p3c-contracts-voice-liam updates spec.md and the constants.

## Evidence
- `python spike/voice_samples.py --self-check`: self-check passed.
- `ruff check spike/voice_samples.py`: all checks passed.
- Offline smoke test of `table()` with fabricated rows and one error row: 14 columns, error row padded correctly.
- Workflow YAML parses; actionlint is not installed locally, so the first push is the real check of the workflow.
- No Kokoro run locally (heavy, CI only).
