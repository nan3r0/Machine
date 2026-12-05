# Handoff: orchestrator

Read this first in any session started without `LOOM_TASK`. Then read only the HARNESS.md sections named below, when needed. Keep this file current before you stop: **REPLACE the one State block, never append a new one** (a check in `.harness/tests/test_orchestrator_handoff.py` fails on a second `## State` heading or a file over 12 KB), and edit Open items. Old state goes to `orchestrator-history.md` (append-only, never read at session start) only if it is worth keeping.

## Role
You are the Stage 0 orchestrator (HARNESS.md section 10, Stage 0). Model: Sonnet. You launch task sessions, verify their work, run reviews, push, open PRs and log outcomes. The owner only approves the contracts PR and merges PRs. Never edit `.claude/` admin files (owner only, `LOOM_ADMIN=1`).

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

## State (2026-12-05, 42nd session, replaces all earlier State blocks)
- Phases 1, 2 and 3 are closed (2026-12-05). Owner decisions today: Phase 3 done-when evidence is the M1 renders (sample-65s 47336044746, paint-demo 47336099195) and M1b (diagram-demo 47346241028); owner watched both M1 mp4s (R22.2); R13.5 reworded to allow flagged drops (Architect ruling) and met by run 47451416305; owner read PR #286 flags on mobile; stock b-roll (Pexels, Pixabay) retired.
- Draft PR #288 `docs/p3-closeout` holds all of this: Phase 3 close-out docs (backlog rows 58, 71, 85, 87, 88 done), runbook section 8 Cloudflare, P3c-6 closed by the CSO, cadence lines in PLAN.md, R18 names threat model v4.1. Worktree `.claude/worktrees/agent-ac2ca5458df0871f7`. Owner: push, mark ready, merge.
- Owed to the CSO: threat-model.md still lists Pexels and Pixabay rows (lines about 61, 235, 236) as seeded or later work; b-roll is retired, so they can close. Runbook section 8 has four "owner to confirm" Cloudflare menu placeholders.
- `weekly-scripts` is active (Wednesday and Saturday 06:00 UTC). Owner rule O1: merge or close each scripts PR before the next run. Next: go-live steps (R17, rulesets, deny rules, F8 retention, re-enable `daily-publish` last).
- Main checkout has an uncommitted reformat of `.harness/config.yaml` (editor reflow, `profile: baseline` unchanged). Owner to keep or discard.
- I cannot run `gh workflow run` or `git push`; the owner types them as `!cmd` (no space before `!`). When this session sits in a worktree, owner `!gh workflow enable` can be refused by the worktree guard; ExitWorktree (keep) first. Push every local commit BEFORE the owner merges a PR.
- Session isolation: when this session sits in one worktree, git `-C` into another worktree is refused, and so is an owner `! git -C`. The owner pushes several branches at once from the current worktree: `! git push -u origin <branch> <branch> ...` (all worktrees share one repo). Switch worktrees with EnterWorktree `path` to verify a task.
- Architect task owed (high, in backlog.md): regression tests for fixes made under locked tests (weekly stale paintings and no orphan branch, paint report folder and sanitising and 1-based scenes, batch whitespace-only code span). Also owed: visual QA of real frames for overlays, compose-stills, compose-motion; threat model update for the paint job (with p3c-cso).
- Brief every implementer: local `ruff check .` inside a `.claude/worktrees` checkout lints nothing (pyproject excludes `.claude`), so run `ruff check <explicit files>`. CI is the only real lint check.
- Process: the owner pushes by typing `! <command>` as its own prompt (my push is denied; text with a leading "(" or sent as plain chat does not run). I open PRs with gh and run `wait_ci.sh` in the background; the system once killed a watcher for low memory, so do not restart one unless asked. If the owner clicked Update branch on a PR, merge `origin/<branch>` into the local branch in its worktree before the next push (non-fast-forward otherwise). The contracts commit goes to main on `plan/<id>` BEFORE the implementer starts; locked-test fixes go to the Architect on `plan/<id>-tests`. Round cap 2, then the Architect fixes it. Gate 2: save the diff to `.harness/reviews/<id>.diff`, run the reviewer agent, plus security-reviewer when config.yaml globs match (compose.py, batch.py, validate.py, gemini.py, workflows). docs_check needs a workflow.md status-table row for every id in status.yaml. Launch: `Agent` with `isolation: worktree`, `run_in_background`; implementer for task branches, architect for tests, YAMLs and locked files. Local pytest: a stray `tests` package in site-packages shadows the repo's; preload the repo tests dir as `sys.modules['tests']` and set `LOOM_TASK`. `scope_check.py` reads `...HEAD`, so run it from the task worktree.

## Open items
Owner:
- Push and merge each branch the orchestrator names. The Cloudflare secrets are already set; check `gh secret list` before asking for any secret. Dispatch `render.yml` for M1 (sample-65s, paint-demo) and M1b (diagram-demo) from the Actions page. Then R17 by hand, then re-enable `daily-publish`.
- Approve the Phase 4 audit. Confirm the credit line text ("Narrated with a synthetic voice." after the sources line).
- Create the reusable harness skill (expand `graph-engineering` or new via `skill-creator` in an owner admin window; `~/.claude/skills` is protected) baking in the rules in HARNESS.md: caveman chat, ponytail code, model per role, rotation, one watcher, one review pass, round cap, phase-end policy, contracts-first locks, read-only reviewers, handoff Docs, Scribe close-out, $0 rule, limit pause, at most 2 parallel sessions.
- Pin `huggingface_hub` in `requirements-heavy.txt` (outside any task's paths).
- Decide on `git push` in the global deny list (see State).
- Uninstall the stray `tests` package in global site-packages (backlog).

Orchestrator:
- Architect task owed: `test_captions_exact.py` accepts the frame centre or `CAPTION_POS_Y`; narrow it now that p3-compose is merged.
- lessons.md entries for waves 4 to 7 were not written by the Scribe (its rules forbid it). Write them: p3-charts (plain-string ASS tags), p3-cards (measure real font widths), and the `plan/<id>-tests` branch rule.
- Clean up stale worktrees under `.claude/worktrees/`. `git worktree remove` fails on path length: retry with `\\?\`.
- Doc follow-ups not applied: architecture.md line 54 and HARNESS.md section 11 tree comment for `docs_check.py` (add handoff Docs sections, lessons entries, required headings).
- Known risk: pip-audit ignores two setuptools 81.0.0 advisories and torch PYSEC-2025-194; drop the ignores when torch or torchaudio ships.
- Non-blocking follow-ups live in `.harness/backlog.md` (the owner picks which become tasks).
