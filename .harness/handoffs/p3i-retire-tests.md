# Handoff: p3i-retire-tests (Architect)

## Goal
Clear the locked tests of the old renderers so p3i-retire-flat and p3i-retire-painted can delete their code, write
the contracts `board/frames.py` (frame pool) and the `board.render` stub, and keep every test of what stays.

## Status
partial. **Owner approved the list on 2026-12-27, keeping `build_ass` (section D).** Next session makes the
edits; no test is deleted or edited yet. The list comes
from reading imports, test names and the shared helpers; it has not yet been confirmed in a scratch copy with
the code deleted. That run is the first thing the edit step does, and any surprise comes back to the owner.

## The list for approval

Rule for every row: the edit passes on today's code and after the deleting task. A test that can only pass after
a deletion goes in a new file listed under that task's `tests:`, so it skips until then (conftest). A test that
passes on both sides stays in a file that always runs.

### A. Delete whole files (their subject is deleted)

With p3i-retire-flat (shot library, toon scenes, spikes):
- `tests/spike/test_spike_act.py`, `test_spike_director.py`, `test_spike_shots.py`
- `tests/visuals/shots/`: `test_act.py`, `test_moving.py`, `test_posed.py`, `test_preview_fixes.py`,
  `test_render_qa.py`; and after their surviving tests move (C1, C4, C5): `test_look.py`, `test_polish.py`,
  `test_render.py`
- `tests/visuals/toon/`: `test_checks.py`, `test_effects.py`, `test_golden.py`, `test_layer.py`, `test_layout.py`,
  `test_scene.py`, and the fixture folder `tests/fixtures/toon/golden/` (only `test_golden.py` reads it)
- `tests/test_render_one_shots.py`, `tests/test_render_one_toon.py` (shots and toon routing in render_one)

With p3i-retire-painted (paintings, diagrams, respec):
- `tests/visuals/`: `test_router.py`, `test_router_diagram.py`, `test_router_diagram_clear.py`, `test_reveal_tail.py`,
  `test_sets.py`, `test_push_in.py`, `test_overlays.py`, `test_diagram.py`, `test_diagram_scenes.py`
- `tests/render/`: `test_compose.py` (after C6), `test_compose_layers.py`, `test_compose_motion.py`,
  `test_compose_stills.py`, `test_ripples_edge.py`, `test_diagram_render.py`, and `stills_kit.py` (only these use it)
- `tests/script/`: `test_respec.py`, `test_respec_guard.py`, `test_spec_writer.py`, `test_statement_check.py`,
  `test_batch_diagram.py`, `test_validate_diagram.py`, `test_validate_visuals.py`, and `test_batch_visuals.py`
  after `scene_block` moves (B)
- `tests/test_render_one_visuals.py` (painted routing in render_one)

### B. Change in place (keep what stays, drop what goes)

Toon and shots helpers:
- `tests/visuals/toon/test_wire.py`: keep the `load_sprites` and `dry_timings` tests (the timing half of
  `test_dry_timings_and_windows_match_the_kit`); drop the window checks, the toon `render` tests and the
  `dry_flags` tests.
- `tests/visuals/toon/toon_kit.py` (trim): `dry` keeps its own timing sum and drops only the windows (the one use
  of `scene.word_ranges`), so `test_wire` still compares `dry_timings` with an independent count. `build_of`
  and `built` go with the scene module.
- `tests/visuals/toon/test_preflight.py`: the fixture that replaces `dry_flags` passes `raising=False`, so it holds
  before and after `dry_flags` goes. The `key_flags` and `main` tests stay.
- `tests/visuals/shots/kit.py` (trim): drop helpers no surviving test uses. `script`, `FIXTURE`, `blob` stay
  (director, beats, schema, shots job, repaint and writer tests use them).

Script tests (the cast rules stay; the plan's "place and count checks" that stay are the shot checks in
`validate.shot_problems`, not the ToonScene ones):
- `tests/script/test_validate_toon.py`: keep the cast tests (cast size, id length, prompt cap and text checks, an
  unused cast member is allowed) and the helpers other files import (`PAINT_DEMO`, `ROOT`, `SAMPLE`, `raw`,
  `problems`); drop the ToonScene tests (scene data, members, cues, hook and loop-line words, places, counters,
  labels, beats and grid caps).
- `tests/script/test_spec_rules.py`: keep the cast tests (a member needs a kind, a character is never the
  accent, an object may be); drop the scene spec tests (beat order, camera, counters, labels, theory beats,
  gen-check faults). `tests/fixtures/toon/blood-falls-t8.json` goes if nothing is left that reads it.
- `tests/script/test_generate_toon.py`: drop the `write_spec` and `_keep_cues` tests; keep the cast tests and the
  helpers `test_writer_retry.py` and `test_writer_slim.py` import (`rules`, `sentences`, `spec_rules`,
  `toon_answer`, `write`).
- `tests/script/test_batch_toon.py`: drop the spec-check and spec-line tests; keep the cast tests and the
  helpers `test_writer_slim.py` imports (`CAST`, `run_one`, `slug`, `toon`). `scene_block` moves here from
  `test_batch_visuals.py`.
- `tests/script/test_writer_slim.py`: drop `test_the_dry_build_skips_a_script_with_no_spec` (`dry_flags` goes).

Render tests (shared helpers of `compose()` and `compose_toon` stay: `subtitles_filter_value`, `build_measure_args`,
`parse_loudnorm_json`, `_wav_seconds`, `_run_ffmpeg`):
- `tests/render/test_compose_exact.py`: keep the loudnorm parsing and filter-path escaping tests; drop
  `build_ffmpeg_args` and the tests that call `compose()`. The ones that check `_run_ffmpeg` (log truncated first,
  stderr tail, FFmpeg that cannot start) are rewritten to go through `compose_toon`.
- `tests/render/test_render_constants.py`: keep the constants and QA tests; the timeout and error-tail tests go
  through `compose_toon` instead of `compose()`.
- `tests/render/test_compose_overrun.py`: drop the two solid-background tests; keep `PASS1_LOG` and `frame_cap`
  (`test_compose_toon.py` imports them) and point the unreadable-voice test at `compose_toon`.
- `tests/visuals/test_ass_kit.py`: drop `test_shape_event` (`shape_event` goes).

render_one tests:
- `tests/test_render_one.py`: keep here, always running, the tests that never reach the renderer (invalid,
  missing and non-UTF-8 script exit 2 before any step, voice failure stops the run, golden frame times). The
  fixture patches `compose.compose` with `raising=False` and also fakes `board.render`, so it holds on both
  sides. The rest moves (C2, C3).
- `tests/test_render_one_files.py`: its tests move to C2; the file goes.

### C. Move

1. Frame pool, new file `tests/visuals/board/test_frames.py` (already under p3i-retire-flat, skips until then):
   the five cases the task names, all rewritten to call `board.frames` with a picklable frame function:
   order (pooled frames equal the one-at-a-time frames and stay off the result pipe), hang (every pool test
   runs in a thread with a 90 s limit; the PIPE_BUF case), dead worker (and a pool broken before a submit),
   disk (no frame files left behind after success or a failed frame), long error (`test_polish.py`: cut before
   the result pipe). Also the `jpeg` tests (burned-in text, busy frame, argument list, lower quality retry, no
   retry after a failed FFmpeg).
2. render_one wiring, new file `tests/test_render_one_board.py`, added to p3i-retire-flat's `tests:`: order of
   steps, script text and paths, default cache folder, QA failure exit 1 (R6.3), render failure exit 2, the
   returned report, nested and reused out folder, committed fonts, all with a fake `board.render`.
3. R6.2 heavy end-to-end render (`test_render_one.py::test_acceptance`), new file `tests/test_render_one_e2e.py`,
   added to p3i-render's `tests:`. It cannot pass while `board.render` raises.
4. `test_look.py` rasterizer tests (disc, stroke/polygon/outline, clipping at the frame edge), new file
   `tests/visuals/shots/test_draw.py`, always running: `draw.py` stays.
5. `test_polish.py::test_decode_reads_one_frame_no_bigger_than_the_header_says` to
   `tests/visuals/toon/test_sprites.py`: `sprites.decode` stays.
6. Always running, into `tests/render/test_compose_toon.py`: `test_compose_toon_takes_a_timeout` and
   `test_render_jobs_have_the_shot_budget` (from `shots/test_render.py`), and the two subtitle path tests of
   `test_compose.py` (Windows and Linux) rewritten on `subtitles_filter_value`.

### D. Unchanged on purpose
- `tests/render/test_captions_ass.py`, `test_captions_exact.py`, `test_captions_toon.py`: I recommend keeping
  `build_ass`. It is 25 lines and the toon caption tests use it as the reference style; dropping it means
  rewriting three test files for no gain. **Owner's choice.**
- Stays as is: `test_render_one_validate.py`, `tests/visuals/test_sets_art.py` (art.py stays until
  p3i-scene-contracts), `tests/visuals/ass_parse.py` (`test_ass_kit.py` uses it), `tests/visuals/font_widths.py`
  (`test_render_constants_diagram.py` uses it), the schema and constants tests, critic, director, beats, shots
  job, repaint, paint, sprites, globe, key fill.
- Weekly tests (`test_weekly_shots.py`, `weekly_fake_python.py`, `test_weekly_modes.py`): handled by
  p3i-weekly-text; p3i-workflow-tests rewrites them.
- `tests/workflow_rules.py` entry for `spike_director.yml`: an allowlist entry for a file that is gone fails
  nothing (no test asserts the file exists), so it can wait for p3i-scene-contracts as planned.
- Approved scripts still parse and pass: `tests/test_queue_scripts.py` runs `validate.problems` on every file in
  the queue.

### Coverage that falls out
Between this merge and the deleting task, code still alive loses its tests: the frame pool and `jpeg` (until
p3i-retire-flat moves them), the shot and toon renderers, and `compose()` with the painted graph, routing,
diagrams, overlays and respec (until p3i-retire-painted). No minimum applies; nothing that stays loses tests.

### Criterion map rows in workflow.md that change
R5.1 to R5.3 (to `test_compose_toon.py::test_acceptance`), R6.2 (C3), R6.3 (C2), R19.1 to R19.3, R20.1 to R20.5,
R21.1 to R21.3, R19d.1 to R19d.3, R21d.2 and R21d.3, R20d.1 to R20d.4, R23.2, R23.4, R23.5, and the Phase 3g
rows near line 481 to 494 that name the spec, scene, golden, checks, layer, wire and toon render_one tests.
Rows with nothing left say so, as R21.1 does today.

### Also in the real edit
- Contracts: `pipeline/visuals/board/frames.py` (signatures from `shots/__init__.py`, frame function as argument)
  and a `render` stub in `pipeline/visuals/board/__init__.py` with `shots.render`'s signature, raising until
  p3i-render.
- `.harness/locks.yaml` loses the deleted paths and gains the new files; the two YAML `tests:` lists (C2 under
  p3i-retire-flat, C3 under p3i-render).

## What changed (and why)
Only this handoff.

## Decisions made
- Old copies are deleted here, not left for the implementers: they cannot edit locked tests.
- Tests that pass on both sides stay in always-running files; only the board-path tests skip.
- Recommend keeping `build_ass` (D).

## Tried and abandoned
none

## Known risks
- The frame pool, `jpeg` and render_one routing tests skip between this merge and p3i-retire-flat.
- R6.2 has no running test until p3i-render.

## Next step
Approved. A fresh session confirms the list in a scratch copy, makes the edits, runs the suite
on today's code and on the scratch copy, and hands off.

## Docs
workflow.md criterion map (rows above, in the real edit). CLAUDE.md status at close-out.

## Evidence
Read-only survey: grep of imports, cross-test imports, test names and fixture paths under `tests/`; read of
`compose_toon`, `build_toon_args`, the pool tests and the workflow allowlist. No tests run.
