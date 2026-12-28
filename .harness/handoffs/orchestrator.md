# Handoff: orchestrator

Read this first in any session started without `LOOM_TASK`. Then read only the HARNESS.md sections named below, when needed. Keep this file current before you stop: **REPLACE the one State block, never append a new one** (a check in `.harness/tests/test_orchestrator_handoff.py` fails on a second `## State (2026-12-28, 69th session; read this first, it replaces all earlier State blocks)
- Phases 1 and 2 closed. Phase 3i open (whiteboard look B9, `docs/DESIGN.md`, plan `.harness/handoffs/p3i-plan.md`). `daily-publish` stays disabled until R17. Go-live waits for gate G3. Estimate given to the owner: daily YouTube upload early January, TikTok as a draft.
- **Decided, do not ask again:** Gemini Iapetus at 1.25x with thinking pauses; signature tune; TikTok draft is fine; run independent work in parallel.
- **Running:** p3i-scene-contracts (`.claude/worktrees/p3i-sc`, about session 3 of 4, PID 53800) and p3i-tiktok-plan (`.claude/worktrees/p3i-tt`, PID 19452). Relaunch with the brief "continue from the handoff", and say never plain `python` (it stalls the window).
- **PRs:** #479 merged (lesson, task 32 p3i-shown-rule). #480 (voice and tune plan, tasks 23 to 31): merge when green.
- **Next:** verify, review and PR scene contracts; then p3i-shown-rule (before director and G2), layout and checks in parallel, render with p3i-voice-contracts beside it, G2, director, workflow, cso, G3.
- **Owner owes:** the daily free limit of `gemini-3.8-flash-tts` from the AI Studio rate limit page (blocks p3i-voice-measure); a TikTok developer app with `video.upload` (steps come from p3i-tiktok-plan).
- **Published by hand:** antikythera, clever-hans (posted 2026-12-28). Blood Falls is for 2026-12-29: `out/blood-falls/blood-falls-east.mp4` (owner approved). All three stay in `queue/approved/`: mark published before go-live. perytons narration looks cut off mid-sentence: check before it is used.
- **Hand-made videos:** builder `.claude/worktrees/p3h-b9/out/blood-falls-post/falls.py` (keep that worktree); voice via a push to `spike/gemini-voice` (never merge). Check every `docs/DESIGN.md` rule (globe, calendar, name, loop, map orientation) and run the visual-qa agent before showing the owner.
- **Context:** a session started by hand is not guarded; measure from the transcript at every close-out.
- **Harness facts:** in Git Bash `git show ref:path` needs `MSYS_NO_PATHCONV=1`. The main checkout is far behind `origin/main`: work from fresh worktrees and never touch its `.claude/settings.json`. `git push origin main|ledger` and `gh workflow run daily-publish|weekly-scripts` are denied. Do not merge #434; #431 is held for p3i-cso; scripts PRs #391 and #401 await the owner. No `repaint` before G2.
- **Owner open:** TikTok Creator Rewards for 60 s videos; confirm `main` and `ledger` rulesets (CSO P1-2).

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
