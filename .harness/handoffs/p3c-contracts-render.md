# Handoff: p3c-contracts-render (Architect, test_author)

## Goal
Lock the painted render side of Phase 3c (task YAML `06_contracts_render.yaml` with the re-plan overrides of 2026-12-01): constants from G2 and G2b, stubs with docstring contracts for overlays.py, paint.py and router's shots, tests for overlays, paint and compose, retire the host tests, rewrite the router and render_one tests, relax the weekly workflow tests, and commit the approved stills.

## Status
done (split). The session ran out of turns (max_turns 45), so the rest moved to a new task, p3c-contracts-render-rest (`06c_contracts_render_rest.yaml`): the router and render_one test rewrites (p3c-router-paint) and the weekly workflow tests (p3c-weekly-images). Both of those implementers now depend on it. Everything that waves 8 and 9 need (p3c-overlays, p3c-compose-stills, the new p3c-compose-motion, p3c-paint) is in this task.

## What changed
- `pipeline/constants.py`: a "Painted render" block. IMAGES_DIR "queue/images" (1-based scene numbers), KB_UPSCALE 4, IMAGE_FIT "crop", TRANSITION "zoomin", TRANSITION_S 0.5, SHOT_MIN_S 1.5, the C1 chained camera (CHAIN_OPEN_ZOOM 1.0, CHAIN_END_ZOOM 1.25, CHAIN_SURGE 0.6, with the easing formula in the comment), the motion layer numbers (FOG_*, RIPPLE_*, PARTICLE_*), the O1 overlay layout and colours (OVERLAY_*), and the O2 iris (IRIS_*). Values come from p3c-motion-spike as run and the owner's G2b answers in p3c-replan-animation.md.
- `pipeline/visuals/router.py`: new stubs only. `Reveal` and `Shot` frozen dataclasses (the type behind compose's `shots`) and `plan_shots(script, timings, images)`, which raises NotImplementedError. The live `build_scenes_ass` is untouched, so the current render never hits a stub.
- `pipeline/visuals/overlays.py` (new stub): `Palette`, `PAINT_PALETTE`, `count_up_events(kind, value, start, end, *, pos, font_size, palette)` (p3c-diagram reuses it with its own palette) and `overlay_events(kind, label, value, start, end, *, palette)`.
- `pipeline/visuals/paint.py` (new stub): `paint_batch(scripts, images_dir) -> list[Flag]` and `main(argv)` (SCRIPTS_DIR IMAGES_DIR REPORT_MD).
- New tests:
  - `tests/visuals/test_overlays.py` (p3c-overlays): count-up never goes down and ends on the shown value (counter with commas, `$`, unit; timer m:ss; percent), steps do not overlap, palette and position, size kept when it fits and shrunk when not, top zone placement and drift, the widest label (24 × "W") fits the safe width, model text never becomes a tag, determinism.
  - `tests/visuals/font_widths.py`: advance widths read from `assets/fonts/Montserrat-Bold.ttf` with stdlib `struct` (lessons.md 2026-11-26). W is 1.163 em, ascent plus descent 1.219 em.
  - `tests/visuals/test_paint.py` (p3c-paint): one call per prompt, files at `<id>/<n>.jpg`, a failure skipped and flagged, quota stops at once and flags the rest, the batch cap, no call without prompts, no image bytes in output, the CLI.
  - `tests/render/test_compose_stills.py` (p3c-compose-stills): the `shots` contract in the module docstring; images as `-i` inputs and never in the graph, bad shot times and missing images refused before FFmpeg, no shots keeps today's arguments, timeout. Heavy acceptance on synthetic paintings: frame count, picture changes on time, the C1 zoom measured from a white square's width against the formula, pan direction.
  - `tests/render/test_compose_motion.py` (new task p3c-compose-motion, all heavy): each motion layer changes pixels against the same render without it, ripples leave the calm top alone, the O2 reveal darkens the corner once settled, keeps the number clear and leaves with its scene; acceptance times a 90 s, 8-shot render with every layer against RENDER_BUDGET_S using the committed paint-demo stills.
  - `tests/render/stills_kit.py`: synthetic paintings and pixel reads for those two files.
  - `tests/test_render_constants_paint.py` (runs on main now): the approved values and their invariants.
- Deleted the host tests: `tests/visuals/test_character.py`, `test_host_lipsync.py`, `test_cards.py`, `test_charts.py`, `tests/test_lipsync_wiring.py`, `tests/voice/test_levels.py`. Removed the host and DATA_PANEL rows from `tests/test_render_constants_visuals.py`.
- `queue/images/paint-demo/1.jpg` to `6.jpg` (spike stills s/1, 2, 3, 5, 6, 7) and `queue/images/sample-65s/{1,2,3,5,6,7}.jpg` (a/ same numbers). Each one's sha256 prefix matches `flux.json` of run 46175815740, and each paint-demo prompt matches the fixture's `image` text word for word. Top zone, so never a `_mid` still. Logged in `assets/LICENSES.md`, new "Paintings" section.
- Task YAMLs: `10_compose_stills.yaml` notes say it was split; new `10b_compose_motion.yaml` (p3c-compose-motion, compose.py, after compose-stills); new `06c_contracts_render_rest.yaml` (p3c-contracts-render-rest); `12_router_paint.yaml` now depends on p3c-compose-motion and p3c-contracts-render-rest, `14_weekly_images.yaml` on p3c-contracts-render-rest.
- PRD.md R20.3 and R20.4 rewritten for paintings (host retired), new R20.6 (paint batch). workflow.md: their test map rows and wave 9b.

## Decisions made
- **compose-stills is split** (allowed by the YAML): stills, F1, K1, C1 and T1 in p3c-compose-stills; motion layers and the O2 iris in p3c-compose-motion. Both edit compose.py, so they run one after the other; their test files are disjoint.
- **`Shot` lives in router.py**, because compose.py is not in this task's paths and the router produces shots. compose imports it. The locked tests pin its fields (image, start, camera, motion, zoom, reveals), so p3c-router-paint must keep them. router.py itself is not locked, since p3c-router-paint edits it.
- **A shot has a start, not an end.** It runs to the next shot's start and the last one to the voice's end, which compose reads from the wav. That keeps the video exactly the voice's frame count without the router knowing the voice length.
- **The zoom is a Shot field** set by the router (every painted script chains), so the router test can pin the carry-over and the compose test the numbers it receives. C0 zooms (PAINT_PUSH_ZOOM and the rest) are not added: no painted script uses them.
- **The compose tests pin numbers by pixels**, not by graph text: the zoom from a white square's measured width against the C1 formula, the cut timing from the shot colours, pan direction from the square's centre.
- **Text fit is measured from the font file** by a stdlib reader in the tests, not guessed (lessons.md 2026-11-26).
- **Images use 1-based scene numbers** (as the spike stills and the IMAGES_DIR comment); Flag.scene stays 0-based, as in batch.py.
- **No new lock entries.** `tests/**` and constants.py are already locked; the stubs are implementer files.

## Tried and abandoned
- A fake Cloudflare token in test_paint.py to check that it never reaches output: the commit secret scan flagged it, and renaming it to dodge the scan was refused as working around a safety control. Dropped: with `generate_image` faked, paint.py never sees the token, so the test checked nothing. The token rule stays tested in `test_flux_cf.py`.
- A uniform em width for the fit tests: any uniform width large enough for "W" shrinks every normal label below the approved 60 px. Replaced by per-glyph widths from the font.

## Known risks
- **The heavy tests have never run.** FFmpeg is not installed locally (by rule). Pixel thresholds (the 0.2 mean difference for sparse particles, the 4% zoom tolerance, the dark-corner bound) are estimates. If one is wrong against a correct implementation, the implementer writes CONTRACT_CHANGE.md with the CI numbers.
- **The overlay label size** is the approved 60 px only while the label fits. A 24-character label of wide letters shrinks to about 33 px.
- **Flux output licence** is noted for p3c-audit to confirm (the model is Apache-2.0).
- **Repo size**: about 5.4 MB of stills added.
- **Two locked statements on the C1 progress** now agree (constants.py comment and the compose test both say the clip's progress, the shot plus half a transition each side).

## Next step
1. Orchestrator: once this branch is merged, add p3c-contracts-render to `done`. p3c-overlays, p3c-compose-stills and p3c-paint can then launch, and p3c-contracts-render-rest (an Architect session) can run alongside them, since its paths (tests, YAMLs, PRD, workflow) do not meet theirs.

p3c-contracts-render-rest covers:
1. Rewrite `tests/visuals/test_router.py` for p3c-router-paint (already listed under it): `scene_spans` with no intro or outro (scene 0 from 0, the last to `timings[-1].end`, contiguous); `plan_shots` (a scene without an image or file extends the shot before; the first painting from 0; SHOT_MIN_S; every shot zoom `(CHAIN_OPEN_ZOOM, CHAIN_END_ZOOM)`; a percent overlay gives a Reveal on its shot; `[]` for no paintings or a non-painted template); `build_scenes_ass` with overlays only for a painted script and the flat sets with overlays for the fallback; no host events.
2. Rewrite `tests/test_render_one_visuals.py`: render_one finds `IMAGES_DIR/<id>`, passes `router.plan_shots` to compose as `shots`, stops calling voice levels; heavy acceptance renders sample-65s and paint-demo (M1) with golden frames and the budget.
3. Relax `tests/test_weekly_workflow.py` and `tests/test_weekly_hardening.py` for a `paint` job (Cloudflare secrets only) and `IMAGES_DIR/<id>/*.jpg` in the PR; new `tests/test_weekly_images.py`; list all three under p3c-weekly-images.

## Docs
- Applied: PRD.md R20.3, R20.4, R20.6; workflow.md test map rows and wave 9b; assets/LICENSES.md Paintings section; task YAMLs 10, 10b, 12.
- Owed at close-out: CLAUDE.md Status (contracts-render partial, compose split into stills and motion); `.harness/handoffs/orchestrator.md` State the same.
- Owed by later tasks: PLAN.md section 3 (F1 replaces the blurred fill, C1, motion layers) at phase close-out, as p3c-replan-animation lists.
- lessons.md (owed at close-out, not in this task's paths): 2026-12-01, a credential-shaped fake token went into a test, the commit secret scan blocked it, and a rename to slip past the scan was refused. Rule: never put a credential-shaped literal in a test; if the scanner flags a fake, restructure the test instead of renaming the value.

## Evidence
- Full suite without LOOM_TASK (repo `tests` preloaded as `sys.modules['tests']`): 1767 passed, 474 skipped before the docs fixes; the only failure was the docs check on the deleted test names, fixed in workflow.md. `python tests/docs_check.py`: passed.
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 37 files. `pytest .harness/tests`: 90 passed.
- Stills: sha256 prefixes checked against `out/spike-motion/paint/flux.json`, paint-demo prompts against the fixture.
- Font widths: W 1.163 em, digits 0.39 to 0.69 em, ascent plus descent 1.219 em, read from the committed TTF.
- Not run: every heavy test (CI only).
