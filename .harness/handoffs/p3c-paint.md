# p3c-paint handoff

## Goal
Implement pipeline/visuals/paint.py: one Flux call per scene `image` prompt, stop on quota, flags for missing paintings, and the CLI.

## Status
partial. Code done, lint and mypy clean. 7 of 9 locked tests cannot pass because of a bug in the locked helper (see CONTRACT_CHANGE.md). Needs the test fix, then a re-run.

## What changed (and why)
- pipeline/visuals/paint.py: `paint_batch` walks scripts and scenes in order. It calls `flux_cf.generate_image` through the module. It writes images_dir/<id>/<scene 1-based>.jpg only after the call returned (flux_cf checks the image). It stops at FLUX_MAX_IMAGES_PER_BATCH calls and at FluxQuotaError, and flags every later prompt (the quota prompt too). Another FluxError skips and flags that one image. `main` reads SCRIPTS_DIR/*.json, paints, writes REPORT_MD as `- <id> scene <n>: <reason>` lines. It returns 2 on a wrong argument count, a missing folder or a bad script.

## Decisions made
- Flag reason holds the FluxError message (HTTP status and 200-char excerpt, token-free by flux_cf contract). No image bytes anywhere.
- An empty report file is written when there are no flags.
- Report line shows the 0-based `Flag.scene`, same as batch.py flags.

## Tried and abandoned
- none

## Known risks
- Locked test helper `script()` fails on strict date validation (CONTRACT_CHANGE.md). With a one-line fix in a throwaway copy, all 9 tests pass.
- A script id is used as a folder name; Script validation is trusted to make it a safe slug.

## Next step
Owner or architect fixes the locked helper, then re-run tests/visuals/test_paint.py. No heavy tests here.

## Docs
none

## Evidence
- `ruff check pipeline/visuals/paint.py`: clean. `mypy --strict pipeline/visuals/paint.py`: clean.
- Locked file as is: 2 passed, 7 failed (all in the helper, ValidationError on publish_after).
- Throwaway copy with the helper fixed: 9 passed.
