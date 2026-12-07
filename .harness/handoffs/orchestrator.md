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

## State (2026-12-07, 45th session, replaces all earlier State blocks)
- Phases 1 and 2 closed. Phase 3 open: owner rejected the M1 paintings as static. Owner goal: Phase 6 standalone long-form videos (docs/longform-goal, needs push and PR if not done).
- Toon spike (owner-led), rounds 3 to 8 pushed (round 8 run 47745773251, green, 0 Flux calls; scene 5 hydrophone accented by 354595b). Palette A chosen. Round 8 reviewed by the orchestrator from CI mp4 frames (both videos sampled end to end, calendar flips frame by frame, globe zooms full res). Fixed and seen: thin fading ripples at bow and stern, APART label dropped, bigger subjects, UFO off THEORY, calendars placed clear of art (B 1997 and 2005 at 0.7, PA Dec 2013 full), no Antarctica seam, no line gap before PA 5 label. Open defects for round 9 (shared renderer rules, one round): (1) calendar flip strobes: page text shows about 1 frame in 3, blank pages between; (2) globe and map zoom draw coasts and fills over the headline (B 10.2 to 10.6 s, PA 9.8 to 10.4 s), no check covers it, not compared with r7; (3) ocean highlight reads as a flat stamped disc (known r8 risk); (4) PA 6 ice lines cross the 224 m counter, second rock cut by frame edge; PA 5 slide trails run off the right edge. Owner decisions pending: staggered pair look (hydrophone near ship scale under the stern, B 12 s and 31.5 s), B 5 snow dots over hull and caption letters (accepted in r6), then go or no-go on the look. Round 9 goes to the Architect after the owner's notes are batched. Lesson 2026-12-07: check frames at each element's cue time and animated overlays frame by frame.
- Owner has not said what the calendar and globe looked like in motion. After owner go on the look: backlog row to port the toon look to production (Architect plan, locked layout tests, visual QA).
- p5-hashtags merged (PRs #299, #300, #301): YouTube description ends with `#Shorts` plus up to 3 tag hashtags, approval PR shows the line. TikTok publisher not built (backlog).
- Go-live: fresh YouTube refresh token DONE 2026-12-07 (env `youtube` `YOUTUBE_REFRESH_TOKEN` updated 14:23 UTC, scope youtube.upload only, same client, consent screen in production, the dedicated Google account's only channel is Daily Mysteries Explained, Playground redirect URI removed afterwards). The owner chose not to rotate the client secret although it showed in a chat screenshot. Do NOT revoke shorts-uploader at Third-party access: the old grant is on the same account, so revoking kills the new token too. Still owed, in order: R17 first live run, agent deny rules (owner only), re-enable `daily-publish` last. Production still renders the old paintings look. Owner has not chosen between going live with the old look or waiting for toon.
- weekly-scripts: PR #292 merged. Wed and Sat runs; check Wednesday 2026-12-09 fires. linear-b repeats facts across scenes (flags miss it).
- Backlog: solid-background compose overrun (T1d) needs a fix task with a regression test; toon production port; sound design; account label.
- Owed to the CSO: threat-model.md still lists Pexels and Pixabay rows (about lines 61, 235, 236); runbook section 8 has four "owner to confirm" Cloudflare placeholders.
- Main checkout has an uncommitted reformat of `.harness/config.yaml` (editor reflow). Owner to keep or discard.
- Spike conditions (CSO note, PR #290): never merge or PR `spike/p3d-toon`; delete it at the end or roll the Cloudflare token; check spike_toon.yml controls before each Flux push.
- I cannot run `gh workflow run` or `git push`; the owner types `!cmd` with NO space before `!` (a leading space makes it plain chat). In a worktree session, git against another worktree is refused: use `git diff <sha>` from the shared repo or EnterWorktree path. Push every local commit BEFORE the owner merges a PR.
- Process notes: Scribe agent has no Bash; use general-purpose (haiku) for docs close-out with git. Locked-test fixes go to the Architect on `plan/<id>`; Gate 2 on a small diff can be read by the orchestrator directly. Brief every implementer: run `ruff check <explicit files>` inside `.claude/worktrees`. Artifact downloads take over 2 minutes: run `gh run download` in the background.

## Open items
Owner:
- Push and merge each branch the orchestrator names. The Cloudflare secrets are already set; check `gh secret list` before asking for any secret. Then R17, then re-enable `daily-publish`.
- Approve the Phase 4 audit. Confirm the credit line text ("Narrated with a synthetic voice." after the sources line).
- Create the reusable harness skill (expand `graph-engineering` or new via `skill-creator` in an owner admin window; `~/.claude/skills` is protected) baking in the rules in HARNESS.md: caveman chat, ponytail code, model per role, rotation, one watcher, one review pass, round cap, phase-end policy, contracts-first locks, read-only reviewers, handoff Docs, Scribe close-out, $0 rule, limit pause, at most 2 parallel sessions.
- Decide on `git push` in the global deny list (see State).

Orchestrator:
- Architect task owed: `test_captions_exact.py` accepts the frame centre or `CAPTION_POS_Y`; narrow it now that p3-compose is merged.
- lessons.md entries for waves 4 to 7 were not written by the Scribe (its rules forbid it). Write them: p3-charts (plain-string ASS tags), p3-cards (measure real font widths), and the `plan/<id>-tests` branch rule.
- Clean up stale worktrees under `.claude/worktrees/`. `git worktree remove` fails on path length: retry with `\\?\`.
- Doc follow-ups not applied: architecture.md line 54 and HARNESS.md section 11 tree comment for `docs_check.py` (add handoff Docs sections, lessons entries, required headings).
-
- Non-blocking follow-ups live in `.harness/backlog.md` (the owner picks which become tasks).
