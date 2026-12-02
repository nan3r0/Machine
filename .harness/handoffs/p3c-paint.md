# p3c-paint handoff

## Goal
Implement pipeline/visuals/paint.py: one Flux call per scene `image` prompt, stop on quota, flags for missing paintings, and the CLI.

## Status
done. 9/9 locked tests pass, ruff and mypy --strict clean. Gate 2 round 1 findings fixed.

## What changed (and why)
- pipeline/visuals/paint.py: `paint_batch` walks scripts and scenes in order. It calls `flux_cf.generate_image` through the module and writes images_dir/<id>/<scene 1-based>.jpg only after the call returned (flux_cf checks the image). It stops at FLUX_MAX_IMAGES_PER_BATCH calls and at FluxQuotaError, and flags every later prompt (the quota prompt too). Another FluxError skips and flags that one image. `main` reads SCRIPTS_DIR/*.json, paints, and writes REPORT_MD. It returns 2 on a wrong argument count, a missing folder or a bad script.
- Round 1 fixes: (1) `main` creates the report's parent folder before writing, so a fresh checkout without `out/paint` does not fail after the quota is spent. (2) Each report line is `- <id>, scene <n>: ` plus the reason as an inline code span: whitespace collapsed, clipped to REASON_MAX_CHARS, backtick run longer than any inside, padded. batch.py's `_code` is outside paths_allowed, so the rule is applied locally in `_flag_line`. (3) The scene shown is 1-based (`Flag.scene + 1`), like the file names and batch.py. No locked test contradicted it.

## Decisions made
- Flag reason holds the FluxError message (status and 200-char excerpt, token-free by flux_cf contract). No image bytes anywhere.
- An empty report file is written when there are no flags.
- `Flag.scene` stays 0-based, as in batch.py; only the report line adds 1.
- No stderr line for a quota or cap stop (review note, optional); the flags carry it.

## Tried and abandoned
- none

## Known risks
- A script id is used as a folder name; Script validation is trusted to make it a safe slug.
- `_flag_line` duplicates batch.py's code-span rule (different file, outside paths_allowed). A shared helper is a later cleanup.
- The three round 1 fixes have no regression test, because test_paint.py is locked. Architect task needed, cases: report in a missing parent folder; a multi-line reason with markdown, backticks and an @name; scene numbering in the report (1-based).

## Next step
Gate 2 round 2, then merge. Architect adds the three regression tests above.

## Docs
none

## Evidence
- `ruff check pipeline/visuals/paint.py`: clean. `mypy --strict pipeline/visuals/paint.py`: clean.
- `pytest tests/visuals/test_paint.py` (tests package preloaded, LOOM_TASK set): 9 passed.
