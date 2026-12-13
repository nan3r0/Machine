# Handoff: p3g-contracts-render (Architect)

## Goal
Wave 6 of `.harness/handoffs/p3g-toon-port-plan.md` with the "Wave 6 renderer additions" and the M3 pass bar of `.harness/handoffs/p3g-writer-retry-plan.md`: every toon layout, camera and effect number in constants.py, `toon/types.py`, module stubs with docstring contracts, the spike cases as locked tests per module, golden parity plans, the plain-caption and compose entry contracts, and the task YAMLs of waves 7 to 11 plus p3g-key-check. No implementation.

## Status
partial (session 1 of about 3). Done: types, the sprites contract and its task YAML. Not done: globe, p3g-key-check, layout, effects, scene, checks, layer and compose, captions, wire, golden plans, and the YAMLs for those.

## What changed (and why)
- `pipeline/constants.py`: a "Toon renderer" block after SPRITE_STYLE_PREFIX. It holds `TOON_RGB` (palette A only, minus the spike's `trail` and `glow`: the slide trail is gone, owner 2026-12-11, and A has no glow), the `SPRITE_*` keying, key-check, crop, mip, shadow and crack numbers (the spike's at e2c22e7; the crack's inline numbers are named now), and `TOON_FOCUS` and `TOON_WORLD_BOTTOM` for the camera.
- `pipeline/visuals/toon/__init__.py` (a docstring; p3g-wire fills it) and `types.py`, which is complete because it is a contract: `Pt`, `Rect`, `ToonError`, a frozen `Cam` (call, `clamped`), `HOME` and `blend`.
- `pipeline/visuals/toon/sprites.py`: a stub with docstring contracts (`KeyReport`, `rgb`, `erode`, `decode`, `background`, `key`, `crop`, `mip_chain`, `shadow_chain`, `crack_split`, `Sprite`, `load`, `draw`), each raising `NotImplementedError("p3g-sprites")`. This follows the p3c pattern (bf11e44).
- `tests/visuals/toon/test_types.py` has no owner, so it always runs and passes. `tests/visuals/toon/test_sprites.py` is owned by p3g-sprites, so it is skipped until that task is done: 42 light cases plus 2 heavy decode cases. The key cases are the spike's key_check.py cases (round 6) on a synthetic outlined ellipse, plus a thin subject (the gen-check sun-rays fail class).
- `.harness/tasks/phase3g/14_sprites.yaml` (p3g-sprites) and the task's own YAML `13_contracts_render.yaml`.

## Decisions made
- **Stubs and ownership.** Every module stub raises `NotImplementedError("<task id>")`, and every locked test file is listed under its task's `tests:` in the same commit, so main stays green (tests/conftest.py).
- **Tests go to the task where they can first pass.** Most spike tests in `test_overlays.py` go through `render.build`, so whole-build tests belong to p3g-scene or p3g-checks, never to p3g-layout or p3g-effects. Those two get unit tests of their own functions.
- **No fallback sprite.** `sprites.load` returns `(Sprite, KeyReport)` or raises `ToonError` naming the cast id and the failed checks (`KeyReport.failures`, in `CHECKS` order). There are no glyphs, no palettes B and C, and no `real` flag (owner T2).
- **Two deltas from the spike, both in the docstrings.** First, `erode` keeps the spike's cross steps, where the image edge does not erode; keying relies on that. Second, `draw` samples outside the sprite from its clear pad, so an edge-opaque sprite never smears. The spike clamped samples onto the last column, which cropped sprites (CROP_PAD clear) hid.
- **Dry build location (proposal, to lock in session 2).** The `key-check` job of p3g-key-check runs `python -m pipeline.visuals.toon.preflight` with no secret, after paint. It keys every sprite and reports to open-pr. p3g-wire later adds the dry build to that same module, so p3g-wire does not edit `weekly_scripts.yml` (writer retry plan, task 8). The job needs FFmpeg for `decode`. Check the runner image or install it with apt in p3g-key-check.
- **New motions wait for session 2.** `tap`, `spin` and `colour` go into `TOON_MOTIONS` and the `ToonBeat.motion` Literal together with their layout states. `tests/test_schema_toon.py:68` pins `len(c.TOON_MOTIONS) == 13`, so the Architect updates it then. The writer's enum follows the constant (`generate.py:127`). `test_spec_rules.py:173` treats every motion except `still` as moving, so `tap`, `spin` and `colour` would allow `pull_out`/`follow`. Decide in session 2 whether those three count as moving (a contract question for validate's camera rule, owned by p3g-spec-rules).
- **locks.yaml needs nothing.** `tests/**` and `pipeline/constants.py` are locked already. The toon modules are implementer files.

## Tried and abandoned
- Running the heavy decode tests locally with `CI=true`. The session's permission check refused it, so they stay CI-only, as CLAUDE.md says. The implementer hands off partial until CI is green.
- A square-neighbourhood erode that also erodes from the image edge (the first draft of the contract). It does not match the spike's keying, so it was replaced by the spike's rule.

## Known risks
- The heavy `decode` tests (FFmpeg encode, then decode) have not been run anywhere yet. CI proves them in p3g-sprites.
- Golden plans are not written yet. They must come from inputs CI can reproduce (blob sprites as in the spike's `blob()`, and dry timings at 0.42 s a word), and must not lock in what the owner removed: slide wedge trails, ground line width growing without a cap at zoom, and ground lines beside the headline (T3, 2026-12-11).
- The new checks (subject in every detail and pull-out frame, minimum subject fill) are not in the spike. Calibrate them on the sample-65s and paint-demo dry builds so the parity fixtures pass their own rules.

## Next step
Session 2 (fresh Architect, same task, same branch `plan/p3g-contracts-render`):
1. Globe: constants (`GLOBE_*` from spike globe.py), the `toon/globe.py` stub, `tests/visuals/toon/test_globe.py` (spike tests `test_globe_ocean_highlight_has_no_straight_cut_edge`, `test_ocean_highlight_fades_out_toward_its_edge`, `test_ocean_highlight_has_no_visible_steps`, `test_ocean_zoom_keeps_a_coast_in_view`, plus find, target and paths units on `assets/geo/world.json`), and YAML `15_globe.yaml` (Gate 2, VQA). Prove the tests with a pasted spike port, then restore the stub.
2. p3g-key-check: the `toon/preflight.py` stub (key report per script for open-pr; T2 flag text), the workflow test (pattern: `tests/test_weekly_sprites.py`), and YAML `16_key_check.yaml` (depends on p3g-sprites; paths `.github/workflows/weekly_scripts.yml` and `pipeline/visuals/toon/preflight.py`; Sec review).
3. Layout and effects: constants from spike render.py lines 60 to 175 (minus the trail numbers), the new motions, stubs, unit tests, and YAMLs 17 and 18. The subject-fill minimum and the subject-in-frame rule go to p3g-layout (writer retry plan, wave 6 additions).
Session 3: scene, checks, layer and compose (sprite layer on stdin, frames capped at round(voice_s x FPS), the knock mix with `aevalsrc` at LOUDNESS_LUFS, the edge-strip check), plain captions, wire; golden plans under `tests/fixtures/toon/golden/`; YAMLs 19 to 22; the final handoff.

## Docs
- Applied here: this handoff and the task YAMLs.
- Owed at close-out (orchestrator): spec.md section 4 (TOON_RGB, SPRITE_*, TOON_FOCUS, TOON_WORLD_BOTTOM, and more in sessions 2 and 3); architecture.md section 1b (the `pipeline/visuals/toon/` module layout and the preflight job); workflow.md (Phase 3g wave 7 rows: p3g-sprites, and later p3g-globe and p3g-key-check); CLAUDE.md Status (p3g-contracts-render in progress).
- lessons.md: none.

## Evidence
- Spike code: `git archive archive/p3d-toon spike/toon` into gitignored `out/spike/` (sprites.py, key_check.py, globe.py, render.py, test_overlays.py read by line range).
- test_sprites.py against a throwaway port of the spike code pasted into the stub (then the stub was restored): 58 passed, 2 skipped (heavy). The draw tests first failed on the spike's clamp-to-edge smear, which gave the draw delta above.
- With the stub: `pytest -q tests/visuals/toon .harness/tests`: 80 passed, 70 skipped. `pytest -q tests/test_schema_toon.py tests/test_render_constants_visuals.py tests/test_pins.py`: 77 passed.
- `ruff check` on the explicit new and changed files: clean. `mypy --strict pipeline/visuals/toon/`: no issues. `python tests/docs_check.py`: passed.
- `tests/test_lock_consistency.py` fails to import locally (`tests.test_render_lock`): the stray `tests` package of lessons 2026-11-27, which this change did not cause.
