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

## State (2026-12-31, end of 76th session; read this first, it replaces all earlier State blocks)
- **Rotation:** 400k window, rotate at about 200k. Low memory: one task window, render or review at a time; rely on CI for the full test run. No cron or task window is running from this session.
- **Done:** looks tasks #499 to #508; #509; #510 (p3i-look-land) and its close-out #512.
- **Videos (owner, 2026-12-31):** Face on Mars old-vs-new delivered. Owner keeps both new rules (zoom only on what the narration names; real photo on a drawn easel) and prefers Sailing Stones version 2. Details, files and git state: `.claude/worktrees/p3h-b9/out/handover-2026-12-31.md`. Nothing uploaded from either trial. Mechanical Turk is due by hand on 01-01.
- **Exact next step (2026-12-31, paused at the weekly limit):** #511 is merged. Launch p3i-land-art: worktree `.claude/worktrees/p3i-land-art` (branch `task/p3i-land-art`, venv ready) is made; switch it back to that branch and fast-forward to `origin/main` first. Nothing was launched.
- **Then:** p3i-land-art, p3i-land-layout, p3i-land-checks (tasks 49 to 51, one at a time), re-render antikythera and visual QA; a task for the zoom and photo rules (constants `BOARD_ZOOM_MAX`, `BOARD_PHOTO_HOLD_S`, `BOARD_PHOTO_TILE_PX` are named in docs, not yet in code); p3i-voice-wire-tests, p3i-voice, p3i-music, p3i-voice-writer, p3i-voice-wire, voice CSO, **G2 video for the owner**; then retire-kokoro, director, workflow, batch, CSO, TikTok, G3.
- **Cleanup left:** 56 clean merged worktrees can be removed (see the handover file).
- **Ruling:** a hard colour edge between two different sets is accepted; a paper gap, a broken floor line or a cut inside one set is not. Tell visual QA.
- **ffmpeg:** auto mode blocks `ffmpeg -y`; use `-n` with new names.
- `weekly-scripts` stays disabled.
- **Owner yes (2026-12-29):** tag pauses lengthened to 1.2 s; an out-of-range take voiced once more then fail; the voice jobs may hold `GEMINI_API_KEY`.
- **Owner decided (2026-12-31):** render time accepted for now; TikTok sandbox draft test passed, automation stays; drop "Narrated with a synthetic voice." from `YOUTUBE_CREDIT_LINE` (platform AI labels cover it, keep the Sources part; the Architect updates the locked tests).
- **Local cleanup (2026-12-31):** worktree `.venv` folders were deleted except `p3h-b9` and `p3i-land-art`; rebuild from the requirements files before use.
- **Owner told, no answer yet:** blood-falls runs about 59 s under the new length model (parked, so it does not publish); G2 antikythera may go red until its loop line is a full sentence (p3i-voice-writer).
- **Full test run takes 10 to 16 minutes** (test_layout.py): run it in the background with `LOOM_TASK`.
- **Low memory kills background waiters:** run reviews in the foreground, no task watcher, use the check-ins.
- **Window quirks:** task windows stall on commands outside the allowlist or worktree (`python -c`, `ls` outside), and once on a hung command; idle 15+ minutes: find the unfinished call in the transcript, kill the window's powershell, resume with `-SessionId`. A usage-limit pause is not a rotation.
- **Orchestrator traps:** start background commands with an absolute `cd`; the scope check reads task YAMLs from `main`; widening paths goes through a docs PR first.
- **Owner rules:** hands-off; notify only when a video is ready or only the owner can clear a blocker. Merge green, reviewed PRs yourself, never #431, never to main directly. Hand-made videos: memory and `docs/DESIGN.md`; builder in `.claude/worktrees/p3h-b9`.
- **Do not:** dispatch `repaint` before G2; revoke shorts-uploader. The main checkout is far behind `origin/main`: work from fresh worktrees.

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
