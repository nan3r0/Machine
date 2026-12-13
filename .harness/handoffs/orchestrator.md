# Handoff: orchestrator

Read this first in any session started without `LOOM_TASK`. Then read only the HARNESS.md sections named below, when needed. Keep this file current before you stop: **REPLACE the one State block, never append a new one** (a check in `.harness/tests/test_orchestrator_handoff.py` fails on a second `## State (2026-12-13, 54th session, replaces all earlier State blocks)
- Phases 1 and 2 closed. Phase 3 open. The owner will not go live until they have watched videos and are satisfied. The first toon video is gate M3 (roadmap page: https://claude.ai/artifact/NsQ87HCeD2skcvR7zbXxfp).
- **Parked by the owner on 2026-12-13.** Merged today: p3g-spec-rules-contracts (PR #355), the strip of mechanical-turk and perytons (PR #356), p3g-spec-rules (PR #357).
- **weekly-scripts is disabled** (owner, 2026-12-13). Turn it on again only after p3g-spec-writer merges. The writer re-test (length fix, pass: at least 3 of 4) no longer blocks the build and has not run.
- **Next:** (1) launch p3g-spec-writer (`.harness/tasks/phase3g/12_spec_writer.yaml`, Sonnet, branch `task/p3g-spec-writer`), then one owner respec dispatch on a Pacific Sunday, Monday or Thursday (7 scripts have no cast, 4 per run; M3 needs only two). (2) Continue p3g-contracts-render: worktree `.claude/worktrees/contracts-render`, branch `plan/p3g-contracts-render`, task YAML `13_contracts_render.yaml`. Sessions 1 to 3 done (types, sprites, globe, key check, layout, motions); session 4 (effects) was running at park time, so read its handoff. Session 5 is scene, checks, layer, compose, captions, wire and golden plans. Then Gate 2 and security review, PR, and waves 7 to 11.
- Keep worktree `.claude/worktrees/gen-check` until M3 (its `out/spike/` holds the only frames). Toon preview branch `preview/toon-clever-hans` is throwaway: never open a PR from it. Spike archive: tag `archive/p3d-toon`.
- Go-live (R17) waits for p3g-wire, M3 and a green toon render.yml on main. `daily-publish` stays disabled until after R17. Do NOT revoke shorts-uploader at Third-party access. Ask the owner to confirm the `main` and `ledger` rulesets so the CSO can close P1-2.
- Owner's agent deny rules are an uncommitted diff in the main checkout's `.claude/settings.json`. Never touch that file.
- I cannot run `gh workflow run`, `gh workflow disable` or `git push`; the owner sends `!cmd` as its own message, one command per message; give pushes with `git -C "<absolute worktree path>"`.
- Local pytest needs no shim in the worktree venvs built from requirements files.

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
