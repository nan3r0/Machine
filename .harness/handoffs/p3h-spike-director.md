# Handoff: p3h-spike-director (implementer)

## Goal
Wave 1 spike: split narration into beats, dry-run a Gemini director that picks one of the 11 shots per
beat, and probe a Gemini critic on the committed shots and act stills. Dispatch-only workflow, spike
code only, never `pipeline/`.

## Status
Partial, awaiting dispatch. The smoke test passes (4 of 4) and ruff is clean. There is no Gemini key
locally, so director and critic ran only against fakes. Not pushed. The owner dispatches
`spike_director.yml` (not on a Wednesday or Saturday UTC); then the run id and results go in below.

## What changed (and why)
- `spike/director/beats.py`: `BEAT_MIN_S = 2.0` (about five words at `TOON_DRY_WORD_S`) and `split`,
  whole sentences of `validate.sentence_pauses` merged while short. A short tail stays its own beat.
- `spike/director/director.py`: `SHOTS` table (11 kinds, what each shows, params it needs),
  `SHOT_KINDS`, flat `SCHEMA`, `build_prompt`, `check` (kind, beat index, required params, cast ids,
  no kind twice in a row; returns every problem), `direct` (one retry with the first reason, sent with
  `gemini.generate_json` on `CHECKER_MODEL`). The act libraries (outfits, stages, poses, expressions)
  are copied as literals, because importing `spike.act` would need numpy in the probe job for nothing.
- `spike/director/critic.py`: loads both `frames.json` folders, JPEG magic and 200 kB cap, no decode.
  One request with all 9 frames plus a swapped pair (frame 0 and 1 again with each other's sentence,
  which the critic must fail). Built by hand and sent with `gemini._send_with_one_retry` and
  `_parse_answer`. Reasons are capped at 160 characters.
- `spike/director/__main__.py`: runs director then critic, collects gemini's per-attempt log lines
  (status, time, size, tokens), writes `out/spike-director/report.json`. The log gets counts, attempt
  lines and one-line excerpts of 200 characters only. Worst case is 4 (director) + 2 (critic) = 6 requests.
- `.github/workflows/spike_director.yml`: dispatch only, `contents: read`, job `probe`, 15 minute
  timeout, hashed install, the key in the one run step's `env:`, pinned actions, report uploaded.

## Decisions made
- One critic request, not two: the swapped pair rides in the same request, so the 6 request cap holds.
- The prop param of `act` is left out of the schema (no closed prop list exists in the spike yet).
- `setting` and `tints` of the plan's `ShotPlan` are not asked of the director: nothing in the spike uses them.
- Ran the local tests through a runner that fakes the `tests` package, because this machine has a
  third-party `tests` package in site-packages that shadows the repo's (CI is not affected).

## Tried and abandoned
- Reading Google's current Interactions API docs for the image part shape: the fetch was blocked in
  this session. The shape in `critic._image_part` (`{"type": "image", "data": base64, "mime_type":
  "image/jpeg"}` inside a list `input`) is from memory and unverified. If the probe returns HTTP 400,
  check the docs and fix that one function. The task asked for the docs, not memory, so this is open.

## Known risks
- Image part shape unverified (above). A 400 wastes at most 2 of the 6 requests.
- The checker model may not take images, or its daily limit may not fit; the report records status codes.
- Beats on the 8 queued scripts: 122 beats, 3 start with a lowercase word (antikythera-mechanism 2,
  linear-b 1), from the pause rule splitting at ellipses. 2.5% of beats; the plan's ellipsis rule would
  avoid them, but the voice's pauses would then disagree with the beats. For p3h-contracts to settle.
- Model text is untrusted; it only reaches the artifact, never the log.

## Next step
Owner dispatches `spike_director` and downloads the `spike-director` artifact; fill in the results
below, then re-handoff as done. Security review applies (`.github/workflows/**`).

## Docs
- docs/threat-model.md: new key holder `spike_director.yml` `probe` (p3h-cso refresh, already owed).
- CLAUDE.md Status and the orchestrator State: wave 1 director spike built, awaiting dispatch (close-out).
- Plan (`p3h-plan.md`, Beats): record the lowercase-start count and that ellipses split beats per the pause rule.

## Evidence
- `tests/spike/test_spike_director.py`: 4 passed. `pytest -k workflow`: 107 passed. `ruff check` and
  `ruff format --check spike/director`: clean. `python tests/docs_check.py`: passed.
- Fake run of `python -m spike.director`: a first answer with a bad cast id was rejected and retried
  (3 requests in all), the critic request held 11 images and the key never appeared in its body.
- Dispatch results: pending (run id, statuses, token counts, 429 excerpt, critic verdicts).
