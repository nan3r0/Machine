# Handoff: p3g-wire

## Goal
Wave 11 of the toon port: `render_one` renders a script with a cast through `toon.render`, and Workflow A's key check also dry-builds each script whose sprites all key.

## Status
partial, awaiting CI. The code is complete and the locked tests pass locally. Committed, not pushed. The branch is stacked on task/p3g-scene, task/p3g-checks and task/p3g-compose-toon, none of them merged. Gate 2, the security review and visual QA of a real toon render are still to do.

## What changed (and why)
- `pipeline/visuals/toon/__init__.py`: `load_sprites`, `dry_timings`, `windows` and `render`, to their locked docstrings.
- `pipeline/visuals/toon/preflight.py`: `dry_flags`, called from `main` on the scripts with no key flag, its flags written after the key flags. Key flags and dry flags share one private `_flag` (flatten to one line, clip to REASON_MAX_CHARS).
- `pipeline/render_one.py`: branches on `script.cast` after voice and align. The old captions, router and compose steps moved unchanged into `_render_paintings`. QA and qa.json are shared by both paths.

## Decisions made
- `toon.render` reads the voice length with `compose._wav_seconds`, the helper `compose_toon` uses for its frame count, so the last window and the frame count come from one function and a bad wav raises ComposeError. It is private to compose.py, which is outside this task's paths; make it public there if Gate 2 prefers.

## Tried and abandoned
none

## Known risks
- **Render time has not been measured.** No real toon render has run. p3g-compose-toon measured 80 ms a frame for the layer alone on the owner's machine (about 169 s for sample-65s before encoding, blob sprites), and COMPOSE_TIMEOUT_S 600 covers the frames and the encode together, on a slower runner. `scene.build` and `checks.check` run before that, inside the 45 minute job limit of render.yml and daily_publish.yml. The first render.yml run on a cast script should be timed (compose step especially) before go-live.
- The dry build took roughly 10 to 15 s a script locally with blob sprites (test_acceptance: 25 s for both fixtures). The key-check job has a 15 minute limit; it has not run with the dry build on a runner or with painted sprites.
- `dry_flags` catches ToonError only, as contracted. Any other exception from one script (a pydantic error from `ToonScene.model_validate`, a bug in a check) ends `main` with a traceback: the key-check job goes red and no report is written for the whole batch, key flags included.
- From p3g-checks: two years spoken close together in one scene could get the same calendar box. That would now show up as a "rejected, dry build: calendar ..." flag, or as exit 2 at render time.
- A render-time toon failure leaves no record, so daily-publish would pick the same script again (p3g-contracts-render, Known risks; a go-live item). Real Kokoro timings differ from the dry 0.42 s a word, so a script can pass the dry build and fail at render.
- `render.yml`'s default script has no cast, so a default dispatch exercises the old path only. Visual QA needs a respecced script with painted cast sprites.

## Next step
1. Merge p3g-scene, p3g-checks and p3g-compose-toon (p3g-scene has an open CONTRACT_CHANGE.md, see their handoffs), then merge main into this branch.
2. Push, open a PR, confirm CI is green with `test_wire.py` and `test_render_one_toon.py` not skipped.
3. Gate 2, security review (render_one; the key-check code path decodes untrusted JPEGs), then visual QA of a timed render.yml run on a cast script with its sprites.

## Docs
- Applied here: this handoff and the module docstrings of the three files.
- Owed at close-out (outside paths_allowed):
  - architecture.md section 1b: render_one sends a script with a cast to `toon.render`, the rest keep the old path until p3g-retire; the key-check job also dry-builds each script with clean sprites.
  - workflow.md: wave 11 row for p3g-wire (tests/visuals/toon/test_wire.py, tests/test_render_one_toon.py).
  - docs/runbook.md: a "rejected, dry build: ..." flag in the scripts PR, under "## Sprite keys", means the script's toon spec cannot be built or fails a render check; respec it.
  - docs/threat-model.md (p3g-cso): render_one now decodes cast JPEGs in the render job.
  - CLAUDE.md Status and `.harness/status.yaml`: p3g-wire, after merge.

## Evidence
- Before the code: the two locked files, 15 failed, 1 passed.
- After, `LOOM_TASK=p3g-wire` with the `tests` preload shim (lessons 2026-11-27): test_wire.py, test_render_one_toon.py, test_render_one.py and test_preflight.py: 40 passed, 1 skipped (heavy, CI only).
- Full light suite, same shim, `pytest tests .harness/tests`: 3005 passed, 287 skipped, 0 failed (before two docstring re-wraps; the four files above re-checked with the same code).
- `ruff check` on the three files by path: clean. `mypy --strict pipeline/`: no issues in 46 files. `python tests/docs_check.py`: passed.
- Heavy tests not run locally. `--cov`, bandit, semgrep and the rest of `make check` left to CI.
