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

## State (2026-12-12, 53rd session, replaces all earlier State blocks)
- Phases 1 and 2 closed. Phase 3 open. The owner will not go live until they have watched videos and are satisfied.
- **Writer length fix merged** (PR #350) and SCENE_WORDS raised to 23 (PR #353). Merged worktrees removed; `.claude/worktrees/p3g-paint-sprites` is an empty orphan folder.
- **Next, owner:** approve CI on scripts PR #351 (mechanical-turk, perytons) and merge it BEFORE the re-test, or the run writes the same two again. Then dispatch weekly-scripts between Sunday 2026-12-13 08:00 UTC and Tuesday 2026-12-15 07:00 UTC (Pacific quota day). Pass: at least 3 of 4, each 137 words and 62 s or more, 16 requests or fewer; read over-length rejections too (ceiling about 198). After it only about 2 sources stay unused: ask the owner about pausing the Wednesday run.
- Test run 49035646345 (2026-12-12) wrote 2 of 4 (134 words, minimum 137). Option D of the retry plan if the re-test still falls short.
- Roadmap page for the owner (M3 and what is left): https://claude.ai/artifact/NsQ87HCeD2skcvR7zbXxfp
- Next after the result: p3g-spec-rules-contracts (task 4 of `.harness/handoffs/p3g-writer-retry-plan.md`).
- **T8 decided go (2026-12-12):** build with the plan's writer, validate and renderer rules and the M3 pass bar (`p3g-writer-retry-plan.md`, "T8 decision folded in"; `p3g-toon-port-plan.md`).
- Keep worktree `.claude/worktrees/gen-check` until M3: its gitignored `out/spike/` holds the only frames and contact sheets.
- Owner feedback 2026-12-09 (binding for the port, memory `toon-style-not-template`): toon is an art style, not the Bloop template; every shot shows what its line says.
- Toon preview branch `preview/toon-clever-hans` is throwaway: never open a PR from it. Spike archive: tag `archive/p3d-toon`; never push a ref named spike/p3d-toon. A toon one-off needs owner approval and the CSO rules (Flux at most once per UTC day, never Wednesday or Saturday UTC).
- Go-live (R17) waits for p3g-wire, owner check M3 and a green toon render.yml on main. `daily-publish` stays disabled until after R17. Do NOT revoke shorts-uploader at Third-party access. Ask the owner to confirm the `main` and `ledger` rulesets so the CSO can close P1-2.
- Owner's agent deny rules are an uncommitted diff in the main checkout's `.claude/settings.json`. Never touch that file.
- I cannot run `gh workflow run` or `git push`; the owner types `!cmd` with no space before `!`; give pushes with `git -C "<absolute worktree path>"`.
- Process notes: Architect sessions rotate often on big test files, so ask for small turns. Locked-test fixes go to the Architect on `plan/<id>`; keep review round files out of task diffs (scope check fails).

## Open items
Owner:
- Push and merge each branch the orchestrator names. The Cloudflare secrets are already set; check `gh secret list` before asking for any secret. Then R17, then re-enable `daily-publish`.
- Approve the Phase 4 audit. Confirm the credit line text ("Narrated with a synthetic voice." after the sources line).
- Create the reusable harness skill (expand `graph-engineering` or new via `skill-creator` in an owner admin window; `~/.claude/skills` is protected) baking in the rules in HARNESS.md: caveman chat, ponytail code, model per role, rotation, one watcher, one review pass, round cap, phase-end policy, contracts-first locks, read-only reviewers, handoff Docs, Scribe close-out, $0 rule, limit pause, at most 2 parallel sessions.
- Decide on `git push` in the global deny list (see State).

Orchestrator:
- Architect task owed: `test_captions_exact.py` accepts the frame centre or `CAPTION_POS_Y`; narrow it now that p3-compose is merged.
- Clean up stale worktrees under `.claude/worktrees/`. `git worktree remove` fails on path length: retry with `\\?\`.
- Doc follow-ups not applied: architecture.md line 54 and HARNESS.md section 11 tree comment for `docs_check.py` (add handoff Docs sections, lessons entries, required headings).
- Non-blocking follow-ups live in `.harness/backlog.md` (the owner picks which become tasks).
