# Handoff: p3i-scene-contracts (Architect, wave 5)

## Goal
Contracts for wave 6 to 8 of Phase 3i: the BoardPlan schema, the built-scene types, stubs and locked tests for
p3i-layout, p3i-checks, p3i-render and p3i-director, fixture plans, and the deletions the retirement left in
locked files (task YAML `.harness/tasks/phase3i/14_scene_contracts.yaml`).

## Status
partial (session 1 of probably 3, rotated near 50% context). Done and committed: the schema, the shared
built-scene types, the layout and checks stubs, new constants, the cue helper and their test, then a second
commit fixing contract errors an advisor review found (loop path, full-screen sets, copies over the point
cap, object colours, place cue words, framing wording, part-of-a-number cue, figure height, the stays and
reveal rules). Not done: the deletions, fixtures, the four tasks' locked tests, the director/shots_job
split, YAML edits, docs.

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
- Stations are WIDTH x HEIGHT world px (the whole frame at zoom 1) and the zoom never drops under 1, so the
  sets cover every edge (DESIGN.md: no bare paper). New rule "paper" in checks; `types.screen(view)`.
  Risk: `scenery/kit.py` was tuned on 1080 x 1500 columns; judge the taller column at G2.
- Stations run in two rows, the second right to left, so the last beat sits under beat 0 and the loop's
  return fits BOARD_STEP_MAX (a single row would put the last station about 11,000 px away).
- A repeated thing is revisited only when the camera can get there within the step limits; otherwise it
  is drawn again. "Same thing" is equal kind and fields.
- `BoardPlan.tints` (palette names, checked by board_problems) colours every traced object, as
  `ShotPlan.tints` did. `BoardPlace.said` is the beat's own words for a place ("Greek island of
  Antikythera" for Greece), the cue word.
- Copies over BOARD_POINTS_MAX: layout thins the cell with `trace.simplify` (35 gears allow about 342
  points a gear; traces run 300 to 6,600). Measure `bronze-gear.jpg` and add a layout test with a cell of
  about 1,000 points.
- `stays` covers dates, counts and objects only (a globe turns, a figure blinks, scenery moves), over
  screen(view). `reveal` checks each thing is in view at cue + done and judged_at lies in the beat.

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
   The clean scene in test_checks.py is built from the real library functions (scenery, calendar, globe,
   copies, numeral, figure, a traced object), one of each kind: synthetic marks would hide false failures
   until p3i-render, which refuses any scene with problems.
5. Name the task that relabels clever-hans's horse (and any other animal) from "character" to "animal" in
   `queue/approved/`: G3 needs it, and p3i-workflow-tests' YAML allows only the `shots: null` strip there.
   Widen that YAML's notes or add a step; it does not block this task.
6. Run each task's locked tests and the full suite against a throwaway implementation (uncommitted); real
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
- First commit: the group `tests/test_schema.py tests/test_schema_toon.py tests/test_schema_shots.py
  tests/visuals/board tests/script/test_validate.py tests/script/test_spec_rules.py` gave 1 failed, 606
  passed, 2 skipped; the failure was the cast kinds test, which was then updated, and only
  `test_schema_toon.py` and `test_docs_check.py` were rerun (98 passed).
- Second commit: `tests/test_schema_board.py tests/test_schema.py tests/test_schema_toon.py
  tests/test_schema_shots.py tests/script/test_validate.py tests/script/test_timeline_years.py`: 330 passed
  (test_schema_board has 19).
- `mypy --strict pipeline/`: clean. ruff on the changed files by name: clean. `tests/docs_check.py`: passed
  after the first commit.
- Full suite and harness tests not run this session.
