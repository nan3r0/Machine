# Handoff: p3i-retire-painted (implementer)

## Goal
Delete the paintings, the diagrams and the respec code (plan: p3i-plan.md, "Old renderers go now").

## Status
partial. Code edits are done and committed on `task/p3i-retire-painted`; the files below still need deleting
by the orchestrator (the implementer cannot delete). Not pushed. Gate 2 and CI still to run.

## Files to delete
pipeline/visuals/router.py
pipeline/visuals/sets.py
pipeline/visuals/overlays.py
pipeline/visuals/diagram.py
pipeline/script/respec.py

Nothing outside these five imports them any more (grep of `pipeline/`, `tests/` and `.github/` done). Until they
are deleted, `mypy --strict pipeline/` reports errors in `sets.py` (`shape_event` gone) and `respec.py`
(`write_spec`, `_check_toon` gone); with them excluded mypy is clean.

## What changed (and why)
- `pipeline/render/compose.py`: removed `compose`, `build_ffmpeg_args`, `_painted_graph`, the motion layers
  (fog, ripples, particles, iris), `_check_shots`, `_camera_expr` and the `router` import. Kept `compose_toon`
  and everything it uses (`subtitles_filter_value`, `build_measure_args`, `parse_loudnorm_json`, `_wav_seconds`,
  `_run_ffmpeg`, the toon args). Two docstrings that pointed at `compose` / `build_ffmpeg_args` reworded.
- `pipeline/visuals/ass_kit.py`: removed `shape_event` and the `art.Shape` import (its last user).
- `pipeline/script/generate.py`: removed `write_spec`, `_keep_cues` (and its line in the rewrite prompt),
  `_SPEC_RULES`, `_TOON_PROPERTIES`, `_SPEC_SCHEMA` and the spec cleaning (`_spoken`, `_toon`, `_spec`,
  `_members`, `_beats`, `_passes`, `_said`, `_counter`, `_grid`, `_locate`). The cast rules and cast cleaning
  (`_cast`, `_parsed` for `CastMember`) stay.
- `pipeline/script/batch.py`: removed `_check_spec`, `_check_overlay`, `_spec_line` and, because they were
  chained to them, `_check_diagram`, `_misses`, `_place_missing`, `_visual_lines`, the paintings flag and
  `_check_visuals`/`_check_toon`. New `_check_headlines` keeps the one check that stays: numbers of a cast
  scene's `on_screen_text` against the facts it cites, one flag per scene, text kept (flag wording is now
  "text not in the cited facts: ..."). A script with no cast gets no visual flags. PR body: no Shot, Overlay,
  Diagram or Spec lines; the `Text:` line shows for cast scripts only.
- `pipeline/script/validate.py`: removed the painting and diagram rules (`_painted_problems`,
  `_diagram_problems`, `_visual_problems`, `_overlay_problems`, `_item_problems`, `_unit`, allowed visual
  keys). `problems` is now: length and text checks, cast rules, then `shot_problems` when `shots` is set,
  else the ToonScene rules for a cast script. Approved painted and diagram scripts still pass (their
  `visual.data` is no longer read).

## Decisions made
- The ToonScene rules in validate stay. The locked test
  `tests/script/test_beats.py::test_a_script_with_shots_ignores_its_old_toon_specs` asserts that the blood-falls
  fixture with its old toon specs and no shots does NOT validate. p3i-retire-tests did not unlock it, and the
  task says to delete the ToonScene rules only as far as that task unlocked them. So `_toon_problems` and its
  helpers (`_cue_problems`, `_toon_scene_problems`, `_beat_problems`, `_counter_problems`, `_meaning_problems`,
  `_value_problem`, `_item_text_problems`, `_word_key`, `_COUNTER`, `_VALUE_FORMATS`, `_BARE_COUNT`) remain.
  They go with `ToonScene` in p3i-scene-contracts, which must also change that test (CONTRACT_CHANGE below).
- Went past the three batch functions the task names (`_check_diagram`, paintings flag, etc.) because
  `_check_visuals` called them in one chain and their tests were already deleted by p3i-retire-tests.
- `build_ass` kept (owner decision in p3i-retire-tests).

## Tried and abandoned
Deleting the ToonScene rules from validate too: it failed the locked test above, so they were restored.

## Known risks
- Dead until p3i-scene-contracts: unused constants (`PAINTED_TEMPLATES`, `IMAGES_PER_VIDEO`, `OVERLAY_*`,
  `DIAGRAM_*`, `VISUAL_*`, `FOG_*`, `RIPPLE_*`, `PARTICLE_*`, `IRIS_*`, `KB_*`, `TRANSITION*`, `SHOT_MIN_S`,
  `CHAIN_SURGE`, ...), `art.py`, and the `ToonScene` schema, all locked.
- The weekly workflow only mentions respec in comments (`weekly_scripts.yml` lines near 436 to 483); no
  module call to it remains. Not edited (outside `paths_allowed`).
- Heavy tests did not run locally (CI only).

## CONTRACT_CHANGE (for p3i-scene-contracts, not written as a file)
`tests/script/test_beats.py::test_a_script_with_shots_ignores_its_old_toon_specs` line 133 asserts
`validate.problems(edited({"shots": None}))` is non-empty because of the old ToonScene data. It should go (or the
fixture lose its specs) when `ToonScene` and its validate rules are removed.

## Next step
Orchestrator deletes the five files, then runs `mypy --strict pipeline/`, the full suite and
`python tests/docs_check.py`. Then Gate 2, security review (compose), CI. Then p3i-library-contracts.

## Docs
- `pipeline/visuals/__init__.py` docstring still describes the router, overlays and sets (outside
  `paths_allowed`): reword at close-out.
- `architecture.md` (2 mentions), `spec.md` (7), `workflow.md` (1) still name `router`, `sets`, `overlays`,
  `diagram`, `respec`, `write_spec`, `compose()` or `build_ffmpeg_args`: update at close-out.
- CLAUDE.md Status: p3i-retire-flat and p3i-retire-painted merged, next the drawing library.
- `PRD.md`/`workflow.md` criterion rows for paintings, diagrams, respec and batch spec checks: mark retired.
- `lessons.md`: none.

## Evidence
- Before the last commit: `pytest -q tests`: 2527 passed, 370 skipped, 0 failed (the five files still present).
- `ruff check .`: clean. `mypy --strict pipeline/` with the five files excluded: no issues in 48 files.
- `tests/docs_check.py` not run (orchestrator runs it).
