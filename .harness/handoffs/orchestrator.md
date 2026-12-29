# Handoff: orchestrator

Read this first in any session started without `LOOM_TASK`. Then read only the HARNESS.md sections named below, when needed. Keep this file current before you stop: **REPLACE the one State block, never append a new one** (a check in `.harness/tests/test_orchestrator_handoff.py` fails on a second `## State` heading or a file over 12 KB), and edit Open items. Old state goes to `orchestrator-history.md` (append-only, never read at session start) only if it is worth keeping.

## Role
You are the Stage 0 orchestrator (HARNESS.md section 10, Stage 0). Model: Sonnet. You launch task sessions, verify their work, run reviews, push, open and merge PRs and log outcomes. Never edit `.claude/` admin files (owner only, `LOOM_ADMIN=1`).

## How to run a task
1. Worktree per task branch `task/<id>` under `.claude/worktrees/`. Python: `.venv/Scripts/python.exe` in that worktree (create with `python -m venv .venv`, install `requirements.txt` and `requirements-dev.txt` only). Before launching, check `.venv/Scripts/python.exe -c "import pydantic"`; an existing venv may be empty.
2. Launch (window closes itself when the session ends):
   `cmd /c start "Loom task: <id>" powershell.exe -ExecutionPolicy Bypass -File .harness\scripts\open_task_window.ps1 -Task <id> -Model <from .harness/config.yaml> -WorkDir <worktree> -Message "<brief>"`
   From Git Bash use `powershell -NoProfile -Command` with `Start-Process powershell.exe -PassThru -ArgumentList` and wrap the script path, `-WorkDir` and `-Message` in literal double quotes (spaces in "Claude Projects" otherwise split the arguments and the window dies at once). Confirm the window exists before waiting. Without the claude PID, skip the watcher and ask the owner to say when the window closes (process queries via PowerShell can be denied).
   Brief: role, "Follow CLAUDE.md", read the task YAML and handoff, Bash one plain command per call, commit but do not push, finish the handoff including Docs.
3. One background watcher: `sh .harness/scripts/wait_task.sh <worktree> <id> <start-sha> <claude-pid>`.
4. On TASK_DONE: run ruff, `mypy --strict pipeline/`, pytest (with `LOOM_TASK=<id>`), `tests/scope_check.py task/<id> origin/main`. Then one Gate 2 review with `.harness/scripts/run_review.sh` (prompt: read `.claude/agents/reviewer.md`, the task YAML, the handoff, the diff saved to `.harness/reviews/<id>.diff`). Add a specialist review only if `specialist_reviews` paths in config.yaml match.
5. Blocking findings: write `.harness/reviews/<id>-round<N>.md`, relaunch (resume if the session's context is small, else fresh). Non-blocking notes: log them, don't chase them. **At most 2 review rounds per task.** If round 2 still has blocking findings, stop: escalate to Opus for the fix (HARNESS.md section 6) or tell the owner, never start round 3 with the same implementer. Round 2 reruns only the reviewer(s) that blocked in round 1 (Gate 2 only, or security only), unless the fix touches files outside the blocked findings, then rerun both. The round-2 reviewer gets the round-1 findings and the fix diff only (`git diff <round-1-sha>..HEAD`), not the whole task again.
6. Push, open the PR, `sh .harness/scripts/wait_ci.sh <pr>` once. Green: tell the owner it's ready. Close the task window by stopping its parent `powershell.exe`, never only `claude.exe`.
7. Close-out after merge: lessons and decisions yourself; Scribe (Haiku) window for status.yaml, workflow.md status, CLAUDE.md status, outcome log. Docs go on a `docs/*` branch, never a task branch.

## Token rules
- Terse replies; caveman style for chat, normal English for docs, commits and PRs.
- Rotate yourself after every task close-out, or at about 50% context, whichever comes first: rewrite State and Open items here. The Stop hook `context_guard.py` does this automatically at 50%: when it blocks your stop with "Context at N%", update this file and the docs it lists, commit, reply ROTATE, and it opens the replacement window. It only guards an orchestrator started with `open_task_window.ps1 -Task orchestrator` (sets `LOOM_ROLE`). Before the hook is registered, tell the owner to start a fresh session (`claude.cmd --model claude-sonnet-5-5`) and type "continue as orchestrator". Cost per turn grows with context, so earlier is cheaper.
- If the hook is not guarding you (you were not started with `-Task orchestrator`), you must rotate yourself: run `/context` at every task close-out and before launching each task, and at 50% write the State block, open the docs PR and tell the owner to start a fresh session. Do not wait to be asked.
- One watcher per task; no polling loops in your own turns.
- One Gate 2 pass per task; chase only blocking findings (round cap in step 5).
- Phase-end reviews follow HARNESS.md section 6b "Phase-end review policy": launch the full set only at its triggers, and put findings in `.harness/backlog.md`, not straight into new tasks.
- Weekly limit near (the owner says so, or a limit message appears): finish the current task's close-out, then stop. Do not start a new wave or a new review. Write the State block so the next session can resume. HARNESS.md section 10b describes the 5-hour and weekly freeze; this session only does the close-out part by hand.

## State (2026-12-29, 72nd session; read this first, it replaces all earlier State blocks)
- 72nd session (01:16): check-in cron (:13/:43) and a one-shot voice measure (08:07, 29 Dec) are set. Both are session-only, so recreate them after a rotation if the measure has not run. #488 had a handoff conflict; main merged in and pushed, waiting for CI.
- Phases 1 and 2 closed. Phase 3i open (whiteboard look B9, `docs/DESIGN.md`, plan `.harness/handoffs/p3i-plan.md`). `daily-publish` stays disabled until R17. Go-live waits for gate G3. Estimate given to the owner: daily YouTube upload early January, TikTok as a draft.
- **Decided, do not ask again:** Gemini Iapetus at 1.25x with thinking pauses; signature tune; TikTok draft is fine; run independent work in parallel.
- **Running:** p3i-scene-contracts, session 7 (`.claude/worktrees/p3i-sc`, Opus, window PID 41760). PR #488 (review-flow plan, Gate 2 approved, notes in backlog) is open: merge when CI is green.
- **First thing in a new session:** create a check-in (twice an hour) that watches scene contracts (relaunch a fresh session if it is gone with status partial, check no window exists first; if idle 15+ min kill and resume), merges green reviewed PRs (#488; never #431), and runs p3i-voice-measure after 08:00 UK 2026-12-29 by one subagent in `.claude/worktrees/gemini-voice`. This file is newest on local branch `docs/p3i-resume` in `.claude/worktrees/p3i-docs`.
- **Owner asked (2026-12-29):** focus on automated daily uploads.
- **Go-live gaps:** no publishable script is queued (hand-posted ones are parked at 9999-12-31); `sample-65s` (2026-11-23) could be published by accident (note in task 19); no script PR is open.
- **Merged:** #479 (task 32 p3i-shown-rule), #480 (voice and tune plan, tasks 23 to 31). p3i-tiktok-plan and p3i-tiktok-facts are done (PR #482, merge when green; a later reminder: TikTok sandbox upload commands, memory `remind-tiktok-sandbox`).
- **Next:** verify, review and PR scene contracts, then merge (task 19 may conflict: keep both notes); layout and checks in parallel, render with p3i-voice-contracts beside it, G2, director, p3i-workflow-tests, p3i-workflow, p3i-batch-contracts, p3i-batch, p3i-cso, TikTok, G3. Voice and tune land before G2. Layout backlog: name needs camera zoom >= 0.8, a city needs >= 40 px.
- **Asked the owner (no answer yet):** disable `weekly-scripts` before Wed 2026-12-30 06:00 UTC, else it opens a scripts PR the new flow will not use. Do not disable without a yes.
- **Gemini TTS free limit (owner's screenshot, 2026-12-29):** 3 a minute, 10,000 tokens a minute, 10 a day, reset at midnight Pacific. p3i-voice-measure is unblocked.
- **Review flow planned (2026-12-29):** one owner review of the finished video, twice-weekly private uploads (PLAN.md, PRD R27, tasks 40, 41). `daily_publish.yml` stays disabled until p3i-batch deletes it.
- **Owner owes:** TikTok: one test draft from a sandbox app, or drop TikTok automation (app review forbids personal apps). No p3i-tiktok-contracts before that.
- **Hand-made videos for 12-29 to 01-02 are all uploaded** (YouTube private, TikTok draft; the owner publishes by hand). Details: `.claude/worktrees/p3h-b9/out/week-progress.md`. Their scripts are kept out of daily publish (PR #485).
- **Hand-made videos:** builder `.claude/worktrees/p3h-b9/out/blood-falls-post/falls.py` (keep that worktree); voice via a push to `spike/gemini-voice` (never merge). Check every `docs/DESIGN.md` rule (globe, calendar, name, loop, map orientation) and run the visual-qa agent before showing the owner.
- **Context:** a session started by hand is not guarded; measure from the transcript at every close-out. Keep tool output small.
- **Window quirks:** task windows stall on any Bash command outside the launch allowlist (say so in the brief) and cannot delete files. Check transcript age under `~/.claude/projects/*worktrees-<name>` (idle 15+ minutes means a prompt); kill and resume with -SessionId.
- **Owner rules:** hands-off; notify only when a video is ready or only the owner can clear a blocker. Merge green, reviewed PRs yourself (`gh pr merge N --merge`), never to main directly, never force-push. `git push origin main|ledger` and `gh workflow run daily-publish|weekly-scripts` are denied (the owner types the dispatch with `!`).
- **Do not:** merge #431 (held for p3i-cso); dispatch `repaint` before G2; revoke shorts-uploader.
- CI takes 8 to 55 minutes. The PC is often low on memory and the reaper kills background watchers; use a CronCreate check-in. The main checkout is far behind `origin/main`: work from fresh worktrees and never touch its `.claude/settings.json`.
- Visual QA of a library task: render each set or prop with a throwaway script (`ink.frame(marks, View)`, no PIL in the venv, write PNGs with zlib) and read the frames.
- **Owed:** `docs/threat-model.md` notes (p3i-cso); stale comments and `is_respecced` in `weekly_scripts.yml` (p3i-workflow).
- **Harness facts:** in Git Bash `git show ref:path` needs `MSYS_NO_PATHCONV=1`. Reviews: `.harness/scripts/run_review.sh <prompt> <out.json>`. Artifacts from an image-decoding job are hostile. The CVE ignore (PR #406) drops at the next transformers bump. Kept worktrees hold unmerged or spike output (`docs-look-decided/out/puppet-spike` is code not in git).
- **Owner open:** TikTok Creator Rewards for 60 s videos; confirm `main` and `ledger` rulesets (CSO P1-2).

## Open items
Owner:
- The Cloudflare secrets are already set; check `gh secret list` before asking for any secret. Do not re-enable `daily-publish`: it would post publicly; go-live is the first batch run (R17).
- Approve the Phase 4 audit. Confirm the credit line text ("Narrated with a synthetic voice." after the sources line).
- Create the reusable harness skill (expand `graph-engineering` or new via `skill-creator` in an owner admin window; `~/.claude/skills` is protected) baking in the rules in HARNESS.md: caveman chat, ponytail code, model per role, rotation, one watcher, one review pass, round cap, phase-end policy, contracts-first locks, read-only reviewers, handoff Docs, Scribe close-out, $0 rule, limit pause, at most 2 parallel sessions.

Orchestrator:
- Architect task owed: `test_captions_exact.py` accepts the frame centre or `CAPTION_POS_Y`; narrow it now that p3-compose is merged.
- Clean up stale worktrees under `.claude/worktrees/`. `git worktree remove` fails on path length: retry with `\\?\`.
- Doc follow-ups not applied: architecture.md line 54 and HARNESS.md section 11 tree comment for `docs_check.py` (add handoff Docs sections, lessons entries, required headings).
- Non-blocking follow-ups live in `.harness/backlog.md` (the owner picks which become tasks).
