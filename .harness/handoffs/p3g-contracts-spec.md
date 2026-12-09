# Handoff: p3g-contracts-spec (Architect)

## Goal
Wave 1 of the toon port (`.harness/handoffs/p3g-toon-port-plan.md`): the spec contracts in `schema.py` and `constants.py`, the toon fixtures, `assets/geo/world.json`, and the locked tests for validate, paint, writer, batch and respec.

## Status
partial. Session 3 rotated at about 50% context. Parts 1 to 3 are committed on `plan/p3g-contracts-spec`, not pushed. The writer tests are written but not yet proven against reference code; batch, respec and weekly respec tests are not written; see Next step.

## Session 3
- `tests/script/test_generate_toon.py` (owner p3g-writer, 41 cases, skipped until p3g-writer runs). Contract in its docstring. Key decisions:
  - Writer answer shape: top-level `cast` (required, items `{id, prompt}`); per scene the flat fields `ground`, `particles`, `members`, `beats`, `counter_kind`, `counter_value`, `counter_label`, `counter_cue`, `grid_rows`, `grid_cols`, `grid_fill` (0 = no grid), `locate_place`, `locate_cue` ("" = none). Old painted and diagram fields gone from the schema; "overlay" and "image prompt" gone from the prompt.
  - Cleaning in code, never another call: bad members and beats, beats whose cue is not a scene word or whose subject is not a scene member, members and beats past their caps (first kept), failing counter (kind "none"), grid or locate, bad cast members with their members and beats, a repeated cast id (first kept), unused cast members (saves a Flux call), cast past CAST_MAX. A scene left with no member or beat, or a bad ground or particles, raises GenerateError after one call.
  - Dual shape until p3g-retire: an answer with an empty cast gives a no-cast script with empty `visual.data`. This keeps `test_generate.py`, `test_loop_hook.py`, `test_prompt_data.py`, `test_survivors.py` and the batch tests (cast-less writer fakes) green before and after p3g-writer, as the plan's "main stays green" rule asks.
  - `rewrite_line`: the prompt names the scene's cue words; the spec and cast are kept; a line that loses a cue fails validate (GenerateError).
  - New `generate.write_spec(script, source) -> Script` for p3g-respec, so the spec prompt lives in one place and respec.py only loops and writes files: one call, schema `{cast, scenes}` with scene items exactly the toon fields, prompt holds every narration and on_screen_text, facts in the data block, result differs only in `cast` and `visual.data` (proved by turning `queue/approved/sample-65s.json` and `tests/fixtures/scripts/paint-demo.json` into the two toon fixtures), no loop line check, GenerateError on scene count mismatch or a validate failure.
- Removed, because they contradict p3g-writer and no test can pass before and after it: `tests/script/test_generate_visuals.py`, `tests/script/test_generate_diagram.py`, and the three writer tests plus their imports in `tests/script/test_statement_check.py` (its docstring says where the statement cap check went). workflow.md rows R21.1 and R21d.1 now say so. The current writer is unchanged code, so nothing runs differently in between.
- Local runner: the `tests` shim now has to be a namespace module (there is no `tests/__init__.py`): a throwaway `tests/_run.py` that sets `sys.modules["tests"] = types.ModuleType("tests")` with `__path__ = [<repo>/tests]`, puts the repo first on sys.path, then calls `pytest.main`. The scratchpad is blocked by the lock hook, so keep it under `tests/` and delete it before committing.

## Session 2
- `tests/script/test_validate_toon.py` (owner p3g-validate, 58 cases): acceptance (both toon fixtures, the approved sample-65s and the painted paint-demo give `[]`); toon data without a cast is judged by the old rules; any template; data that is not a ToonScene; member outside the cast; an unused cast member is fine; cue rule (case, punctuation, hook for scene 1 only, loop line for the last scene only, counter and locate cues); place in world.json any case, unknown places refused; counter value overlay formats and VISUAL_VALUE_MAX_CHARS; counter label cap and text checks; members, beats, count, grid cells, cast size, cast id and cast prompt caps, each with a case at the cap and one over it; cast prompt text checks (URL, `<`, zero-width, newline, full-width digit). Cast problems must contain "cast"; scene problems "scene N".
- `tests/visuals/test_paint_sprites.py` (owner p3g-paint-sprites, 11 cases): one call per cast member in cast order with `style_prefix=SPRITE_STYLE_PREFIX`, files `<id>/<cast id>.jpg`, a no-cast script keeps its paintings, mixed batch order, CAST_MAX per script (extra members flagged, scene None, reason names the cast id), the batch cap counts sprites and paintings together, error and quota flags, `main` with a toon folder; flux_cf `style_prefix` replaces the prefix, the length check counts the sprite prefix (it is longer: 288 against 185), the default is unchanged. Found by the reference run: painting calls must stay `generate_image(prompt)` with no keyword, since `test_paint.py`'s fake takes none; the docstring says so.
- `tests/test_weekly_sprites.py` (owner p3g-paint-sprites): open-pr commits sprites and paintings of the new script; refuses bad sprite names and sprites of an old or unknown id. Bash and git only, so it skips on Windows; the reference regex `^([a-z0-9]+(-[a-z0-9]+)*)/([1-9][0-9]?|[a-z][a-z0-9]*(-[a-z0-9]+)*)\.jpg$` was checked in Python against every accepted and refused name.
- `tests/test_weekly_images.py`: the refused case `a.jpg` is a valid cast id once sprites are accepted, so it became `a_b.jpg` (refused before and after the change, so main stays green).
- Proof method (lessons 2026-11-27, 2026-12-02): a throwaway `tests/_ref_run.py` (deleted, never committed) loaded a `tests` shim module, patched `validate.problems`, `paint.paint_batch` and `flux_cf.generate_image` with reference code, then ran pytest with `LOOM_TASK=<owner task> PYTHONPATH=.`. Validate: 58 passed on the reference, 36 fail on today's code. Paint: 68 passed (new file plus `test_paint.py` and `test_flux_cf.py`).

## What changed (and why)
- `pipeline/schema.py`: `CastId` (starts with a letter, so `<cast id>.jpg` can never clash with a painting `<n>.jpg`), `CastMember`, `ToonMember`, `ToonBeat`, `ToonLocate`, `ToonScene`, and `Script.cast: list[CastMember] = []` as the last field, with a unique-id validator. `ToonScene` checks shape, the enums (as Literals) and what one scene decides alone: unique member ids, every beat subject is a member of the scene, counter fields set exactly when `counter_kind` is not "none", grid fields all or none with fill at most rows x cols. Members and beats need at least one each. Caps are not in the model (schema imports nothing from pipeline); validate enforces them.
- `pipeline/constants.py`, new "Toon spec" block after RENDER_BUDGET_S: the seven enums (`TOON_GROUNDS`, `TOON_PARTICLES`, `TOON_PLACES`, `TOON_CAMERAS`, `TOON_MOTIONS`, `TOON_FRAMES`, `TOON_COUNTER_KINDS`), `CAST_MAX` 8, `CAST_ID_MAX_CHARS` 20, `CAST_PROMPT_MAX_CHARS` 160, `TOON_MEMBERS_MAX` 4, `TOON_BEATS_MAX` 6, `TOON_COUNT` (1, 60), `TOON_GRID_CELLS_MAX` 100, `TOON_CUE_MAX_CHARS` 24, `TOON_PLACE_MAX_CHARS` 40, `SPRITE_STYLE_PREFIX` (the spike's STYLE_PREFIX verbatim), `RESPEC_BLOCKED_WEEKDAYS` (2, 5) in `date.weekday()` numbers. Counter value and label reuse `VISUAL_VALUE_MAX_CHARS`, `VISUAL_LABEL_MAX_CHARS` and the overlay value formats.
- `tests/fixtures/toon/sample-65s.json` and `paint-demo.json`: the current `queue/approved/sample-65s.json` and `tests/fixtures/scripts/paint-demo.json` with the spike specs at e2c22e7 as `cast` and `visual.data` (spec `script` and `palette` dropped). Built by a throwaway script, since deleted. Every spike cue, counter cue and locate cue is a word of its scene's narration (scene 1 plus the hook, last scene plus the loop line), compared lower-cased with punctuation stripped; every locate place resolves in world.json.
- `assets/geo/world.json` written with `git show e2c22e7:spike/toon/geo/world.json` (sha256 matches the spike's SOURCE.txt; no newlines, so no line-ending conversion). `assets/LICENSES.md` row: Natural Earth v5.1.2, commit, sha, public domain, the open Auditor note on third-party layers.
- `tests/test_schema_toon.py` (locked by `tests/**`; owned by no task, so it always runs): enums equal the Literals and the spike enums, the caps, sprite prefix plus prompt cap fit FLUX_PROMPT_MAX_CHARS, `CAST_MAX * SCRIPTS_PER_BATCH <= FLUX_MAX_IMAGES_PER_BATCH`, respec weekdays, fixtures parse and keep their source script's words, old scripts parse with `cast == []`, cast id cases, every scene-level rule, world.json hash and place names.
- Task YAMLs (after the Architect review in this session):
  - `03_paint_sprites.yaml`: adds `pipeline/visuals/flux_cf.py` (a keyword `style_prefix`, default `FLUX_STYLE_PREFIX`, used for the sent prompt and its length check; no monkeypatching the constant as the spike did) and `.github/workflows/weekly_scripts.yml` (open-pr accepts `<script id>/<cast id>.jpg` for a script the PR adds), with new test `tests/test_weekly_sprites.py`. Why: open-pr's pattern `[1-9][0-9]?\.jpg` would fail the first scheduled run after p3g-writer merges, a wave before respec.
  - `06_respec.yaml`: paint and open-pr today refuse a changed approved script and an artifact with no new script, and paint only paints untracked files; respec mode must allow a changed script whose only differences are `cast` and scene `visual.data`, paint the respecced scripts, and test a second run on top of a merged first run. Guard in Python.
  - `05_batch.yaml`: a cast script gets no "image prompts" paintings flag.
  - `01_contracts_spec.yaml`: lists `tests/test_weekly_sprites.py`.
- `.harness/locks.yaml`: no change needed; `tests/**`, `pipeline/schema.py` and `pipeline/constants.py` are already locked.

## Decisions made
- Enums live twice (Literals in schema.py, tuples in constants.py), pinned equal by a test, because schema.py imports nothing from pipeline.
- `cast` is the last Script field, so rewritten files change least.
- Cue matching rule for the validate tests: lower-case, then drop every character that is not a letter or digit ("3,219" matches "3,219", "95" matches "95%").
- A missing sprite (owner T2) is paint's flag, which the open-pr job already appends to the PR body from `out/paint/report.md`; batch only lists the cast and prompts. The key check itself is wave 6.

## Tried and abandoned
- Keeping the old writer tests through p3g-writer: the Scene model is strict, so a fake answer with toon fields fails today's writer, and the painted schema and prompt checks fail the new one. No shape passes both; the old writer tests were removed instead (Session 3).
- Writing a builder script to the scratchpad or `out/`: the lock hook blocks both for this task. Used a throwaway file under `tests/fixtures/toon/`, deleted before the commit.

## Known risks
- `tests/script/test_respec.py` must import `pipeline.script.respec` inside the tests (or with `importlib` in a fixture): conftest skips unbuilt tasks only after collection, so a module-level import of a missing module breaks the whole suite.
- `weekly_scripts.yml` is now in two tasks' paths (p3g-paint-sprites wave 2, p3g-respec wave 4); different waves, so no clash, but respec must build on the sprite-name change.

## Next step
A fresh Architect session (session 4) continues this task (same branch, `plan/p3g-contracts-spec`). Steps 1 to 3 are done (Session 2), and the writer test file of step 4 is written (Session 3). Left:
4a. Prove `tests/script/test_generate_toon.py` against throwaway reference code (patch `generate.write_script`, `rewrite_line` and add `write_spec` in a `_ref_run.py`, run with `LOOM_TASK=p3g-writer`), and fix the tests where the reference shows a wrong case (in particular: are repeated beat cues allowed by validate, "seventh beat" case; does validate's cue rule accept every cue the cases assume). The reference must also leave `test_generate.py`, `test_loop_hook.py`, `test_prompt_data.py` and `test_survivors.py` green.
4. `tests/script/test_batch_toon.py` (exact check of counter, grid and locate; compact spec line; cast list; no paintings flag for a cast script; PR body at every cap for 4 scripts under PR_BODY_MAX_CHARS), `tests/script/test_respec.py` (weekday guard, sample-65s and cast scripts skipped, one `generate.write_spec` call per script, source found by `topic`, non-visual fields byte-identical, invalid result or GenerateError leaves the file and flags; fake Gemini with `spec_answer` from test_generate_toon.py), `tests/test_weekly_respec.py` (dispatch input, respec mode rules above, second run on a merged first).
   Prove each against throwaway reference code with the `_ref_run.py` method above. Respec and batch tests may reuse `tests/script/test_validate_toon.py`'s helpers (`raw`, `problems`) and the toon fixtures. Workflow shell tests skip on Windows, so check any reference shell regex or guard in Python as session 2 did.
5. Run each locked helper that builds a model once against the real model (lessons 2026-12-02). Then ruff on named files, `mypy --strict pipeline/`, the light suite (with the `tests` shim, lessons 2026-11-27), `pytest .harness/tests`, `python tests/docs_check.py`; PRD.md and workflow.md rows; finish this handoff.

## Docs
- Applied: `assets/LICENSES.md` (world.json row).
- Applied (session 3): workflow.md rows R21.1 and R21d.1 (old writer tests removed).
- Owed in this task: PRD.md (Phase 3g criteria for waves 2 to 4), workflow.md (Phase 3g row, criterion to test map).
- Owed at close-out: spec.md (constants and schema: toon block, `Script.cast`), CLAUDE.md Status.
- lessons.md: none.

## Evidence
- Session 3: `ruff check` on test_generate_toon.py and test_statement_check.py: clean. With the shim: test_generate_toon.py, test_statement_check.py and test_generate.py: 44 passed, 41 skipped; light suite 2430 passed, 254 skipped (60 fewer passing than session 1 because the two writer files were removed). `pytest .harness/tests`: 90 passed. `python tests/docs_check.py`: passed.
- Session 2: reference runs above; `ruff check` on the four test files: clean. Full gates (mypy, light suite, harness tests, docs check) not rerun in session 2; owed at the end of the task.
- `pytest tests/test_schema_toon.py`: 62 passed.
- Light suite with the `tests` shim: 2490 passed, 129 skipped.
- `pytest .harness/tests`: 90 passed. `python tests/docs_check.py`: passed.
- `ruff check pipeline/schema.py pipeline/constants.py tests/test_schema_toon.py`: clean. `mypy --strict pipeline/`: no issues in 35 files.
- `sha256sum assets/geo/world.json`: 5c2aab80...eefef, as in the spike's SOURCE.txt.
