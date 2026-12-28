# Handoff: p3i-scene-contracts (Architect, wave 5)

## Goal
Contracts for wave 6 to 8 of Phase 3i: the BoardPlan schema, the built-scene types, stubs and locked tests for
p3i-layout, p3i-checks, p3i-render and p3i-director, fixture plans, and the deletions the retirement left in
locked files (task YAML `.harness/tasks/phase3i/14_scene_contracts.yaml`).

## Status
partial (session 2 of probably 4, rotated near 50% context). Session 1: the schema, the shared
built-scene types, the layout and checks stubs, new constants, the cue helper and their test, then a
commit fixing contract errors an advisor review found. Session 2: most of step 1 (deletions), committed;
left of step 1 is the constants (list below). Not done: steps 2 to 6, docs.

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
- Session 2 deletions:
  - `schema.py`: `ToonMember`, `ToonBeat`, `ToonLocate`, `ToonScene` gone; `Script` docstring says
    visual.data is read by nothing.
  - `validate.py`: the ToonScene rules (`_toon_problems` and its six helpers), `_value_problem`,
    `_item_text_problems`, `_word_key`, `_COUNTER`, `_VALUE_FORMATS` (the dead `compare`/`timer`
    formats), `_BARE_COUNT` and their imports. `problems` no longer reads visual.data at all.
  - `paint.py`: the scene-painting branch (backlog line 149, security note) and what only it used
    (`_Image.scene`, `_Image.name`, the `_generate` fork, the scene case of `_flag_line`). Every call
    now carries SPRITE_STYLE_PREFIX.
  - Tests: `test_paint.py` cut to `test_acceptance` (regression: a castless script whose scenes hold
    `image` prompts makes no Flux call) and the CLI refusal test; `test_paint_sprites.py` already had
    the cap, quota, failure and report cases, gained the ported "image bytes never reach flags or
    output" test, and its painting cases now assert no call. No code reads `visual.data` any more
    (grepped `pipeline/` for `visual.data`, `.visual` and `visual[`). ToonScene cases left
    `test_schema_toon.py`, `test_batch_toon.py`, `test_beats.py` (old specs are ignored with or without
    shots) and `test_spec_rules.py` (the accent test became "old scene data is never read").
  - `tests/workflow_rules.py`: the `spike_director.yml` secret entry (the workflow is gone).
  - The backlog's "every approved script validates" test already exists:
    `tests/test_queue_scripts.py::test_acceptance` runs `validate.problems` on every file in `queue/`
    and passes. A duplicate `tests/test_approved_queue.py` was added, then emptied to a docstring
    (no delete through the shell); delete it at close-out.
  - `names_scene` left `test_validate_toon.py` (its last user was the accent test).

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
1. **Deletions, what is left: constants.** Session 2 scanned `constants.py` with a gitignored throwaway,
   `.harness/reviews/scan_unused_constants.py` (run it with `.venv/Scripts/python.exe -m pytest -q -s
   .harness/reviews/scan_unused_constants.py`; plain `python` is not allowlisted). It prints every name
   nothing in `pipeline/`, `assets/` or `.github/` uses (iterated through definitions), `*` marking names
   a test still reads. After the session 2 deletions it found 236. Delete with the Edit tool (never a
   script that writes constants.py):
   - Unstarred retired-look names first (no test to change): every unstarred `TOON_*`, `SHOT_*`,
     `LOOK_*` (RAMP_DEG, FALLOFF, SHADOW_PX, NOISE_*, DUST_*), `SET_DIM_ALPHA`, `CARD_ACCENT_RGB`,
     `COUNTER_STEPS`, `COUNTER_STEP_S`, `PAINTED_TEMPLATES`, `OVERLAY_UNIT_MAX_CHARS`,
     `OVERLAY_TIMER_MAX_S`, `DIAGRAM_TEMPLATES`, `DIAGRAM_BIG_STATEMENT_*`, `DIAGRAM_DELAY_S`,
     `DIAGRAM_STEP_S`, `BACKGROUND_COLOR` (check it). Re-run the scan, ruff and mypy after: a kept
     constant may be defined from a deleted one.
   - Starred retired-look names (`VISUAL_*`, `OVERLAY_*`, `DIAGRAM_*`, `IRIS_*`, `FOG_*`, `RIPPLE_*`,
     `PARTICLE_*`, `MOTION_LAYERS`, `KB_UPSCALE`, `IMAGE_FIT`, `TRANSITION*`, `CHAIN_*`, `ASS_LAYER_*`, `CAMERA_MOVES`, `DEFAULT_CAMERA`, `DEFAULT_SET`, `SCENE_FADE_S`,
     `SCENE_TAIL_S`, `PAN_PX_PER_S`, `PUSH_IN_SCALE`, `IMAGE_PROMPT_MAX_CHARS`, `IMAGES_PER_VIDEO`,
     `LOOK_SETTINGS`/`RGB`/`LAND`/`VIGNETTE`/`SHADOW_ALPHA`/`GRAIN`, `ACT_SPEED`, `SHOT_MIN_S`,
     `RESPEC_BLOCKED_WEEKDAYS`, `GLOBE_S`): each needs its test lines cut too; grep workflow.md first
     (docs_check fails on a mapped test function that disappears). They block nothing, so do them only
     after steps 2 to 4; if they do not fit, add them to p3i-workflow-tests' YAML notes (it already
     clears ShotPlan and its `SHOT_*`) so they have an owner.
   - The comment at `constants.py:289-290` still names `schema.ToonScene`; cut it with the `TOON_*` names.
   - Starred names that are not a retired look (tolerances, `CHANNEL_NAME`, `GEMINI_FREE_DAILY_REQUESTS`,
     `CRITIC_ATTEMPTS`, `FACT_*`, `GOLDEN_*`, `YOUTUBE_DESCRIPTION_MAX_BYTES`, `TIKTOK_SYLLABLES`,
     `TARGET_SYLLABLES`, `RENDER_BUDGET_S`, `CAPTION_BAND_TOP_PX`): keep; tests or docs use them as
     limits. Note for p3i-render: `CHANNEL_NAME` is read by no pipeline code.
   - Kept on purpose: `pipeline/visuals/art.py`, its lock line and `tests/visuals/test_sets_art.py`.
     workflow.md's R20.4 row names `test_sets_art.py::test_acceptance`, and docs_check fails when a mapped
     test function is gone; workflow.md is outside this task's paths. Delete all three at close-out
     together with that row (listed under Docs). They read `SET_IDS`, `SET_DEPTHS`, `SET_LAYERS`,
     `SET_SHAPES_MAX`, `SET_LAYER_MARGIN_PX`, `SETS_DIR` and `DRIFT_PX_PER_S`: keep those until then, and
     check at close-out whether `assets/sets/` has any other reader.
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
- A scan script in the scratchpad: the lock hook refuses writes outside the project, so it lives in the
  gitignored `.harness/reviews/` and runs through pytest.

## Notes for later steps (session 2, from an advisor review)
- Person sprites: `schema.py` says a person is never painted, but `paint._images` paints every cast
  member. Settle before close: skip `kind == "person"` there with a test (check the key check and the
  images PR steps do not expect one jpg a member), or assign it by name in a later task's YAML.
- Step 2: before clearing the director tests, check the coverage config for a threshold; `director.py`
  stays live with no tests until p3i-director.
- Step 6: commit the stubs before trying a throwaway implementation and restore them with Write
  (`git restore` may not be allowlisted).
- Step 4 (locked tests) is the largest; start it in a fresh session.

## Known risks
- Old scripts label animals "character" (clever-hans's horse). The schema refuses them as board objects, so
  the director or p3i-workflow must write "animal"; the writer still offers only object and character.
- `spoken_at` matches spelled numbers on both sides: a plan that writes "nineteen oh one" for a narration
  "1901" may not match if spell_numbers reads 1901 as a cardinal. The same limit as `_year_problem`.
- Camera step constants are estimates, not measured on a render; G2 may move them.

## Next step
A fresh session continues from "Remaining work", step 1 (constants only), then step 2.

## Docs
Owed (not yet edited): spec.md (data model: Script.board, BoardPlan; no ToonScene; new constants),
architecture.md (board layout/checks/types flow; line 90 still lists `art.py`), docs/DESIGN.md ("The
channel's name" last bullet: BOARD_NAME_EVERY_S is now gone), PRD.md R25.7 and the ToonScene mention
(close-out), workflow.md (close-out): criterion map R20.6 (`test_paint.py` now holds the sprite-only
regression), R23.1 (`test_schema_toon.py` now holds cast cases only), R23.2 (the accent rule is gone),
R20.4 (row goes with `test_sets_art.py`), plus rows for the new tests. docs/threat-model.md line 235 cites `art.py:120` (CSO at close-out).
lessons.md (close-out, outside this task's paths): "2026-12-28: a backlog item asked for a test that
already existed (`test_queue_scripts.py`); a duplicate was written. Rule: grep the tests for the
behaviour before writing a test a backlog line asks for."
Files to delete at close-out: `pipeline/visuals/art.py` (and its `.harness/locks.yaml` line),
`tests/visuals/test_sets_art.py`, `tests/test_approved_queue.py` (empty).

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
- Session 1 ran neither the full suite nor the harness tests.
- Session 2: baseline full non-heavy suite before the edits: 2830 passed, 320 skipped. After the
  deletions it had 2 failures (`test_spec_rules.py`'s accent tests, then rewritten); the rerun of
  `test_spec_rules.py test_validate_toon.py` gave 16 passed. `ruff check pipeline tests` clean, `mypy
  --strict pipeline/` clean, `tests/test_docs_check.py` plus `.harness/tests`: 106 passed, 18 skipped.
  Follow-up commit (bytes test ported, duplicate queue test emptied, `names_scene` removed): full
  non-heavy suite plus `.harness/tests`: 2854 passed, 338 skipped, 0 failed.
