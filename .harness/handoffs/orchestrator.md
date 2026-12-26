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

## State (2026-12-26, 65th session, replaces all earlier State blocks)
- Phases 1 and 2 closed. Phase 3h open (plan `.harness/handoffs/p3h-plan.md`). `daily-publish` stays disabled until R17. Roadmap: https://claude.ai/artifact/NsQ87HCeD2skcvR7zbXxfp
- **Owner rules:** fully hands-off; notify only when a video is ready or only the owner can clear a blocker. Merge green, reviewed PRs yourself (`gh pr merge N --merge`), never to main directly, never force-push. `git push origin main|ledger` and `gh workflow run daily-publish|weekly-scripts` are denied (the owner types the dispatch with `!`). Look is final: cartoon, no glow (G1).
- **In flight: preview fixes** (owner approved, ruler for dates; feedback in memory `shot-preview-feedback`). Next, in order:
  1. PR #436 (`architect/p3h-preview-fixes`, contracts): Gate 2 and security approved. Merge when CI is green.
  2. Then open PRs for `task/p3h-shots-fix` (Gate 2 approved, worktree `agent-a4a145b1fe3729bf8`) and `task/p3h-director-fix` (Gate 2 and security approved, worktree `agent-aaa7eaede588acb6a`). Both pushed. `git merge origin/main` if they conflict. Merge when green **and** step 3 passed.
  3. Test render before asking the owner for anything: no frame of the new drawings has been seen. Throwaway branch with both tasks and a hand-edited antikythera shot plan (15 beats now: 35 gears, a `crack` shot for "Inside a lump of rock", ruler shots), `gh workflow run render.yml --ref <branch> -f script=queue/approved/antikythera-mechanism.json`. Check start, middle (0.5) and end (0.95) of every beat against its narration (`shots.windows` gives the times; extract frames from the mp4 artifact, local ffmpeg is allowed for stills only if the owner's exception covers it, else render.yml golden frames). Run visual QA. Watch `detail` jaggedness, the ruler end at the safe edge, real label widths.
  4. Ask the owner for one `! gh workflow run weekly_scripts.yml --ref main -f shots=true`. Do NOT merge #434 (rejected shots).
  5. Render, check, send the mp4. M3b blind test needs a script the owner has not seen.
- **Done this session:** #429, #432, #433, #435 merged. #431 p3h-cso stays a draft until the owner signs off. Scripts PRs #391 and #401 await the owner.
- **Close-out owed:** status.yaml ids p3h-shots-fix and p3h-director-fix, workflow.md rows; Docs sections of both handoffs and `p3h-workflow-a.md`; `docs/threat-model.md` P3h-4 (after #431); stale `SHOT_LINE_PX`/`SHOT_FLIP_S` comments (retire task).
- **Backlog to add:** Architect ruling on "one hundred and thirty-five" passing count 35 (match only the and-removed reading); locked regression tests listed in `p3h-director-fix.md`.
- **Sprites:** face-on-mars `pixel-grid` and `sun-beam` need new prompts in a scripts PR.
- **Harness facts:** `git -C <worktree>` works for every worktree. In Git Bash `git show ref:path` needs `MSYS_NO_PATHCONV=1`. Reuse `.claude/worktrees/p3h-look/.venv` with `PYTHONPATH=.`. Architect commits go on their own `architect/*` PR first, else the scope check fails. CI takes about 37 minutes and does not run on a conflicting PR. Reviews: `.harness/scripts/run_review.sh <prompt> <out.json>`. Artifacts from an image-decoding job are hostile. Subagents are fine; keep the PC free. Context window is 400k (`/context`), so rotate near 200k.
- Keep `.claude/worktrees/gen-check` until M3. Never touch the uncommitted `.claude/settings.json` in the main checkout. Do NOT revoke shorts-uploader. CVE ignore (PR #406) drops at the next transformers bump.
- **Owner open:** Gemini per-model limits; TikTok Creator Rewards for 60 s videos; confirm `main` and `ledger` rulesets (CSO P1-2); threat model sign-off (#431); R17 only after M3b.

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
