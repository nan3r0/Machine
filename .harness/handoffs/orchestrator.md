# Handoff: orchestrator

Read this first in any session started without `LOOM_TASK`. Then read only the HARNESS.md sections named below, when needed. Keep this file current before you stop: **REPLACE the one State block, never append a new one** (a check in `.harness/tests/test_orchestrator_handoff.py` fails on a second `## State` heading or a file over 12 KB), and edit Open items. Old state goes to `orchestrator-history.md` (append-only, never read at session start) only if it is worth keeping.

## State at rotation (2026-12-27, 23:35; read this first, it replaces older "Next" lines)

- **In flight:** (1) PR #475 (voice, signature tune, clever-hans note): merge when CI is green. (2) p3i-scenery
  window in `.claude/worktrees/p3i-scenery` (launched 23:30): when done and committed, run checks, render every
  set, Gate 2 and visual QA, PR (check `gh pr list` first: windows have pushed against their brief), merge.
- **Owed close-out of p3i-globe (#474, merged):** status.yaml, workflow row, CLAUDE.md, after #475 merges so
  backlog.md does not conflict. Backlog: p3i-layout must zoom a city to at least 40 px (about 20x for Delhi);
  world.json's Gulf of Mexico lacks the Bay of Campeche; notes in `p3i-globe/.harness/reviews/g2.json`.
- **Next:** p3i-scene-contracts, layout, checks, render, gate G2, director, workflow, cso, G3. Voice task
  (Gemini Iapetus) and signature tune wiring must land before G2.
- **Owner:** Clever Hans version 13 is uploaded (YouTube private, TikTok draft) for the owner to publish.
  Antikythera and clever-hans are still in `queue/approved/`: mark published before go-live.
- **Context:** the guard only watches sessions with LOOM_ROLE or LOOM_TASK. A session started by hand is not
  watched: measure it from the transcript at every close-out. Keep tool output small (head, tail, grep).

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

## State (2026-12-27, 67th session, replaces all earlier State blocks)
- Phases 1 and 2 closed. Phase 3i open (whiteboard look B9, `docs/DESIGN.md`, plan `.harness/handoffs/p3i-plan.md`). `daily-publish` stays disabled until R17. Go-live waits for gate G3. Roadmap: https://claude.ai/artifact/NsQ87HCeD2skcvR7zbXxfp
- Done: p3i-plan (#449), p3i-weekly-text-tests (#448), p3i-weekly-text (#455), p3i-trace (#457), p3i-ink-fullscreen (#458).
- Done since: p3i-ink (#460).
- Done since: p3i-retire-tests (#462).
- Done since: p3i-retire-flat (#464).
- Done since: p3i-retire-painted (#466); old renderers are gone.
- Done since: p3i-library-contracts (#468).
- Done since: p3i-figure (#470).
- Done since: p3i-props (#472).
- **Next:** p3i-globe (window, .claude/worktrees/p3i-globe), then scenery, scene contracts; plan the Gemini voice task (voice Iapetus, owner 2026-12-27). Clever Hans: versions 4 (Gacrux) and 7 (Iapetus) await the owner's pick before any upload.
- **Window quirks:** windows stall on non-allowlisted Bash (kill, resume with -SessionId); they cannot delete files.
- **Hand-made videos:** the owner asks for one by hand until the renderer works. Clever Hans versions are in `.claude/worktrees/p3h-b9/out/clever-hans-post/` (keep that worktree); version 3 uses Gemini voice Gacrux at 1.25, awaiting review. Branch `spike/gemini-voice` must never merge.
- Task sessions stall on any Bash command outside the launch allowlist: say so in the brief, and check transcript age under `~/.claude/projects/*worktrees-<name>` (idle 15+ minutes means a prompt). Relaunch with `-SessionId`.
- The owner published the antikythera preview by hand on YouTube and TikTok (2026-12-27). Before go-live, take `antikythera-mechanism` out of `queue/approved/` or mark it published, so it is not posted twice.
- **No `repaint` dispatch before gate G2.** Do not merge #434. #431 (p3h-cso) is held for p3i-cso, no owner sign-off now. Scripts PRs #391 and #401 await the owner.
- **Owner rules:** hands-off; notify only when a video is ready or only the owner can clear a blocker. Merge green, reviewed PRs yourself (`gh pr merge N --merge`), never to main directly, never force-push. `git push origin main|ledger` and `gh workflow run daily-publish|weekly-scripts` are denied (the owner types the dispatch with `!`).
- CI takes about 45 minutes (job limit 75). The PC is often low on memory and the reaper kills background watchers; use a CronCreate check-in. The main checkout is far behind `origin/main`: work from fresh worktrees and never touch its `.claude/settings.json`.
- Kept worktrees hold unmerged or spike output (`docs-look-decided/out/puppet-spike` is code not in git). `gen-check` may go: M3 is replaced by G3.
- **Owed:** `docs/threat-model.md` notes (p3i-cso); stale comments and `is_respecced` in `weekly_scripts.yml` (p3i-workflow).
- **Harness facts:** in Git Bash `git show ref:path` needs `MSYS_NO_PATHCONV=1`. Reviews: `.harness/scripts/run_review.sh <prompt> <out.json>`. Artifacts from an image-decoding job are hostile. Do NOT revoke shorts-uploader. The CVE ignore (PR #406) drops at the next transformers bump.
- **Owner open:** Gemini per-model limits; TikTok Creator Rewards for 60 s videos; confirm `main` and `ledger` rulesets (CSO P1-2).

## Open items
Owner:
- The Cloudflare secrets are already set; check `gh secret list` before asking for any secret. Then R17, then re-enable `daily-publish`.
- Approve the Phase 4 audit. Confirm the credit line text ("Narrated with a synthetic voice." after the sources line).
- Create the reusable harness skill (expand `graph-engineering` or new via `skill-creator` in an owner admin window; `~/.claude/skills` is protected) baking in the rules in HARNESS.md: caveman chat, ponytail code, model per role, rotation, one watcher, one review pass, round cap, phase-end policy, contracts-first locks, read-only reviewers, handoff Docs, Scribe close-out, $0 rule, limit pause, at most 2 parallel sessions.

Orchestrator:
- Architect task owed: `test_captions_exact.py` accepts the frame centre or `CAPTION_POS_Y`; narrow it now that p3-compose is merged.
- Clean up stale worktrees under `.claude/worktrees/`. `git worktree remove` fails on path length: retry with `\\?\`.
- Doc follow-ups not applied: architecture.md line 54 and HARNESS.md section 11 tree comment for `docs_check.py` (add handoff Docs sections, lessons entries, required headings).
- Non-blocking follow-ups live in `.harness/backlog.md` (the owner picks which become tasks).
