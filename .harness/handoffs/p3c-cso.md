# Handoff: p3c-cso

## Goal
Threat model v4: STRIDE over the Phase 3c additions (Cloudflare Workers AI, paintings in the repo, the painted render path, diagram scenes, the am_liam re-pin), with file:line controls checked against `main` at 5d6e019.

## Status
done (pending owner sign-off of v4, which joins the go-live gates)

## What changed
- `docs/threat-model.md`: version 4.
  - New sections 4.11 (Cloudflare token and `paint` job), 4.12 (Cloudflare answers, prompts, paintings in the repo), 4.13 (compose with image inputs), 4.14 (overlays, diagrams, statement line), 4.15 (voice re-pin).
  - Sections 1 to 3 updated for the `paint` job, the new assets and boundaries.
  - Stale references fixed in 4.1, 4.2 and 4.5 (`compose.py`, `captions_ass.py`, `render.yml`, `weekly_scripts.yml`). The false 4.5 line "`on_screen_text` is not rendered" is replaced by P3c-1.
  - Section 5: the Phase 3 seeds mapped to closed or open. Section 6: ranked gaps P3c-1 to P3c-7. Section 7: items 9 to 11 (Cloudflare, paintings, going private).
  - The header says which sections were re-checked; 4.3, 4.4 and 4.6 to 4.10 keep 3.1 references and were not re-checked.

## Decisions made
- **Environment secret limited to `main` for Cloudflare: not worth it now (P3c-4, low).**
  - It is free on GitHub Free for a public repo, but it only stops P1-1 (a branch run reading the token).
  - The token's worst case is a used-up daily allocation with no bill.
  - Until P1-2 closes, `main` is the same door.
  - It needs an Architect task, because `ENVIRONMENT_JOBS` is locked to `youtube` (`tests/test_workflow_safety.py:251`). It is only worth doing together with `GEMINI_API_KEY`.
- P3c-1 is the only new finding that blocks go-live: the PR body no longer shows everything that is published.
- I wrote the image-prompt row as built: prompts are not in the PR body (`batch.py:345-346`), unlike `p3c-plan.md:75` and the task notes. I accepted that, because the paintings themselves are in the diff.

## Tried and abandoned
none

## Known risks
- I took the slice 1 seed list (visual data caps, ASS escaping, art assets) from the task YAML and v3.1 section 5, not from the old p3-cso handoff, which I did not read.
- A few claims could not be checked from the repo:
  - Whether a job timeout counts as cancelled for `upload-artifact`'s `!cancelled()` condition.
  - GitHub's plan rules for environments in private repos.
  - The Cloudflare permission names for Workers AI.
  They are written as owner checks (section 7) or accepted residuals.
- The FFmpeg probing risk (P3c-3) is described generically. I did not check the runner's FFmpeg version or its demuxer rules.

## Next step
- Owner reviews and signs off v4 (it replaces the pending 3.1 sign-off), including section 7 items 9 to 11.
- The orchestrator logs P3c-1 to P3c-7 in `.harness/backlog.md` and opens a task for P3c-1 now (a go-live blocker):
  - `batch.py` shows each scene's `on_screen_text` as a code span.
  - validate caps it with a new constant.
  - The exact check reads its numbers.
  - Locked tests first.
- Proposed tasks:
  - P3c-2: give the paint report a character budget.
  - P3c-3: `plan_shots` skips symlinks and non-JPEG paintings, or compose forces `-f image2`.
  - P3c-4: optional `weekly` environment.
  - P3c-5: bind the image tree id in the claim.
  - P3c-6: runbook Cloudflare section.
  - P3c-7: escape or refuse the count-up suffix.

## Docs
- `docs/threat-model.md`: done (v4).
- `docs/runbook.md`: owed (P3c-6). It has no Cloudflare steps yet, though G3 promised them. Needed: token creation and scope, rotation, the quota and its reset, deleting a bad painting, a prompt edit not repainting, and removing an image from public history (GitHub Support, since PR refs keep commits).
- `CLAUDE.md` status line: p3c-cso done; threat model v4 pending owner sign-off (replaces the v3.1 sign-off item).
- `.harness/backlog.md`: rows P3c-1 to P3c-7 with severities.
- `.harness/handoffs/p3c-plan.md`: line 75 says the PR body shows prompts, but as built it does not. Note this at close-out.

## Evidence
- Read-only review with Grep and Read. No tests run: docs-only task, no Bash available.
- Files checked:
  - `pipeline/visuals/flux_cf.py`, `paint.py`, `router.py`, `overlays.py`, `diagram.py`
  - `pipeline/render/compose.py`, `pipeline/render_one.py`, `pipeline/script/validate.py`, `pipeline/script/batch.py`, `pipeline/constants.py`, `pipeline/voice/kokoro.py`
  - `.github/workflows/weekly_scripts.yml`, plus spot checks in `daily_publish.yml` and `render.yml`
  - `tests/workflow_rules.py`, `tests/test_weekly_images.py`
