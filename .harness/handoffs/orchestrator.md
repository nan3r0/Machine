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

## State (2026-12-09, 50th session, replaces all earlier State blocks)
- Phases 1 and 2 closed. Phase 3 open. Owner goal: Phase 6 standalone long-form videos (docs/longform-goal, needs push and PR if not done).
- **Phase 3g toon port is the go-live blocker** (plan `.harness/handoffs/p3g-toon-port-plan.md`, merged #326). p3g-contracts-spec (Architect, Opus): session 1 committed part 1 on `plan/p3g-contracts-spec` (caea293, handoff ee43328, not pushed; worktree `.claude/worktrees/p3g-contracts-spec`). Session 2 launched 2026-12-08 about 22:20 UTC in a visible window; its watcher was killed by low memory, so ask the owner whether the window closed, then check `git -C <worktree> log ee43328..HEAD` and the handoff Status. Then gates (ruff, mypy, light suite, harness tests, docs check, scope check), owner pushes, contracts PR.
- **Owner feedback 2026-12-09 (binding for the port, memory `toon-style-not-template`)**: toon is an art style, not the Bloop template. Every shot shows what its line says (text on props, story actions); no place the narration does not name. A one-off clever-hans render from the spike kit was rejected (lessons.md 2026-12-09); branch, 6 runs and 5 caches deleted; mp4 kept at `out/clever-hans/` (gitignored). The note is in the p3g plan for T8 and p3g-gen-check.
- Spike archive: tag `archive/p3d-toon` at e2c22e7; read spike code by SHA. Never push a ref named spike/p3d-toon. A toon one-off needs owner approval and the CSO rules: Flux at most once per UTC day, never Wednesday or Saturday UTC. `--dry` swaps real sprites for synthetic ones; replay CI failures with saved word timings.
- Phase 3e done (pauses, gap cap 1.2 s). p3f-compose-overrun and p4f-loop-line merged 2026-12-08. render.yml on main green with the compose fix (run 48122818452, paintings look).
- **Weekly-scripts runs today, Wednesday 2026-12-09 06:00 UTC**: check it fired, then read the hooks and loop lines in its scripts PR (first run with p4f-loop-line).
- Owner did 2026-12-08: agent deny rules in `.claude/settings.json` (6 prefix rules, recorded in threat model and runbook, PR #328 merged). Main ruleset exists with "require up to date" off; the threat model still lists the `main` and `ledger` rulesets as unconfirmed (P1-2): ask the owner to confirm both, then the CSO can close P1-2.
- Go-live (R17) waits for p3g-wire, owner check M3 and a green toon render.yml on main. YouTube token fresh (2026-12-07, youtube.upload only). Do NOT revoke shorts-uploader at Third-party access. `daily-publish` stays disabled until after R17.
- TikTok: posting by hand until Phase 7; owner approves the Phase 7 plan, then p7-cso-design. Bloop on TikTok: 70 views, 4 likes by 2026-12-08; on YouTube as MYIIJZW5iNw (ledger record a62ed58).
- Worktrees cleaned 2026-12-08 (10 removed). Open ones: `p3g-contracts-spec`, `state-50` (this docs branch, remove after merge).
- Backlog: sound design; account label (after the port); CSO P3c-4 optional; runbook section 8 Cloudflare placeholders.
- I cannot run `gh workflow run` or `git push`; the owner types `!cmd` with no space before `!`. The owner's `!` shell runs in my session cwd: give pushes with `git -C "<absolute worktree path>"`.
- Process notes: Scribe has no Bash; use general-purpose (haiku) for docs close-out with git. Locked-test fixes go to the Architect on `plan/<id>`. Brief implementers to run `ruff check <explicit files>`. Run `gh run download` in the background.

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
