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

## State (2026-12-26, 63rd session, replaces all earlier State blocks)
- Phases 1 and 2 closed. Phase 3h open (plan `.harness/handoffs/p3h-plan.md`): 11 shots, a Gemini director, a critic (frames to the Gemini free tier, owner accepted), blind test M3b, then go-live (R17). `daily-publish` stays disabled until R17. Roadmap: https://claude.ai/artifact/NsQ87HCeD2skcvR7zbXxfp
- **Owner rules (2026-12-25):** fully hands-off; notify only when a video is ready to review or a blocker only the owner can clear (PushNotification). Merge green, reviewed PRs yourself (`gh pr merge N --merge`), never to main directly, never force-push. `git push origin main|ledger` and `gh workflow run daily-publish|weekly-scripts` are denied. Ask Opus, not the owner. Subagents are fine, but keep the PC free: no FFmpeg, heavy tests or big local loads. Look is final: cartoon, no glow (G1).
- **Merged:** #402 to #412 and #414 (look docs, critic, act, shots-a, constants and rulings). **Open, all approved, merge on green:** #413 weekly workflow tests, #415 p3h-shots-b. Watchers die with the session: run `gh pr list` first.
- **Next, in order:**
  1. p3h-repaint: approved (both rounds), pushed as `task/p3h-repaint` (local branch `task/p3h-repaint-impl`). After #413 merges: merge main in, gates, open the PR.
  2. p3h-render: code, security and stills approved, pushed as `task/p3h-render` (7034d91, already contains #414 and shots-b). After #415 merges: merge main in, gates, open the PR. Its CI is the first real run of the text burn, JPEG sizes and the pool on Linux: read the heavy test results before merging.
  3. The owner dispatches weekly-scripts with `repaint` once p3h-repaint is on main (denied to us; send one `!gh workflow run` line and a PushNotification).
  4. p3h-workflow-a: do not launch before its locked tests land (Architect branch `architect/p3h-workflow-a-tests`: copy step, shots copy rule, validated-copy comparison, artifact binding by id or hash).
  5. p3h-shots-polish (Architect branch `architect/p3h-shots-polish`): sparkle on the lens, cause and hero inside the caption band or top bar, lab floor, crack edges. After p3h-render, before the first video.
  6. p3h-writer-slim-tests, p3h-writer-slim, p3h-cso, M3b, retire.
- **Owed by p3h-render after merge:** a render.yml run on a script with shots and painted sprites (blood-falls), visual QA of it, and the real frame time (budget assumes 3 s a locate frame).
- **Close-out owed when they merge:** status.yaml ids (tests skip on main until listed) and the Docs sections of the p3h-shots-b, p3h-repaint and p3h-render handoffs (PRD R20.6, architecture.md 46, 52, 69, 73, spec.md 136, runbook).
- **Harness facts:** `git -C <worktree>` works for every worktree; subagents with `isolation: worktree` are safe beside each other. A branch checked out in one worktree must be detached there before another can use it. In Git Bash `git show ref:path` needs `MSYS_NO_PATHCONV=1`. Implementers reuse `.claude/worktrees/p3h-look/.venv` with `PYTHONPATH=.`; WSL runs the Linux shell tests. Architect commits go on their own `architect/*` PR first, else the scope check fails. CI takes 20 to 35 minutes. Artifacts from an image-decoding job are hostile, in name and in content.
- **Autopilot:** recreate with CronCreate (7,27,47 * * * *): merge green reviewed PRs, refresh stale ones, continue the order above.
- CVE: the Makefile ignores transformers CVE-2026-145808 (PR #406); drop it at the next transformers bump. Keep `.claude/worktrees/gen-check` until M3. Never touch the uncommitted `.claude/settings.json` in the main checkout. Do NOT revoke shorts-uploader at Third-party access. Spike code is deleted at p3h-retire. Scripts PRs #391 and #401 await the owner; never merge them.
- **Owner open:** per-model Gemini limits from aistudio.google.com/rate-limit (checker `gemini-3.5-flash-lite`, shared with the director); TikTok Creator Rewards for 60 s videos; confirm `main` and `ledger` rulesets (CSO P1-2); the CSO refresh for the new key holders (p3h-cso); R17 only after M3b.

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
