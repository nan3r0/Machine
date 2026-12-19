# Handoff: p3h-contracts (Architect, Phase 3h wave 2)

## Goal
Encode the owner's G1 decisions (2026-12-19) as contracts and locked tests for every Phase 3h module,
and plan waves 3 to 10 as task YAMLs. No implementation.

## Status
Done, awaiting the owner's review of the contracts PR. Branch `plan/p3h-contracts`, committed, not
pushed. Full suite green (3048 passed, the new task tests skip until their task is active).

## What changed (and why)
- `pipeline/schema.py`: 11 strict shot models in a `Shot` union on `kind`, `ShotPlan` (setting,
  tints, beats; no kind twice in a row), `Script.shots` (optional; cast ids drawn or tinted must be
  in the cast, every drawn one tinted), `BeatVerdict`, `shot_cast_ids`.
- `pipeline/constants.py`: one `LOOK_*` block from the spikes' PALETTE and TUNE (no glow names at
  all); `BEAT_MIN_S` and `SHOT_*`; `ACT_*`; render budget (`SHOTS_WORKERS` 4,
  `SHOTS_RENDER_TIMEOUT_S` 1800, `RENDER_JOB_TIMEOUT_MIN` 60); `DIRECTOR_*`, `CRITIC_*` including
  `CRITIC_FRAME_RESOLUTION` "low"; `SHOTS_REPORT_MAX_CHARS` 2400 with `PAINT_REPORT_MAX_CHARS` lowered
  5000 to 3000 so the PR body stays under GitHub's cap; stricter `SPRITE_STYLE_PREFIX` (no green on
  the subject, no scenery) for the repaint.
- `pipeline/visuals/shots/types.py` (locked, added to locks.yaml): `Layer`, `Ctx`, `Picture` (front
  casts the shadow, optional back for the act stage), `Drawer`, `Texter`.
- Stubs with docstrings (implementer-filled, not locked): `shots/look.py`, `shots/draw.py` (one
  rasterizer for shots and act), `shots/posed.py`, `shots/moving.py`, `shots/act.py`,
  `shots/__init__.py`, `script/director.py`, `script/shots_job.py`, `visuals/critic.py`;
  `validate.Beat`, `beats`, `shot_problems`; `gemini.generate_json_parts`; `paint.repaint`;
  `preflight.failing_sprites`.
- Locked tests: `tests/test_schema_shots.py` (always runs), `tests/script/test_beats.py`,
  `test_director.py`, `test_shots_job.py`, `test_writer_slim.py`, `tests/visuals/test_critic.py`,
  `test_repaint.py`, `tests/visuals/shots/test_look.py`, `test_posed.py`, `test_moving.py`,
  `test_act.py`, `test_render.py` (phase acceptance `test_acceptance`), `tests/test_render_one_shots.py`,
  kit `tests/visuals/shots/kit.py`, fixture `tests/fixtures/shots/blood-falls.json` (12 beats,
  all 11 kinds). `tests/workflow_rules.py`: `direct`, `critic`, `critic-final` allowlisted for
  `GEMINI_API_KEY`.
- Task YAMLs `.harness/tasks/phase3h/06` to `20`; docs: spec.md (ShotPlan, three number rows),
  architecture.md 1b (shot path), PRD.md R24, workflow.md Phase 3h module order.
- Cherry-picked `docs/p3h-quota-research` (5c9735d) so PRD.md section 7 and the quota handoff land
  with this PR.

## Decisions made
- Look values where the spikes disagreed: vignette 0.25 (shots), shadow 0.4 (act literal), shadow
  offset (22, 32), grain from a fixed noise table offset seeded by the frame index. Owner may change.
- New values the owner has not seen: settings ice, space and land (retints of sea), tints red and
  wood. Visual QA in p3h-look and the shot tasks will show them.
- Beats reuse `sentence_pauses` unchanged (voice and shots agree); a short tail joins the beat before.
  About 2.5% of beats start lowercase after an ellipsis; accepted.
- Loop line: never a beat, never merged; the renderer copies beat 0's shot (tested in `windows`).
- Director: `DIRECTOR_MODEL = CHECKER_MODEL`, 2 attempts plus one redo a script with no retry: up to
  24 HTTP a run. Critic: 2 verdicts a script, up to 16 HTTP. Checker worst case about 56 HTTP a
  Pacific day. All pending the owner's AI Studio numbers.
- Text (years, numbers) is ASS over the numpy frames (no Pillow), so grain does not touch it.
- Shot clock: every SHOT_* span ends by `SHOT_REVEAL_S` (3.0 s) on `look.shot_time`, which runs faster
  in a beat shorter than 3.0 / `CRITIC_FRAME_AT`, so a 2 s beat's critic frame still shows the
  finished x-ray. Drawers are pure (no unseeded randomness), so worker processes match frame_at.
- A script with shots skips the ToonScene validate rules (its visual.data is ignored, per the plan);
  the fixture keeps blood-falls' old specs to prove it.
- `act`: the spike's 3 outfits, 2 stages, 6 poses, 5 expressions; one pose per beat, no cue list,
  props come with the outfit.
- Render budget: frames from 4 processes, `compose_toon` gains `timeout_s`, render jobs 60 min.
- Repaint: a `repaint` dispatch mode; a keyless `repaint-list` job decodes, the paint job paints only
  the listed sprites.
- Writer-slim needs a test_author step first (p3h-writer-slim-tests), because p3g locked tests
  require the writer to produce specs. Retire is split the same way (p3h-retire-tests, then
  p3h-retire).

## Tried and abandoned
- Beats and plan checks in their own module: validate and director would import each other, so they
  live in validate.py.
- Lowering `PR_BODY_MAX_CHARS` for the shots report: p3g batch tests are tight against it; the paint
  report cap was lowered instead.

## Known risks
- The checker model's daily limit is unknown; the director and critic share it with the meaning check.
- Unspiked kinds (many, versus, cause, travel, detail, timeline, crack) may need numbers that are not
  constants yet; their YAMLs say CONTRACT_CHANGE.md and stop.
- `tests/visuals/test_repaint.py` and `test_shots_job.py` pin new workflow job names (`repaint-list`,
  `direct`, `frames`, `critic`, `frames-final`, `critic-final`).
- `.harness/tests/test_orchestrator_handoff.py::test_stays_small` fails in this worktree only: the
  file is 12,234 bytes on main and 12,296 with CRLF line ends here; orchestrator.md is unchanged.

## Next step
Owner reviews and merges the contracts PR, reads the AI Studio limits for the checker model; the
orchestrator launches wave 3 (p3h-look with p3h-director).

## Docs
- spec.md, architecture.md, PRD.md, workflow.md: done here.
- CLAUDE.md Status and the orchestrator State: Phase 3h contracts done, wave 3 next (close-out).
- `.harness/handoffs/p3h-plan.md`: note that glow is removed, grain 3, dust off by default (G1), as
  the look2 handoff asks (close-out).
- CLAUDE.md Commands: the local FFmpeg exception names `spike/toon/`; the spikes used `spike/shots/`
  and `spike/act/` (owner to confirm, close-out).

## Evidence
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 56 files. `python tests/docs_check.py`:
  passed. `pytest -q`: 3048 passed, 327 skipped. `pytest .harness/tests`: 89 passed, 1 failed (size,
  above). Each wave task's tests run with its LOOM_TASK fail only on NotImplementedError, the
  missing workflow jobs or (render_one) validate's old toon rules that p3h-director removes for
  scripts with shots; never on an import error.
- The fixture's 12 beats were checked against `spike/director/beats.split`.
