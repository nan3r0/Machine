# Handoff: p3e-pause-audition (Architect)

## Goal
Give the owner, for gate P1, one mp3 per pause variant of the Bloop (sample-65s) and of clever-hans (two question pauses), plus measured numbers for every approved script and demo-data, all through the production `kokoro.synthesize()` as merged in PR #311 (one Kokoro call, pauses spliced at sentence-end tokens). Plan: `.harness/handoffs/p3e-pauses-plan.md`, "Tasks" and "Revision 2026-12-07".

## Status
done: run 47934021942 on `spike/p3e-pauses`. Owner gate P1 (2026-12-07): pair A (0.25 s, 0.45 s), with the voice topping up Kokoro's own gap instead of adding to it. Numbers and the follow-up tasks are in `.harness/handoffs/p3e-pauses-plan.md`, "Revision 2026-12-07 (P1)" (p3e-pause-numbers, p3e-pause-gap).

## What changed
Branch `spike/p3e-pauses` only, never merged:
- `spike/pause_variants.py`: for each variant (sentence pause, question pause) A (0.25, 0.45), B (0.35, 0.6), C (0.45, 0.75), speaks every `queue/approved/*.json` plus `tests/fixtures/scripts/demo-data.json` with `synthesize(..., sentence_pause_s=..., question_pause_s=...)`. It wraps `kokoro._pause_cuts` at runtime to record each cut and each Result's length, so it can say where every pause landed in the wav. Per variant and text, `results.json` holds: wav seconds, predicted seconds (validate's syllable rate plus this variant's pauses), syllables, sentence and question pause counts, longest silence, median Kokoro edge, flags, and a `pauses` list with, for each pause, the last 60 characters of the sentence it follows, `at_s` (seconds into the wav where the zeros start), `pause_s` and `edge_s`. mp3s are `<variant>_sample-65s.mp3` and `<variant>_clever-hans.mp3`. `--self-check` tests the pure helpers without Kokoro or ffmpeg.
- `.github/workflows/spike_pauses.yml`: push to `spike/p3e-pauses` only, `contents: read`, actions pinned by SHA (same as render.yml), the same hashed torch install and model cache key as render.yml, no secrets, 60 min timeout. The only interpolated value is the workflow's own `VARIANTS` env, passed as a quoted shell variable. Writes `table.md` to the run summary and uploads artifact `pause-variants` (6 mp3s, `results.json`, `table.md`, kept 7 days).

## Decisions made
- **Silence measured once per wav** with silencedetect at SILENCE_NOISE_DB and a 0.05 s minimum, so every pause shows up. The longest run is the QA rule's measure (qa.py uses the same noise floor; its 1.5 s `d` only hides shorter runs), so the flag `>= MAX_SILENCE_S` matches what render QA would fail.
- **Edge** = length of the silence run covering a pause, minus the pause. Median per text in the table; each value in `pauses`.
- **Bunching check:** flag "pauses bunched or missing" when two cuts share a spot or a cut lands before the one before it (this is what a `str.find` jump past tokens or the first-Result fallback would produce), or when the cut count differs from the paused sentences. A cut that lands early but still in order is not flagged; `at_s` next to each sentence lets the owner check that by ear.
- Texts with a question: clever-hans 2, face-on-mars 2, antikythera 1, blood-falls 1. sample-65s, linear-b and demo-data have none.
- wavs are deleted after measuring; only the six mp3s ship.
- `results.json` and `table.md` are rewritten after each variant, so a timeout still uploads what finished.

## Tried and abandoned
none.

## Known risks
- `pause_starts` mirrors `kokoro._splice`'s order. The self-check runs the real `_splice` on synthetic audio (including two cuts at one spot) and fails if the two disagree.
- The `_pause_cuts` wrap reaches a private function. Fine for a throwaway spike, and it is restored in a `finally`.
- Not run locally (no torch). Only the self-check and ruff ran here; the first real check is the runner.

## Next step
1. **Owner: push the spike** from the main checkout:
   ```
   git push -u origin spike/p3e-pauses
   ```
   Only `spike-pauses` triggers on this branch (ci.yml runs on push only for `main` and `scripts/**`).
2. **Owner: fetch the results:**
   ```
   gh run list --branch spike/p3e-pauses --limit 1
   gh run watch <run-id>
   gh run download <run-id> -n pause-variants -D out/spike-pauses
   ```
   The table is also on the run's summary page. `out/` is git-ignored.
3. **Owner, gate P1:** listen to `out/spike-pauses/{A,B,C}_sample-65s.mp3` and `{A,B,C}_clever-hans.mp3`. Check the `flags` column, and for a pause that sounds misplaced, find its `at_s` in `results.json`. To try other values, edit `VARIANTS` in the workflow on this branch, commit, push, repeat step 2.
4. **Architect, close-out:** record the pick and its numbers here, set Status to done, and if it is not B, plan a constants change (SPEECH_SENTENCE_PAUSE_S, SPEECH_QUESTION_PAUSE_S are locked).
5. **Cleanup** once this handoff is on main: `git push origin --delete spike/p3e-pauses` and `git branch -D spike/p3e-pauses`.

## Docs
none now. At close-out: the picked pair in `pipeline/constants.py` (if not B) and the Status line in CLAUDE.md.

## Evidence
- `python spike/pause_variants.py --self-check`: passed (includes the check against the real `kokoro._splice`).
- `ruff check spike/pause_variants.py`: all checks passed.
- Workflow YAML parses; actionlint is not installed locally, so it was not run.
- Text loading checked locally: 7 narrations, 155 to 181 words.
