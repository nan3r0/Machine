# Handoff: p3g-checks

## Goal
Implement `pipeline/visuals/toon/checks.py` to its locked docstrings: every rule a built toon video must meet, run on `scene.build`'s result and the captions.

## Status
partial, awaiting CI. All 27 locked tests pass locally, on top of p3g-scene's WIP head 55b7b8b. Committed, not pushed. The branch is stacked on task/p3g-scene, which is not merged.

## What changed (and why)
- `pipeline/visuals/toon/checks.py`: the stubs are replaced by the port of the spike's checks with the deltas in the module docstring. The docstring's "(contract; p3g-checks implements it)" note is gone; nothing else in the contract text changed.

## Decisions made
- Private helpers of scene.py are imported (`_overlaps`, `_pad`, `_centre_box`, `_in_safe_x`, `_is_year`, `_SHOWN_SCALE`), so the checks and `Scene.fits` share one copy of each rule.
- The line-against-box test stays vectorised Liang-Barsky, as in the spike, instead of `effects.inside` per segment: one drawing can hold thousands of edges. The bezier flattener and subpath boxes are private to checks.py; production had neither.
- Counter numbers in `check_overlays` are the over.ass events that are also in `Scene.counter_events` and are not the label. The spike picked any `\move` text in the scene.
- Messages that have no single scene (`check_events` "event outside" and "control character", the clip and caption safe-zone rules) name the time and event. `check_lines` called from `check_overlays` gets `where` "overlays", since it runs once over the whole build, and names the event time.

## Tried and abandoned
none

## Known risks
- The checks have only run on the two locked fixtures with dry timings and blob sprites. Real sprites and Kokoro timings come with p3g-wire.
- `test_golden.py` paint-demo still fails when run with `LOOM_TASK=p3g-scene` (scene 1 frame 139, cam cx 293.1 against 279.4). This is the known failure that belongs to p3g-scene and its open CONTRACT_CHANGE.md; this task changed neither.

- Calendars are kept clear of subjects, line cuts and THEORY but not of each other (`Scene._calendar_keep_out`, p3g-scene's). From reading the code, not from a run: two years spoken in one scene closer together than a calendar's flip plus hold could get the same box, and `check_calendars` would then fail the dry build with "calendar ... shows".

## Next step
Orchestrator: wait for p3g-scene's ruling and merge, merge main into this branch, and re-run `tests/visuals/toon/test_checks.py` with `LOOM_TASK=p3g-checks` before Gate 2: the camera, shown and overlay checks read `Scene.cams`, which the scene fix may change. Then open the PR for CI and Gate 2.

## Docs
- Owed at close-out (outside paths_allowed): workflow.md Phase 3g wave 10 row for p3g-checks (`tests/visuals/toon/test_checks.py`), CLAUDE.md Status (p3g-checks done), `.harness/status.yaml` done list.
- No other doc is made false by this diff.

## Evidence
- `LOOM_TASK=p3g-checks` pytest on `tests/visuals/toon/test_checks.py` (with the `tests` preload shim from lessons 2026-11-27): 27 passed, 0 skipped.
- Full light suite, same shim, `LOOM_TASK=p3g-checks`, `pytest tests .harness/tests`: 2928 passed, 364 skipped, 0 failed. test_golden.py is among the skips under this task id; run separately with `LOOM_TASK=p3g-scene`: 1 passed, 1 failed (the known paint-demo case).
- `ruff check pipeline/visuals/toon/checks.py`: clean. `mypy --strict pipeline/visuals/toon/`: no issues. `python tests/docs_check.py`: passed.
- Heavy tests not run locally. `--cov`, bandit, semgrep and the rest of `make check` left to CI.
