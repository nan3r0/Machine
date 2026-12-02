# Handoff: p3c-contracts-render-rest (Architect, test_author)

## Goal
Finish the painted render contracts split from p3c-contracts-render: rewrite the router and render_one tests for p3c-router-paint, and lock the Workflow A paint job for p3c-weekly-images (relax the two weekly workflow tests, add tests/test_weekly_images.py).

## Status
done

## What changed
- `tests/visuals/test_router.py` (p3c-router-paint), rewritten:
  - scene_spans with no intro or outro (Hypothesis): one span per scene, scene 0 from 0, the last to `timings[-1].end`, contiguous, and scene k at its first word. A word count mismatch raises.
  - plan_shots: one chained shot per painting (zoom `(CHAIN_OPEN_ZOOM, CHAIN_END_ZOOM)`), camera and motion with defaults; a scene with no prompt or no file extends the shot before; the first painting found shows from 0; a short shot keeps the painting before; a percent overlay gives a Reveal on the shot holding its scene, a counter or timer none; `[]` for no prompts, no files, no folder and the chart and steps templates. A Hypothesis property checks order, SHOT_MIN_S in both directions, and that a painting is skipped only when it has to be.
  - build_scenes_ass(..., painted=True) gives only the overlay events; painted=False gives the DEFAULT_SET[template] set in every scene plus the same overlays, past the last word by SCENE_TAIL_S. overlays.overlay_events and art.load_set are faked through their modules.
  - character, cards, charts and voice.levels no longer import.
- `tests/test_render_one_visuals.py` (p3c-router-paint), rewritten. render_one asks plan_shots for `IMAGES_DIR/<id>` and passes that same list to compose as `shots`. build_scenes_ass gets `painted=bool(shots)`, with both the fallback and the painted case covered. The heavy acceptance renders sample-65s and paint-demo from the repo root with their committed paintings and checks QA and RENDER_BUDGET_S. It needs at least IMAGES_PER_VIDEO[0] shots, writes golden frames, and takes the strip across the first picture change (`shots[1].start`).
- `tests/workflow_rules.py`: SECRET_JOBS allows CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID for (weekly_scripts.yml, paint).
- `tests/test_weekly_workflow.py`: four jobs exactly (generate, validate, paint, open-pr), paint read-only, open-pr needs all three, open-pr's run adds IMAGES_DIR and never runs paint or batch code. `test_two_jobs_split_secret_from_write` is renamed `test_jobs_split_secrets_from_write`.
- `tests/test_weekly_hardening.py`:
  - The job set is four.
  - Each download goes to its own folder: `weekly-scripts` to RT/artifact, `weekly-images` to RT/images. This also covers paint.
  - Paint brings scripts in with the shared filtered copy step before any pipeline code.
  - `run_open_pr` is now `run_job(tmp_path, repo, job)`, with a fake `python` beside the fake `gh`.
  - The PR body file must sit in the temp folder and keep the batch body.
- New `tests/test_weekly_images.py` (p3c-weekly-images):
  - Paint job: secrets, hashing, no cache, upload.
  - open-pr's `if:` runs it after a failed paint but never after a failed generate or validate, and the images download tolerates a missing artifact.
  - Shell tests (CI): paint gets a scripts folder with only the new script. open-pr commits the new script's paintings and appends the paint report to the body, and still opens the PR with no images artifact or with a report only. It refuses 12 bad painting paths and links, folders and fifos, and ignores other planted files.
- Task YAMLs:
  - `12_router_paint.yaml` notes now carry the interfaces the tests pin (router.py is not locked): the signatures, the SHOT_MIN_S reading and the calls made through their modules.
  - `14_weekly_images.yaml` notes give the full job layout. Its `tests` now list all three weekly files, and max_turns goes from 25 to 30.
- PRD.md: R20.1 (no host or cards), R20.2 rewritten (spans and shots), R20.5 (sample-65s and paint-demo), R20.6 (paint job, PR contents, opens on paint failure), R13.2 (Cloudflare secrets only in paint). workflow.md test map rows R13.2, R19.1 to R19.3, R20.1 and R20.2, R20.5 and R20.6.

## Decisions made
- **`build_scenes_ass(script, timings, *, painted: bool)`.** render_one already knows from plan_shots whether any painting exists, and a flag is the least the router needs. A diagram script gets `[]` shots, so painted=False and p3c-router-diagram routes it.
- **SHOT_MIN_S reading** (the docstring allowed two): walk the paintings forward. A change is skipped when it comes less than SHOT_MIN_S after the last kept shot start, or less than SHOT_MIN_S before the last word's end. The painting before it holds, as the docstring says.
- **The fallback test uses a story script.** Chart and steps go to p3c-router-diagram, so a router-paint test on them would break later.
- **Images in open-pr fail closed.** An unexpected path under queue/images, an id whose script this PR does not add, or a non-regular file makes the job exit non-zero before any commit, the same as the script copy. Other files in the images artifact are ignored. No size cap in the shell step: it would copy a number out of constants.py, and flux_cf already caps the image.
- **The weekly tests are listed under p3c-weekly-images** (as the YAML asked), so they skip on main until that task is done. The current workflow is unguarded until then, but it can only change through that task.
- **Paint must paint only the batch's new scripts.** Pointing it at queue/approved would repaint sample-65s and every earlier painted script and burn the 56-image cap. The paint shell test pins it.

## Tried and abandoned
- Relaxing the weekly tests to "paint optional" and leaving them unlisted, so they kept guarding main: subset checks let a missing or misplaced paint job pass. Dropped for exact pins listed under the task.

## Known risks
- **The weekly files are skipped on main until p3c-weekly-images is done.** Their checks that reach beyond weekly_scripts.yml still run elsewhere: `rules.directory_problems()` (every workflow file) in test_daily_publish_workflow.py and test_weekly_audit_workflow.py, and the hashed lock in test_lock_consistency.py and test_ci_lock_resolve.py. No other always-running test pins the weekly job layout (test_workflow_safety.py uses its own fixture). `queue/images/*.jpg` is not gitignored.
- **The shell tests have never run.** They need bash and git on Linux (they skip on Windows), and the heavy render test needs CI too. If one is wrong against a correct workflow, the implementer writes CONTRACT_CHANGE.md with the CI output.
- The router tests passed against a scratch reference implementation (not committed), except the module deletion checks, which need the real deletion. The render_one and weekly structure tests fail only on the missing implementation (`levels=` passed, no paint job).
- `run_job` ignores step `if:`, so open-pr's image copy step must cope with a missing artifact on its own. The 14 notes say so.
- The heavy acceptance compares compose time for a 72 s narration against the 90 s budget unscaled, which is a slightly looser check.

## Next step
1. Orchestrator: merge, add p3c-contracts-render-rest to `done`. p3c-router-paint can launch once p3c-overlays, p3c-compose-motion and p3c-validate-images are done; p3c-weekly-images once p3c-paint and p3c-batch-images are done.
2. p3c-weekly-images needs its security review and the runbook update (below).

## Docs
- Applied: PRD.md R13.2, R20.1, R20.2, R20.5, R20.6; workflow.md test map rows; task YAMLs 12 and 14.
- Owed at close-out: CLAUDE.md Status (contracts-render-rest done) and `.harness/handoffs/orchestrator.md` State.
- Owed with p3c-weekly-images (not in its paths): docs/runbook.md, the paint job, a failed paint run (PR opens on the set fallback), and deleting a painting in the PR to fall back. Also architecture.md Workflow A flow gains the paint job.
- Owed at phase close-out: PLAN.md section 3 and the Workflow A description (paint job), as p3c-plan lists.
- lessons.md: none new.

## Evidence
- Full suite without LOOM_TASK (`tests` and `.harness/tests`, repo `tests` preloaded as a namespace package because another `tests` package shadows it locally): 1824 passed, 547 skipped.
- `LOOM_TASK=p3c-router-paint`: test_router 20 failed, 1 passed (NotImplementedError, the `painted` keyword, the modules still present); the same file against the scratch reference: 16 passed, 5 failed (module deletion only). test_render_one_visuals: 2 failed on `levels=`, 2 heavy skipped.
- `LOOM_TASK=p3c-weekly-images`: 11 failed (no paint job yet), 57 passed, 36 skipped (shell tests, Windows).
- `python tests/docs_check.py`: passed. `ruff check .`: clean. No pipeline code changed, so mypy is unchanged.
