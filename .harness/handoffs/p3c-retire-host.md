# Handoff: p3c-retire-host

## Goal
Remove the retired host's constants, art model and assets once no code imports them (p3c-plan, "Retiring the host", step 4).

## Status
done

## What changed
- `pipeline/constants.py`: removed `HOST_ART_PATH`, `HOST_BACKDROP_SET`, `POSES`, `DEFAULT_POSE`, `HOST_INTRO_POSE`, `HOST_OUTRO_POSE`, `HOST_INTRO_MAX_S`, `HOST_OUTRO_MAX_S`, `HOST_TRANSITION_S`, `ASS_LAYER_HOST`, `BLINK_S`, `BLINK_EVERY_S`, `BLINK_FIRST_S`, `BOB_PX`, `ARM_SWING_DEG`, `IDLE_HALF_CYCLE_S`, every `MOUTH_*`, `HOST_CLOSED_MOUTHS`, `HOST_SCALE`, `HOST_GROUND_X`, `HOST_GROUND_Y`, `CARD_LABEL_FONT_SIZE`, `CARD_PANEL_RGB`, `CARD_TEXT_RGB`. Comments that named the host now don't.
- `pipeline/visuals/art.py`: removed `HostArt`, `Pose`, `Size` (only `HostArt` used it), `HOST_ANCHORS` and `load_host`; docstring covers sets only.
- Deleted `assets/character/host.yaml` and `assets/sets/host_backdrop.yaml`; `assets/LICENSES.md` drops their rows and keeps one line saying both were own work, retired 2026-11.
- `tests/visuals/test_sets_art.py`: `ALL_SETS = c.SET_IDS` (no backdrop).
- `tests/visuals/test_push_in.py`: removed `test_push_in_ground_does_not_slide_under_the_host`, the only user of `HOST_GROUND_Y`.

## Decisions made (and why)
- Kept, still imported (the YAML listed some of them for removal, but the brief says remove only what nothing imports):
  - `DATA_PANEL` and `CARD_FONT_SIZE`: `pipeline/visuals/ass_kit.py` imports both and `tests/visuals/test_ass_kit.py` asserts on `DATA_PANEL`. ass_kit.py is outside this task's paths.
  - `CARD_ACCENT_RGB`: `OVERLAY_NUM_RGB` and `DIAGRAM_ACCENT_RGB` are defined from it inside constants.py.
  - `ASS_LAYER_SET/DIM/CARD/FADE`, `SCENE_FADE_S`, `SCENE_TAIL_S`, `CAPTION_BAND_TOP_PX`, `COUNTER_*`, `SET_DIM_ALPHA`: used by sets, overlays, diagram, router and compose.
- Dropped the push_in ground test instead of rewording it: `test_push_in_keeps_the_frame_centre_still` already pins the p3b anchoring fix, and scaling about the centre implies the ground bound, so the host-specific test added nothing once the host is gone.
- No CONTRACT_CHANGE.md: locked files change here by Architect task, per the owner's 2026-11-28 direction (p3c-plan).

## Tried and abandoned
- First pass removed `CARD_ACCENT_RGB` too; my grep excluded constants.py itself, and ruff F821 caught the two in-file uses. Restored.

## Known risks / fragile spots
- p3c-router-diagram edits `pipeline/visuals/router.py` in parallel. Router today imports none of the removed names; if that branch adds a use of one, it fails ruff and mypy after merge.

## Next step for whoever picks this up
p3c-cso and p3c-audit (wave 9).

## Docs
Outside this task's paths, apply at close-out:
- PRD.md R19.1: drop `pose` (`POSES`) and the `HOST_BACKDROP_SET` mention from `visual.data`.
- architecture.md line 134 (Phase 3b `MOUTH_*` weak point): mark retired with the host.
- `.harness/backlog.md`: close the MOUTH tuning and push_in anchoring rows as "dropped, host retired"; drop `host_backdrop` from the caption band row (line 29).
- `.harness/backlog.md` "regression tests owed" is unaffected.

## Evidence
- `ruff check` on the four changed .py files: all passed.
- `mypy --strict pipeline/`: no issues in 34 files.
- `pytest -q --tb=short` (no LOOM_TASK, PYTHONPATH=.): 2142 passed, 241 skipped (heavy, CI only).
- `pytest -q .harness/tests`: 90 passed.
- `python tests/docs_check.py`: passed.
