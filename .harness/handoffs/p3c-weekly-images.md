# p3c-weekly-images handoff

## Goal
Workflow A paints the batch in its own `paint` job and commits the paintings to the scripts PR (G4 option a).

## Status
partial, awaiting CI (shell tests are Linux-only and skip locally; needs security review).

## What changed (and why)
Only `.github/workflows/weekly_scripts.yml`:
- New `paint` job: needs validate, read-only, 30 min, checkout without credentials, downloads `weekly-scripts` to `RUNNER_TEMP/artifact`, the shared filtered copy step (text for text), uncached setup-python, hashed install. A secret-free step copies the untracked (new) scripts of `queue/approved` to `RUNNER_TEMP/new-scripts`; the one step with the two Cloudflare secrets runs `python -m pipeline.visuals.paint "$RUNNER_TEMP/new-scripts" queue/images out/paint/report.md`. Uploads `queue/images/` and `out/paint/report.md` as `weekly-images`, 3 days.
- `open-pr`: needs generate, validate, paint; `if: !cancelled() && generate and validate succeeded`. A tolerant (`continue-on-error`) download of `weekly-images` to `RUNNER_TEMP/images`, then its own step that copies `queue/images/<id>/<n>.jpg` (n 1 to 99, no leading zero) only for ids whose script this PR adds (untracked in queue/approved). Any other path, link or non-regular file exits 1 before a commit; other files in the artifact are ignored. It always `mkdir -p queue/images` so `git add` never fails without paintings. The PR body is `RUNNER_TEMP/pr_body.md`: the batch body plus a "Paintings" section with the report when it is a regular file.

Gate 2 round 1 fixes (blocking finding: old tracked paintings in the paint checkout would ship in `weekly-images` and make open-pr reject them, so no PR would open after the first painted week):
- New paint step `rm -rf queue/images` before "Paint the new scripts" (the paint argument stays the literal `queue/images`).
- `if: ${{ !cancelled() }}` on the paint upload, so a non-Flux crash keeps already-written paintings.
- open-pr refuses a symlinked `pr_body.md`.

Security round 2 fixes (Architect):
- The `rm -rf queue/images` step now runs right after checkout, before setup-python. Before, a failure in setup-python, the hashed install or Collect skipped the rm, the `!cancelled()` upload shipped the old tracked paintings, and open-pr refused them, so no PR opened.
- open-pr refuses a `pr_body.md` that is a link or not a regular file (`[ -L f ] || [ ! -f f ]`), and the body check, copy and report append now run before `git switch`/`git push`, so a refused body leaves no orphan branch on the remote.

## Decisions made
- "New script" = untracked in the clean checkout (`git ls-files --others`), with `core.hooksPath=/dev/null` env as in the commit step. No new tooling.
- `find ... ! -type d` so the id folders themselves are not flagged; a directory named `n.jpg` is caught through its contents.
- Report symlink in the artifact is skipped, not copied.
- No locked test pins the position of the rm step or the body check in open-pr (checked: test_weekly_images, test_weekly_workflow, test_weekly_hardening, workflow_rules), so both moves were made without a contract change.

## Tried and abandoned
- none

## Known risks
- Upload-artifact root with two paths: assumed to keep `queue/images/...` and `out/paint/report.md` (the same pattern generate already uses). If CI shows another layout, open-pr finds no paintings.
- If paint fails before writing anything, the upload warns (default if-no-files-found) and open-pr still opens the PR.
- Locally on Windows the `1.JPG` refusal case fails only because the filesystem is case-insensitive; Linux CI is the real check.

## Next step
Push, confirm CI is green (shell tests), security review, then merge. Owner needs the two Cloudflare repo secrets set before the next weekly run.

## Docs
Owed, outside my paths (apply at close-out):
- docs/runbook.md: the paint job, a failed paint run (PR opens on the set fallback), deleting a painting in the PR to fall back, the two Cloudflare secrets.
- architecture.md: Workflow A flow gains the paint job (generate, validate, paint, open-pr).
- docs/threat-model.md (with p3c-cso): line 49 still says the Cloudflare keys are "Not present"; add the paint job, the `weekly-images` artifact and the paint report reaching the PR body.
- Missing regression test (locked tests, so an Architect or QA-lead task): scratch repo with a tracked `queue/images/<OLD stem>/1.jpg`, run_job paint then open-pr, expect the PR to open with only the new script's paintings.
- PLAN.md section 3 and the Workflow A description at phase close-out.

## Evidence
- `LOOM_TASK=p3c-weekly-images`, tests dir preloaded as `tests`: test_weekly_images, test_weekly_workflow, test_weekly_hardening: 20 passed, 36 skipped (shell tests, Windows).
- Same files with the skipif marks disabled, run with Git Bash on Windows (fifo and symlink cases excluded): 45 passed, 1 failed (`1.JPG`, case-insensitive FS artifact). After the round 1 fixes, all three weekly files: normal run 20 passed, 36 skipped; skipif disabled (fifo and symlink excluded) 51 passed, 1 failed (the same `1.JPG` case).
- After the round 2 fixes: weekly files plus test_workflow_safety and test_workflows, normal run 76 passed, 36 skipped; the three weekly files with skipif disabled under Git Bash (fifo and symlink excluded) 51 passed, 1 failed (the same `1.JPG` case).
- actionlint not installed locally; yaml loads. ruff/mypy not relevant (no Python changed).
