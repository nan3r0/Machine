# Handoff: p3i-retire-flat

## Goal
Move the frame pool and critic JPEG to `board/frames.py`, send every script through `board.render`, and retire
the flat shot library, the toon scenes and the spikes.

## Status
done. The orchestrator deleted the listed files. After the deletion: 2552 passed, 345 skipped, ruff and mypy --strict (53 files), scope and docs checks clean. Gate 2 and security review approved. The evidence below was taken before the deletion.

## Files to delete
pipeline/visuals/shots/__main__.py
pipeline/visuals/shots/act.py
pipeline/visuals/shots/act_figure.py
pipeline/visuals/shots/act_stage.py
pipeline/visuals/shots/look.py
pipeline/visuals/shots/moving.py
pipeline/visuals/shots/posed.py
pipeline/visuals/toon/layout.py
pipeline/visuals/toon/scene.py
pipeline/visuals/toon/effects.py
pipeline/visuals/toon/layer.py
pipeline/visuals/toon/checks.py
.github/workflows/spike_director.yml
spike/ (the whole folder: act/, director/, shots/ and their `frames` subfolders; nothing else is in it)

## What changed (and why)
- `pipeline/visuals/board/frames.py`: `frames(draw, n)`, `jpeg` and their helpers, ported from
  `shots/__init__.py` with the frame function sent once to every worker. Errors name "frame <i> at <t> s".
- `pipeline/visuals/shots/__init__.py`: docstring only (DRAWERS, TEXTERS, windows, frame_at, critic CLI and the
  old pool are gone). `draw.py` and `types.py` stay.
- `pipeline/visuals/toon/__init__.py`: keeps `load_sprites` and `dry_timings`; `render` and `windows` are gone.
- `pipeline/visuals/toon/preflight.py`: `dry_flags` and its call in `main` are gone; `key_flags`,
  `failing_sprites` and `--list` stay. The report is now the key flags only.
- `pipeline/render_one.py`: every script goes to `board.render`; the painted path (`_render_paintings`) is gone
  from it, so `router` and `compose.compose` have no caller left (p3i-retire-painted deletes them).

## Decisions made
- The frame pool error no longer names a beat (the pool knows only frames), as `test_frames.py` expects.
- `render_one` still takes the script with or without `shots`/`cast`; p3i-scene-contracts changes that.

## Tried and abandoned
none

## Known risks
- Until `p3i-render` merges, `board.render` raises NotImplementedError, so `render_one` exits 2 for every script
  and `render.yml` / `daily_publish.yml` cannot produce a video (owner decision 2026-12-26).
- mypy fails on `shots/__main__.py` until it is deleted (`main` no longer exists). Everything else is clean.
- `tests/workflow_rules.py` keeps its `spike_director.yml` allowlist entry (p3i-scene-contracts removes it).
- The heavy `jpeg` tests and the Linux pool hang test run only in CI.

## Next step
Orchestrator deletes the files above, runs `pytest`, `ruff check .`, `mypy --strict pipeline/`, pushes for CI,
then Gate 2 and the security review (workflow, compose). After that p3i-retire-painted.

## Docs
- CLAUDE.md Status: p3i-retire-flat merged; `render_one` sends every script to `board.render`; the old shot and
  toon renderers are gone (they stay in git at 6a1d63d).
- workflow.md: status row for p3i-retire-flat; criterion rows R19/R20 that named `shots.render`, `toon.render`,
  `layer`, `scene` and the spikes now point at `board.frames` and `board.render`.
- architecture.md: layers and flows that name `visuals/shots` drawers, `toon.render` or `spike/` (section 7 weak
  points too). docs/threat-model.md: `spike_director.yml` held a Gemini key and is deleted; the key holder list
  loses it (CSO at p3i-cso).
- `.harness/status.yaml` and the criterion map are close-out work.

## Evidence
- `LOOM_TASK=p3i-retire-flat pytest -q`: 2552 passed, 345 skipped (before deletion; includes
  `tests/visuals/board/test_frames.py` and `tests/test_render_one_board.py`: 32 passed, 2 heavy skipped).
- `ruff check .` clean. `mypy --strict pipeline/`: one error, `shots/__main__.py` (to be deleted).
