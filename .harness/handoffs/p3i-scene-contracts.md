# Handoff: p3i-scene-contracts (Architect, wave 5)

## Goal
Contracts for wave 6 to 8 of Phase 3i: the BoardPlan schema, the built-scene types, stubs and locked tests for
p3i-layout, p3i-checks, p3i-render and p3i-director, fixture plans, and the deletions the retirement left in
locked files (task YAML `.harness/tasks/phase3i/14_scene_contracts.yaml`).

## Status
partial (session 1 of probably 3, rotated near 50% context). Slice 2 of the advisor's order is done and
committed: schema, shared types, stubs, constants, the cue helper and their test. Not done: the deletions,
fixtures, the four tasks' locked tests, the director/shots_job split, YAML edits, docs.

## What changed (and why)
- `pipeline/schema.py`: `BoardDate`, `BoardPlace`, `BoardCount`, `BoardObject`, `BoardFigure` (union
  `BoardThing`, discriminated on `kind`), `BoardBeat` (scenery set, at least one thing), `BoardPlan`,
  `board_cast_ids`, and `Script.board` (optional, beside `shots`). Closed lists repeated as `BoardSet`,
  `FigureOutfit`, `FigureAction`, `FigureFace` because schema imports nothing from `pipeline`; a test pins
  them to `scenery.SETS` and `figure.Outfit/Action/Face`. `CastMember.kind` gains "animal" and "person";
  "character" and None still parse. Script refuses a board object or count subject that is not in the cast
  or whose kind is not "object" or "animal".
- `pipeline/visuals/board/types.py`: `Kind`, `Thing`, `Scene`, `seen(view)` (world box of the picture area),
  `judged_at(scene, beat)` (critic frame time). Shared by layout, checks and render, so the two parallel
  wave 6 tasks each touch one file.
- `pipeline/visuals/board/layout.py` (stub `layout`), `checks.py` (stub `problems`, `RULES`).
- `pipeline/script/validate.py`: `spoken_at` implemented (layout cannot edit validate.py and needs the
  word index of a date, place or count); `board_problems` stub for p3i-director, not wired into
  `problems()`, so the G2 render does not depend on it.
- `pipeline/constants.py`: `BOARD_NAME_EVERY_S` removed (DESIGN.md asked for it); added
  `BOARD_NAME_MAX_SURFACES` 2, `BOARD_THINGS_MAX` 3, `BOARD_SET_STATIONS_MAX` 3, `BOARD_PLACE_MIN_PX` 40,
  `BOARD_STEP_MAX` 0.15, `BOARD_ZOOM_STEP_MAX` 1.08 (derivations in the comment; proposals until G2).
- `tests/test_schema_board.py` (new, owned by no task so it always runs): 16 tests.
- `tests/test_schema_toon.py::test_cast_kinds_equal_the_constants`: now pins the four kinds and that the
  writer's `TOON_CAST_KINDS` are a subset.

## Decisions made
- The director names words only: a count is `number` as written ("thirty five"), the drawn count comes
  from it, never from a separate int. No `who` on a figure (YAGNI).
- A thing's `length` is the time from its cue to its beat's end. `judged_at` is the later of
  CRITIC_FRAME_AT through the beat and the last reveal end of the beat's things, so a date on the beat's
  last word is still drawn in the critic's frame and the frame stays inside the beat.
- Copies are counted from marks: `props.copies` gives count x len(cell) marks, so `Thing.count` (from the
  plan) and `Thing.cell` (marks a copy) let checks count what is drawn, not what layout claims.
- Checks report "beat <i>: <rule>: ..." with the rule from `checks.RULES`, so each test can assert only its
  rule fired.
- The world is built in each worker (`Thing.draw` and `pose` are closures), as the YAML says.

## Remaining work, in order (for the next session)
1. **Deletions** (no `git rm` in the launch allowlist: empty a test file to a docstring, reduce `art.py` to a
   docstring, and list every such file under Docs for deletion at close-out):
   - schema: `ToonScene`, `ToonMember`, `ToonBeat`, `ToonLocate`; validate's ToonScene rules
     (`_cue_problems`, `_toon_scene_problems`, `_beat_problems`, `_counter_problems`, `_meaning_problems`,
     `_toon_problems`, the `compare`/`timer` value formats); `paint._images`'s prompt branch (backlog line 149).
   - `pipeline/visuals/art.py` and its line in `.harness/locks.yaml`; `tests/visuals/test_sets_art.py`.
   - `TOON_*`, `LOOK_*`, `ACT_*`, `SHOT_*` and painting constants nothing uses (grep each; keep the
     `SHOT_*` still used by ShotPlan, validate, frames.py and props until p3i-workflow-tests).
   - the `spike_director` entry in `tests/workflow_rules.py`.
   - tests reading ToonScene: `tests/test_schema_toon.py` (ToonScene parts), `tests/script/test_validate_toon.py`,
     `test_batch_toon.py` line 65, `test_beats.py` line 131 note, `test_generate_toon.py` (check).
   - Add the backlog's test that every `queue/approved/*.json` passes `validate.problems` (do not edit queue/).
   - Before each deletion grep PRD.md, workflow.md, PLAN.md and `tests/docs_check.py` for the name: if
     docs_check would fail, keep the name and list it for close-out.
2. **Director split.** Clear `tests/script/test_director.py`, `test_director_counts.py`,
   `test_director_fixes.py` (move `answer`, `bare`, `install` to a kit first if anything else needs them).
   `shots_job.py` calls `director.direct/redo` and writes `shots`; when p3i-director makes them return a
   BoardPlan, shots_job breaks mypy. Recommended: add `pipeline/script/shots_job.py` to p3i-director's
   `paths_allowed` (it writes `board`), rewrite `tests/script/test_shots_job.py` for board plans and list it in
   p3i-director's `tests:` so it skips until then. Check `tests/visuals/test_critic.py` for pinned questions.
3. **Fixtures** under `tests/fixtures/`: `board-antikythera-mechanism.json` (a BoardPlan for
   `queue/approved/antikythera-mechanism.json`, library names and words only; it may draw shipwreck,
   rock-lump, bronze-gear; mechanism-dial and mechanism-frame have no image; the diver and historian are
   the figure), and a small synthetic script with a board for the tests and the heavy render (2 to 3 s).
   Confirm render.yml can render from the fixture path (G2).
4. **Locked tests**: `tests/visuals/board/test_layout.py` (never calls checks), `test_checks.py` (hand-built
   Scenes, never calls layout; one broken scene a rule, one clean; a count whose right column is off the
   frame at its cue), `test_render.py` (at most one heavy test; only drawn images are loaded; render_one
   refuses a script with no board before voicing), `tests/script/test_director_board.py`. Re-point
   `tests/test_render_one_e2e.py` and any other render_one test at a board fixture (backlog line 147).
   Layout points to test: at most 3 stations a set, dates in order, name zoom meets BOARD_NAME_MIN_PX, a
   city at least BOARD_PLACE_MIN_PX, a repeated thing is revisited not redrawn, last view equals first.
5. Run each task's locked tests and the full suite against a throwaway implementation (uncommitted); real
   stubs fail only on NotImplementedError. ruff on explicit paths, mypy, docs_check, harness tests.

## Tried and abandoned
none

## Known risks
- Old scripts label animals "character" (clever-hans's horse). The schema refuses them as board objects, so
  the director or p3i-workflow must write "animal"; the writer still offers only object and character.
- `spoken_at` matches spelled numbers on both sides: a plan that writes "nineteen oh one" for a narration
  "1901" may not match if spell_numbers reads 1901 as a cardinal. The same limit as `_year_problem`.
- Camera step constants are estimates, not measured on a render; G2 may move them.

## Next step
A fresh session continues from "Remaining work", step 1.

## Docs
Owed (not yet edited): spec.md (data model: Script.board, BoardPlan; new constants), architecture.md (board
layout/checks/types flow), docs/DESIGN.md ("The channel's name" last bullet: BOARD_NAME_EVERY_S is now gone),
PRD.md R25.7 (close-out), workflow.md criterion map rows for the new tests (close-out). Files to delete at
close-out: listed by the deletion step.

## Evidence
- `pytest tests/test_schema_board.py`: 16 passed.
- `pytest tests/test_schema.py tests/test_schema_toon.py tests/test_schema_shots.py tests/visuals/board
  tests/script/test_validate.py tests/script/test_spec_rules.py`: 606 passed, 2 skipped after the cast kinds
  test was updated (it failed as expected before).
- `mypy --strict pipeline/`: clean. ruff on the seven changed files: clean. `tests/docs_check.py`: passed.
- Full suite not run this session.
