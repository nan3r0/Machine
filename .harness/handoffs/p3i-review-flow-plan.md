# Handoff: p3i-review-flow-plan (Architect, Phase 3i)

## For the owner: what changes for you
- **Before Wed 2026-12-30 06:00 UTC:** `weekly-scripts` will open a scripts PR under the old rules, whose scripts
  the new flow will not turn into videos. Recommended: disable its schedule until p3i-batch merges (Actions
  tab, weekly-scripts, Disable workflow). Owner item 1.
- You no longer approve scripts. There is no scripts pull request to merge and no daily upload job.
- Twice a week (Wednesday and Saturday runs) the pipeline writes up to 4 scripts, checks them, makes voice,
  music and video, and uploads each video to YouTube as **private**, plus a TikTok inbox draft if TikTok works.
- You watch them in YouTube Studio on your phone. Keep one: publish it or schedule it. Scrap one: delete it.
  The private videos you have not scheduled are your spare days. Runbook section 12 is the routine.
- A script whose facts still fail the check after one rewrite is now dropped, with no video, instead of
  being shown to you with a warning. Say if you would rather see it.
- Refilling `sources/` by pull request stays your job, and it is now the only human check of the facts
  before a video exists.
- Instagram stays off: its API makes a Reel public at once, which would skip your review.
- A red run emails you. "sources exhausted" means refill; anything else costs only that video.
- None of this runs yet. It is built by two new tasks after the whiteboard workflow (see Next step).

## Goal
Rewrite the plan for one review of the finished video and twice-weekly bulk videos (owner, 2026-12-29): PLAN.md,
PRD.md, the runbook and the task YAMLs that assumed script approval or a daily publish job.

## Status
done (plan and docs). No code changed.

## The flow
1. `weekly-scripts` keeps its name, schedule (Wednesday and Saturday 06:00 UTC) and dispatch, so the deny
   rule on `gh workflow run weekly-scripts` still covers it.
2. generate (writer and fact checks), validate, director, paint, key check, trace and critic, as p3i-workflow
   builds them.
3. **keep**: a job with the write token and no other secret commits every validated script to
   `data/scripts/<id>.json` on the `ledger` branch. Scripts cannot reach `main` unattended: the ruleset needs a
   PR with the `check` status, a bot's PR waits for a person to approve its CI run (PRD section 7), and a bypass
   was rejected (decision 2026-11-22).
4. Per script, one at a time: voice (the only job with `GEMINI_API_KEY`), keyless render with tune and QA,
   claim on the ledger, upload to YouTube **private**, record. A reusable workflow called per script
   (fail-fast false, max-parallel 1) is suggested: job outputs of matrix legs overwrite each other.
   p3i-batch-contracts checks that environment secrets work in a called workflow. Paintings reach each
   render as a run artifact (the scripts PR carried them to `main` before); voice, image and video artifacts
   are named per script, so 4 videos do not collide on today's fixed `final-video` name.
5. TikTok, when enabled, after every YouTube record of the run: one claim job, one job that refreshes the
   token and sends each draft in turn (refresh and upload stay two steps sharing a `RUNNER_TEMP` file; a
   token never passes between jobs in a public repo; the access token lasts 2 h, so refresh at the end), one
   record job.
6. The run summary lists each video made and each script left out with the reason. No scripts PR.
7. Recovery: voice, render and QA fail before any claim, so "Re-run failed jobs" resumes just that script
   from its artifacts (kept 3 days); claim and upload share the new attempt, so the guards hold.

## What stays of pick, ledger and daily_publish
| Part | Fate |
|---|---|
| `ledger` branch, `data/published/<id>.json`, `PublishRecord` | stays; gains `data/scripts/` |
| claim before upload, bound to run id and attempt; record; release on `sent=false`; keep on unknown | stays, per script, moved into the batch |
| `youtube.py` and its guards, credit line, hashtags | stays; `YOUTUBE_PRIVACY` becomes `private` |
| `pick.py`, due dates (`publish_after` as a pick rule), the daily cron | go with p3i-batch |
| `daily_publish.yml` | disabled until p3i-batch deletes it |
| `render.yml` | stays for one script by hand (G2, G3) |

## Never uploaded twice
- Each upload is claimed on the ledger before any byte is sent; the upload refuses a claim from another run or
  attempt; a record with a video id is never changed; an unknown outcome keeps the claim and fails red.
- A batch uploads only scripts it wrote in that run, and validation refuses an id already on `main` or the
  ledger. So a kept claim blocks only its own script and no later run picks it.
- Source choice reads `main`'s `queue/` and the ledger's `data/scripts/`, so the next run does not rewrite the
  same mystery.
- Nothing uploads from `queue/approved/`: the hand-posted scripts and `sample-65s` cannot go out (task 19's
  sample note is void).
- Runs never overlap (concurrency group stays). TikTok keeps its own claims in `data/tiktok/`.

## Free limits
| Limit | Batch of 4 | Verdict |
|---|---|---|
| Gemini TTS: 3 a minute, 10 a day (midnight Pacific) | 4 requests, at most 4 retries = 8; requests at least 21 s apart (`TTS_REQUEST_GAP_S`) | fits; 5 a batch would hit 10 exactly |
| TTS 10,000 tokens a minute | one narration of about 200 words a request, one request per 21 s | fits |
| Writer 20 a day | 8 calls, 16 HTTP requests with retries | fits; 5 a batch would hit 20 |
| TikTok 5 pending in 24 h | at most 4 drafts a run, runs 3 to 4 days apart | fits if you clear drafts |
| Render job time (a budget, not a measurement) | drawing budgeted at about 3.7 s a frame on 4 cores (p3i-plan): about 30 minutes for 65 s of video, 42 for 90 s, plus install (about 10), transcription and compose (`RENDER_BUDGET_S` 300 s covers compose only). Serial, 4 videos take about 3 hours | fits GitHub's 6 h job limit, but today's 60 minute timeout is tight for a long script: p3i-batch-contracts sets it from p3i-render's measured time. Public repo, minutes not metered |
| YouTube uploads 100 a day | 4 | fits |
A run starts at 06:00 UTC (22:00 Pacific the day before) and lasts about 3 hours, so it crosses the 08:00 UTC
reset and its TTS requests can land on either Pacific day; it still sends at most 8. Hand runs that use the TTS
(G2, p3i-voice-measure) avoid Tuesday, Wednesday, Friday and Saturday, as runbook section 5 says for the writer.

## Owner
1. **Time-critical:** `weekly-scripts` fires Wed 2026-12-30 06:00 UTC and opens a scripts PR under the old rules.
   Merging it spends sources on scripts the new flow will not read (only new batch scripts get videos).
   Recommended: disable the schedule until p3i-batch merges (Actions tab, weekly-scripts, Disable workflow).
2. **Yield:** past runs wrote 3 of 4 and 2 of 4 scripts, before director, critic or voice failures. Two batches
   may give about 5 videos a week, not 7 plus spares. Recommended: watch the first batches; if yield stays low,
   add a third run on a free Pacific day (Sunday or Monday), which fits both limits.
3. Yes to deleting the locked tests of `daily_publish.yml` and `pick.py`, and to widening `SECRET_JOBS` for the
   batch's voice and upload jobs (p3i-batch-contracts).
4. Fact flags now drop the script (decision above). Overrule if you want them.

## What changed (and why)
- `PLAN.md`: changes block, section 1 (human input, platform table: YouTube private, Instagram deferred,
  TikTok), section 2 (both diagrams), section 3 rows, section 4 batching caveat, section 5 outcome, section 6
  points 5 and 6, section 7 (Workflow A rewritten, review routine, never uploaded twice, Workflow B retired),
  section 8, sections 9 to 12.
- `PRD.md`: summary, goals, non-goals, notes on R10, R11, R12, R13, Phase 4 (R14 to R16), R17 and R18
  reworded, R26.2 and R26.3 note, new R27 (review flow), two decisions of 2026-12-29, open questions (TTS limit
  answered, schedule pause, yield).
- `docs/runbook.md`: title and intro, section 2 note per script, section 3 (a kept claim blocks one script),
  section 5 (sources, no PR), section 7 (no same-day re-run), section 11 (drafts per batch, caption from the
  YouTube description, skipped drafts), new section 12 "Review day".
- New tasks `40_batch_contracts.yaml` (p3i-batch-contracts, architect) and `41_batch.yaml` (p3i-batch,
  implementer).
- Edited: 19 (appended block: sample note void, no new PR features), 20 (PR kept only until p3i-batch),
  21 (depends on p3i-batch; covers unreviewed model text reaching the upload), 25 (no daily_publish tests;
  `TTS_REQUEST_GAP_S` before the retry), 29 (render.yml only), 30 and 31 (daily_publish.yml dropped),
  35, 37 and 38 (retargeted to the batch, 35 depends on p3i-batch, one token refresh a run, O-TT1 settled as
  skip; 36 needs no change).
- Superseded notes at the top of the workflow parts of `p3i-voice-plan.md` and `p3i-tiktok-plan.md`, which
  tasks 25, 29, 30 and 35 to 37 read as context.

## Decisions made
- New pair p3i-batch-contracts and p3i-batch instead of growing 19 and 20: those already carry the whiteboard
  jobs and run before it; the batch needs p3i-voice-wire too.
- Order: G2 (render.yml) and director as before; p3i-workflow-tests, p3i-workflow, then p3i-batch-contracts,
  p3i-batch, p3i-cso, then TikTok tasks. G3 stays clever-hans via render.yml. Go-live (R17) is the first batch
  run by hand.
- Scripts live on the ledger, not `main`.
- Fact flags fail closed; style flags do not.
- Batch size stays 4: the free limits allow no more with retries.
- Instagram deferred; TikTok token refreshed once a run.
- A failed voice, render or QA step is resumed by "Re-run failed jobs" for that script only; a failed or
  unknown upload is not retried (the claim guards it), and a whole batch is never re-run on the same TTS day.

## Tried and abandoned
- Folding the batch into task 19: scene-contracts is editing it on its own branch, and the task says keep that
  edit short.
- Committing scripts to `main` by bot PR: CI never runs on a `GITHUB_TOKEN` PR, so the required check blocks it.
- A matrix over scripts with outputs: matrix legs overwrite each other's outputs.
- 5 scripts a batch: hits the TTS and writer daily limits exactly, and TikTok's 5 pending.

## Known risks
- Unreviewed model text (title, description, tags) reaches the upload; it goes out private and the owner's
  watch is the only gate. p3i-cso covers it.
- 4 serial videos take about 3 hours on the drawing budget; if p3i-render measures slower, the batch may need
  2 render jobs in parallel (TTS spacing is in the voice step, not the render).
- A source whose script always fails the fact check is used once and lost; one whose script fails validation
  is retried every run, as today.
- Yield may fall short of 7 a week (Owner 2).
- A reusable workflow may not get environment secrets as assumed; p3i-batch-contracts checks before choosing.
- TikTok still waits on one sandbox test draft (O-TT2); the YouTube path does not.
- task 19 merge: scene-contracts adds a block to the same `notes:` a few lines above mine. If git conflicts,
  keep both blocks.

## Next step
1. Orchestrator: give the owner the "For the owner" section and Owner items 1 to 4; item 1 before Wed 06:00 UTC.
2. After p3i-scene-contracts merges, merge this branch (conflict in 19: keep both).
3. Task order unchanged up to p3i-workflow; then p3i-batch-contracts, p3i-batch, p3i-cso, the TikTok track.

## Docs
Done here: PLAN.md, PRD.md, docs/runbook.md, task YAMLs 19 to 21, 25, 29 to 31, 35 to 38, 40, 41.

Owed, outside my paths (apply at close-out or in p3i-scene-contracts' successor):
- **spec.md**: section 5 (secrets): the batch voice job holds `GEMINI_API_KEY`, the batch upload job the
  `youtube` environment, `daily_publish.yml` goes; numbers: `TTS_REQUEST_GAP_S` 21, TTS limit 3 a minute and
  10 a day, `YOUTUBE_PRIVACY` private; data model: `data/scripts/<id>.json` on the ledger; Workflow B row retired.
- **architecture.md**: section 1 and the flows: Workflow A runs through to private upload, Workflow B retired,
  the ledger holds scripts; decision rows "merge is approval" (D2) and "daily publish" superseded by the
  2026-12-29 review flow; weak points: unreviewed text to upload, yield.
- **workflow.md**: module order and criterion map rows for R27 (40, 41), R13, R14 and R16 marked superseded
  at p3i-batch; status rows for p3i-review-flow-plan.
- **CLAUDE.md** Status: review flow planned (tasks 40, 41), daily publish retired, no script approval.
- **docs/threat-model.md**: p3i-cso (21) now covers the batch.
- **.harness/status.yaml**: p3i-review-flow-plan done.
- **orchestrator.md**: State block (owner items, task order). Remove "then re-enable `daily-publish`" from
  Open items: enabled before p3i-batch, it would publish `sample-65s` (due since 2026-11-23) as public.

## Evidence
- Read: task YAML, orchestrator handoff, PLAN.md, PRD.md, runbook, p3i-plan, p3i-voice-plan, p3i-tiktok-plan,
  tiktok facts (pending cap 5 per 24 h, HTTP 403), daily_publish.yml, pick.py, weekly_scripts.yml job list,
  constants (SCRIPTS_PER_BATCH 4, RENDER_BUDGET_S 300, YOUTUBE_PRIVACY public, director and critic on the
  checker model), sources.py (used sources from queue/), the queue (all 7 approved scripts parked at
  9999-12-31 plus sample-65s), and the p3i-sc branch diff (it edits only 18 and 19 in `.harness/tasks`).
- `pytest .harness/tests -q` (with the p3i-sc venv; this worktree's venv has no pytest): 90 passed. `python tests/docs_check.py`: passed. No code changed, so the main suite was not run.
