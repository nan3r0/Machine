# p3e-pause-gap

## Goal
Cap the silence at each sentence end at `GAP_CAP_S`, counting the near-silence Kokoro already left there, including a Result's quiet tail plus the next Result's quiet head (plan `.harness/handoffs/p3e-pauses-plan.md`, "Revision 2026-12-07 (P1)").

## Status
partial, awaiting CI. Light tests, ruff, mypy and the docs check pass locally. The heavy tests (`test_real_voice_pauses_after_a_question`, `test_real_voice_fits_the_length_model_and_the_silence_limit` on the seven measured texts) skip locally and run only in CI.

## What changed (and why)
- `pipeline/voice/kokoro.py`:
  - `_write_speech` joins all Results' audio once. Cuts and the gap measure both work on that joined audio, so a gap across a Result boundary is one run with no special case (the lazy route in the task notes).
  - `_pause_cuts` returns `(position in joined audio, pause samples)` and no longer returns `(Result, position, zeros)`. It adds the Result's start offset.
  - New `_capped(audio, cuts)` finds the loud samples (`abs >= 10 ** (SILENCE_NOISE_DB / 20)`) once. For each cut it binary-searches the nearest loud sample on each side, counts the quiet run between them as `existing`, and sets the inserted zeros to `max(0, min(pause, round(GAP_CAP_S * rate) - existing))`. Every measurement uses Kokoro's audio, before any zeros go in.
  - `_splice(audio, cuts)` now splices the single joined array.
  - The `synthesize()` docstring now says the gap is capped.

## Decisions made
- Quiet-run bounds come from `np.flatnonzero` plus `searchsorted`, not from walking samples. Each cut costs O(log n), and the code stays short.
- `validate.py` is unchanged, per the plan: `predicted_seconds` still counts every pause in full.

## Tried and abandoned
none

## Known risks
- The real-voice length and silence numbers are checked only by the heavy CI tests. If one fails on a number alone, the task says to write CONTRACT_CHANGE.md with the measured seconds.
- Several cuts at the same position (sentence ends no token reaches, all placed at 0) are each measured on Kokoro's audio, so their zeros add up past the cap. This is unchanged in kind from before and only happens when token matching fails.

## Next step
Owner pushes `task/p3e-pause-gap` and opens a (draft) PR so CI runs the heavy voice tests. If they are green, set status to done.

## Docs
- `pipeline/voice/kokoro.py` `synthesize()` docstring: edited here.
- PLAN.md section 4, spec.md (Predicted length) and PRD.md (2026-12-07) already describe the cap as built, so they need no change.
- At close-out, once CI is green and the task merges: the CLAUDE.md Status line "then implementer task p3e-pause-gap" becomes done (outside paths_allowed, so it is not edited here).

## Evidence
- `pytest -q --tb=short tests/voice`: 58 passed, 14 skipped (heavy).
- `tests/voice/test_kokoro_pauses.py`: 16 passed (including both `test_kokoro_gap_across_results_counts_toward_the_cap` cases, all three `..._inside_a_result_...` cases and `test_a_gap_above_the_silence_floor_is_not_counted`), 8 heavy skipped.
- Full `pytest -q --tb=short` (LOOM_TASK=p3e-pause-gap): 2396 passed, 129 skipped.
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 35 files. `python tests/docs_check.py`: passed.
