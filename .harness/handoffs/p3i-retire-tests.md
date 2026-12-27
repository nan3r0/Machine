# Handoff: p3i-retire-tests (Architect)

## Goal
Clear the locked tests of the old renderers so p3i-retire-flat and p3i-retire-painted can delete their code, write
the contracts `board/frames.py` (frame pool) and the `board.render` stub, and keep every test of what stays.

## Status
partial. Step 1 only: the list below waits for the owner's yes. No test is deleted or edited yet.

## The list for approval

Rule for every row: the edit must pass on today's code and after the deleting task. A test that can only pass
after a deletion goes in a new file listed under that task's `tests:`, so it skips until then (conftest).
Exact splits inside a file are confirmed in a scratch copy with the code deleted, before the real edit.

### A. Delete whole files (their subject is deleted)

With p3i-retire-flat (shot library, toon scenes, spikes):
- `tests/spike/test_spike_act.py`, `test_spike_director.py`, `test_spike_shots.py`
- `tests/visuals/shots/`: `test_act.py`, `test_look.py`, `test_moving.py`, `test_polish.py`, `test_posed.py`,
  `test_preview_fixes.py`, `test_render_qa.py`, and `test_render.py` after its pool tests move (C1)
- `tests/visuals/toon/`: `test_checks.py`, `test_effects.py`, `test_golden.py`, `test_layer.py`, `test_layout.py`,
  `test_scene.py`
- `tests/test_render_one_shots.py`, `tests/test_render_one_toon.py` (shots and toon routing in render_one)

With p3i-retire-painted (paintings, diagrams, respec):
- `tests/visuals/`: `test_router.py`, `test_router_diagram.py`, `test_router_diagram_clear.py`, `test_reveal_tail.py`,
  `test_sets.py`, `test_push_in.py`, `test_overlays.py`, `test_diagram.py`, `test_diagram_scenes.py`
- `tests/render/`: `test_compose.py`, `test_compose_layers.py`, `test_compose_motion.py`, `test_compose_stills.py`,
  `test_compose_overrun.py`, `test_ripples_edge.py`, `test_diagram_render.py`
- `tests/script/`: `test_respec.py`, `test_respec_guard.py`, `test_spec_writer.py`, `test_spec_rules.py`,
  `test_statement_check.py`, `test_batch_visuals.py`, `test_batch_diagram.py`, `test_validate_diagram.py`,
  `test_validate_visuals.py`
- `tests/test_render_one_visuals.py` (painted routing in render_one)

### B. Change in place (keep what stays, drop what goes)

- `tests/visuals/toon/test_wire.py`: keep `load_sprites` and `dry_timings` tests; drop the window checks, the toon
  `render` tests and the `dry_flags` tests.
- `tests/visuals/toon/test_preflight.py`: the fixture that replaces `dry_flags` passes `raising=False`, so it holds
  before and after `dry_flags` goes. The `key_flags` and `main` tests stay.
- `tests/visuals/toon/toon_kit.py` (trim): `dry` builds timings with `toon.dry_timings` instead of `scene.word_ranges`;
  `build_of` and `built` go with the scene module.
- `tests/visuals/shots/kit.py` (trim): drop helpers no surviving test uses. `script`, `FIXTURE`, `blob` stay (director,
  beats, schema, shots job, repaint and writer tests use them).
- `tests/script/test_writer_slim.py`: drop `test_the_dry_build_skips_a_script_with_no_spec` (`dry_flags` goes).
- `tests/script/test_generate_toon.py`: drop the `write_spec` and `_keep_cues` tests; the cast tests stay.
- `tests/script/test_batch_toon.py`: drop the spec-check and spec-line tests; the cast tests stay.
- `tests/script/test_validate_toon.py`: drop the ToonScene data rules; the cast rules stay. Every approved script
  still parses and passes (already checked by the queue tests).
- `tests/visuals/test_ass_kit.py`: drop `test_shape_event` (`shape_event` goes).
- `tests/render/test_compose_exact.py` and `tests/render/test_render_constants.py`: keep the tests of what
  `compose_toon` shares (loudnorm parsing, filter-path escaping, `_run_ffmpeg` timeout and error tail, the
  constants); drop the ones that call `compose()` or `build_ffmpeg_args`. Any shared rule only `compose()` tests
  today is ported to call `compose_toon`.
- `tests/test_render_one_files.py`: drop the captions and compose tests of the painted path (C2 replaces them).

### C. Move (new home, skipped until the deleting task)

1. Frame pool, new file `tests/visuals/board/test_frames.py` (already listed under p3i-retire-flat): the `jpeg`
   tests (burned-in text, busy frame, argument list, lower quality retry, no retry after a failed FFmpeg), the
   pool tests (same frames as one at a time and off the result pipe, failed frame names its beat and leaves
   nothing, dead worker, pool broken before submit, long error), the `compose_toon` timeout test and the render
   jobs' frame budget. They call `board.frames` with a picklable frame function instead of shot drawers.
2. render_one wiring, new file `tests/test_render_one_board.py`, added to p3i-retire-flat's `tests:`: the voice,
   align and QA tests of `test_render_one.py` and `test_render_one_files.py` (order of steps, script text and
   paths, default cache folder, QA failure exit 1, invalid or missing or non-UTF-8 script exit 2 before any step,
   voice failure stops the run, render failure exit 2, nested and reused out folder, committed fonts) with a fake
   `board.render`. Their old copies leave `test_render_one.py` in the same edit.
3. R6.2 heavy end-to-end render (`test_render_one.py::test_acceptance`), new file
   `tests/test_render_one_e2e.py`, added to p3i-render's `tests:`. It cannot pass while `board.render` raises.
   `test_golden_frames_span_every_video_that_passes_qa` stays where it is.

### D. Unchanged on purpose
- `tests/render/test_captions_ass.py`, `test_captions_exact.py`, `test_captions_toon.py`: I recommend keeping
  `build_ass`. It is 25 lines, and the toon caption tests use it as the reference style; dropping it means
  rewriting three test files for no gain. If you want it gone, say so and those tests change too.
- Weekly tests (`test_weekly_shots.py`, `weekly_fake_python.py`, `test_weekly_modes.py`): already handled by
  p3i-weekly-text; p3i-workflow-tests rewrites them.
- `tests/workflow_rules.py` entry for `spike_director.yml`: goes with p3i-scene-contracts, as planned.
- Schema, constants, critic, director, shots job, repaint, sprites, globe, key fill tests: their code stays.

### Coverage that falls out
Between this merge and the deleting task, code still alive loses its tests: the frame pool and `jpeg` (until
p3i-retire-flat moves them), the shot and toon renderers, and `compose()` with the painted graph, routing,
diagrams, overlays and respec (until p3i-retire-painted). No minimum applies; nothing that stays loses tests.

### Also in the real edit
- Contracts: `pipeline/visuals/board/frames.py` (signatures from `shots/__init__.py`, frame function as argument)
  and a `render` stub in `pipeline/visuals/board/__init__.py` with `shots.render`'s signature, raising until
  p3i-render.
- `.harness/locks.yaml` loses the deleted paths and gains the new files; the two YAML `tests:` lists above.
- `workflow.md` criterion map rows that name deleted tests.

## What changed (and why)
Only this handoff.

## Decisions made
- Old copies are deleted here, not left for the implementers: they cannot edit locked tests.
- Recommend keeping `build_ass` (D).

## Tried and abandoned
none

## Known risks
- The pool and wiring tests skip between this merge and p3i-retire-flat; a regression there would not show.
- R6.2 has no running test until p3i-render.

## Next step
Owner approves or edits the list; then a session makes the edits, runs the suite before and in a scratch copy
after the deletions, and hands off.

## Docs
workflow.md criterion map (in the real edit). CLAUDE.md status at close-out.

## Evidence
Read-only survey: grep of imports and test names under `tests/`. No tests run.
