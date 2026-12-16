# Shorts Pipeline

A $0, cloud-only pipeline that scripts, voices, renders and publishes faceless short videos, built by Claude Code agents under the Loom harness. Everything runs on GitHub Actions and free tiers; nothing depends on a local PC.

## Where things are

| File | What it holds |
|---|---|
| `PLAN.md` | The product design. Source of truth for what the pipeline does |
| `HARNESS.md` | How it is built: roles, gates, escalation, handoffs. Detail for every rule below |
| `PRD.md` | Checkable acceptance criteria per phase, decisions, open questions |
| `spec.md` | Stack, data model, numbers, security, gates, approved dependencies |
| `architecture.md` | Layers, flows, decisions, testing map, known weak points |
| `workflow.md` | Stage 0 how-to, module order, criterion to test map, status |
| `docs/threat-model.md` | STRIDE threat model of the pipeline (CSO). Read before adding an integration or secret |
| `docs/runbook.md` | Owner runbook for Workflow B: one-time setup, red runs, a kept claim, token rotation, source refill |
| `lessons.md` | Mistakes and the rule each produced. Read before changing code |
| `.harness/tasks/` | Task YAMLs. Your task is the one named in `LOOM_TASK`. No `LOOM_TASK` means you are the orchestrator: read `.harness/handoffs/orchestrator.md` first |

## Status

Pipeline Phases 1 and 2 closed (Phase 2 on 2026-12-05); Phase 3 open: the owner rejected the M1 motion as too static (2026-12-05), Harness Stage 0. Phase 2 task graph in `.harness/tasks/phase2/`, decisions D1 to D8 in the Architect's Phase 2 plan handoff (D1 decided 2026-11-18: option (c), `GEMINI_API_KEY` is a repo secret). Done in Phase 2: entry CI, exact fact-check, contracts, script validation, Gemini client, seeded sources (15 files), script writer, meaning fact-check, weekly batch, weekly scripts workflow, CSO threat model v2, URL check hardening, hashed weekly workflow with validate job, Gemini redirect refusal. Phase-end reviews p2-qa-lead, p2-audit and p2-phase-review are done; Phase 2 code can close. Owner approved the Auditor report and signed off the threat model (2026-11-21). R13.5 met 2026-12-05 (run 47451416305, reworded to allow flagged drops). Stock b-roll retired 2026-12-05. Phase 2b (phase review N1 to N5 and the QA lead's locked tests, plan in `.harness/handoffs/p2b-plan.md`) is built and merged: all six tasks done; its CI reports re-run is pending. Phase 2c is done (Gemini exceptions fixed, survivor tests added). Done too: p2d-ci-triggers, p4-licences, p4-contracts, p4-pick, p4-youtube and p4-daily-workflow. Phase 3 (visuals, tasks in `.harness/tasks/phase3/`) is in progress: waves 1 to 9 are merged, plus Phase 3b (host placement, lip sync, lip sync wiring). After the owner's M1 review (2026-11-28) Phase 3c replaces waves 10 to 12: the host is retired, scenes become AI paintings (Cloudflare Flux) with Ken Burns and zoom transitions, art overlays replace the cards, and the voice becomes a deep male Kokoro voice. Plan and owner gates in `.harness/handoffs/p3c-plan.md` and the re-plan `.harness/handoffs/p3c-replan-animation.md`, tasks in `.harness/tasks/phase3c/`. Decided: voice `am_liam` at 0.75 (G1b), diagram look D3 teal with no particles and a bigger layout (G6), diagram scenes with a diagram show their statement line across the top (2026-12-02), and a scene without one shows its statement large instead (2026-12-03). Chart and steps scripts get programmatic diagram scenes with zero Flux calls; story and map scripts get Flux paintings with motion layers. Merged by 2026-12-02: all contracts (voice, script, diagram script, render, render-rest, diagram render), validate-images, syllables, overlays, compose-stills, paint, batch-images, writer-images, compose-motion, weekly-images, diagram, router-paint (host modules deleted). Merged 2026-12-03: router-diagram, retire-host (host constants and assets gone), p3c-cso (threat model v4, signed off), p3c-audit (approved) and p3c-render-fixes (ripples right edge, last fog tail). Merged 2026-12-04: p3c-statement-check (the statement line is capped, number-checked and shown in the PR body; closes P3c-1) and p3c-diagram-scenes (keyless scenes clear the diagram; labels keep their case). Fresh renders of sample-65s and paint-demo passed visual QA (ripples edge and fog tail fixed). The diagram-demo re-render (run 47346241028) passed visual QA on 2026-12-04. Phase 3 stays open: the owner watched the M1 mp4s (runs 47336044746 and 47336099195), liked the voice and text, and found the paintings too static. Regression tests owed for locked-test cases (see `.harness/backlog.md`). The Blender spike is done: hybrid, paintings stay the default and Blender is a later phase for one reusable subject. Reference: owner wants a CGI look like the TikTok 'Build a whale' video; stills plus Ken Burns cannot match its 3D motion. Phase 4 phase-end reviews and Phase 4b are done; next is the owner's go-live steps (ledger branch, rulesets, deny rules, YouTube secrets, threat model v4.1 signed off 2026-12-04, a green render.yml run, first manual weekly-scripts run, R17). The free Actions allowance ran out on 2026-11-21; public repos are not metered. Workflow A (weekly-scripts) runs Wednesday and Saturday at 06:00 UTC with 4 scripts each, due 3 days after the run (p4e-batch-split, 2026-12-04), so a run fits the writer's free limit of 20 requests a day; the first M2 run (47417689664, 2026-12-04) wrote nothing: every writer call timed out at 120 s, so task p4e-writer-timeout (writer thinking level low, one timing log line per Gemini attempt) merged as PR #284; the M2 rerun (run 47451416305, 2026-12-05) passed: 3 of 4 scripts written (blc1 left out, narration too short), no timeouts (writer calls 15 to 55 s, 0 thought tokens), 14 Gemini requests, scripts PR #286 approved by the owner. p4d-gemini-quota-guard stops a batch early on a daily-quota 429 or repeated Gemini errors. Cadence: one video a day, 7 a week (2026-12-04). Phase 3c phase-end reviews (QA lead, phase review) are done; M2 next. Phase 3e: p3e-pauses merged 2026-12-07 (PR #311): one Kokoro call per narration with sentence pauses spliced at sentence-end tokens; per-sentence calls were dropped because Kokoro picks a slower style for short inputs (about 1.6x). The audition ran (spike run 47934021942) and the owner picked pause pair A (0.25 s, 0.45 s) with the total gap at a cut capped at 1.2 s (2026-12-07); contracts in PR #314; p3e-pause-gap merged 2026-12-08 (PR #316, heavy voice test green), so Phase 3e is done. Hooks (2026-12-08): an Opus review found the approved hooks weak; scripts PR #317 rewords five (sample-65s is a locked fixture, unchanged), and p4f-loop-line (contracts PR #319) puts hook rules and an 8-word cap (flag, not drop) in the writer for new scripts. p3f-compose-overrun contracts in PR #318. Go-live decided 2026-12-08, then reversed the same day: the whole account uses the toon look of the Bloop video (posted by hand on TikTok and YouTube), so go-live (R17) waits for a production port of the toon look; the paintings look is not published. Merged 2026-12-08: p3e-pause-gap (PR #316, gap cap 1.2 s), p3f-compose-overrun (PR #322, the solid-background render stops at the voice) and p4f-loop-line (PR #323, hook and loop-line rules for new scripts). Phase 3g wave 2 is done: p3g-contracts-spec (PR #330), p3g-validate (PR #334) and p3g-paint-sprites (PR #335). p3g-writer, p3g-batch and p3g-respec are merged (PRs #339, #340, #342; respec scripts #343, 2026-12-12), after the writer-length contract fixes (#338, #341). The writer length fix is merged (p3g-writer-retry, PR #350, 2026-12-12: per-scene budget, retry with the first rejection's reason, 60 minute generate job). weekly-scripts was enabled and dispatched 2026-12-12 22:40 UTC (run 49035646345); it wrote 2 of 4 (the other two 134 words, minimum 137), so the length bug is not fully fixed; the owner raised `SCENE_WORDS` from 20 to 23 (about 177 words, branch plan/p3g-scene-words). Next is p3g-spec-rules-contracts. 2026-12-13: the T8 script rules are merged (PRs #355 to #357), six queued toon specs are stripped until a respec, weekly-scripts is disabled until p3g-spec-writer merges, and p3g-contracts-render is in progress; next is p3g-spec-writer. p3g-spec-writer is merged (PR #359); next is enabling weekly-scripts and a respec dispatch. p3g-contracts-render is merged (PR #363, 2026-12-13): toon renderer contracts, YAMLs 14 to 22; wave 7 is merged (2026-12-15): p3g-globe (PR #365), p3g-sprites (PR #367, after the Architect fixed the heavy decode test in PR #366) and p3g-key-check (PR #369, after the Architect fixed the key report path in PR #368); wave 8 is merged (2026-12-16): p3g-effects (PR #371) and p3g-layout (PR #372); next is wave 9 (p3g-scene). weekly-scripts is enabled and the second respec (PR #360) is merged. p3g-gen-check is done; owner decided T8 go on 2026-12-12 (writer, validate and renderer rules, M3 pass bar). Harness set up; Phase 1 task graph approved (Kokoro-only voice). Repo: `nan3r0/Machine`, public for now. p5-hashtags is merged: YouTube descriptions end with `#Shorts` plus up to 3 tag hashtags, and the approval PR shows the line for TikTok; a TikTok publisher is not built yet. Phase 4 go-live state: the owner signed off threat model v4.1 on 2026-12-04 and approved the p3c-audit report; the first live run (R17) has not been run; `daily-publish` stays disabled until go-live; the publish ledger lives on the bot-only `ledger` branch, not on `main`, and approved scripts stay in `queue/approved/`; the owner runbook is `docs/runbook.md`. Niche: Solved Internet & Everyday Mysteries (content rules in PLAN.md section 4). Done: all Phase 1 code tasks and the owner manual acceptance (69.6 s video, slower suspense pacing, VOICE_SPEED 0.9; every video targets about 65 s). Done too: the phase-end reviews (QA lead, CSO, Auditor) and the high-risk QA tests (p1-qa-tests). Done too: the speech-rate constants fix (144 wpm, 62 to 90 s over-a-minute rule, Retention format removed) and the compose FFmpeg timeout. Done too: golden frames across the full video (visual QA approved). The phase review and the owner approval of the Auditor report. Phase 1 is closed; next is Phase 2 (scripts and fact-check), planned by the Architect. Harness: automatic rotation hook live (`.claude/hooks/context_guard.py`); orchestrator state in `.harness/handoffs/orchestrator.md`. Voice: PyTorch `kokoro`, weights pinned. Everything must stay $0: free tiers only, no payment method on any account. Done tasks: `.harness/status.yaml`. Weak points: architecture.md section 7.

## Commands

- Gate 1: CI runs `make check` (adds the docs check, bandit, semgrep, gitleaks, pip-audit, actionlint). Locally: `ruff check .`, `mypy --strict pipeline/`, `pytest --cov=pipeline`, `python tests/docs_check.py`. Tests marked `heavy` run in CI only; never run them locally, and never install torch locally. Exception (owner, 2026-12-07): FFmpeg 9.1 with libass is installed locally for toon spike preview frames only (`spike/toon/`), so a round sees its own frames before a push; production heavy tests stay CI only. A skipped heavy test is not a pass: hand off as `partial`, "awaiting CI", until CI is green (CI starts from a PR, a draft is enough).
- Harness tests: `pytest .harness/tests`
- Log an attempt: `python .harness/log_outcome.py <task-id> --attempt N --result <result>`

## Rules every session follows

**One task, one fresh session.**
- Work on exactly the task in `LOOM_TASK`. Read its YAML, its `context_files`, this file and lessons.md first.
- Nothing carries over from earlier sessions except the repo and `.harness/handoffs/`.

**Locked files are off-limits.**
- Paths in `.harness/locks.yaml` (contracts and tests) are never edited by implementers. The PreToolUse hook blocks it.
- If a locked test looks wrong, write `CONTRACT_CHANGE.md` (which test, why it contradicts PLAN.md, what it should say) and stop.
- Never write files through Bash to get around the hook. CI diffs every task branch against `paths_allowed`, so it gets caught anyway.
- Claude Code config and execution files (hooks, settings, agents, commands, skills, plugins, `.mcp.json`), anywhere, are owner-only (`LOOM_ADMIN=1`). Outside the repo, only memory and job scratch folders are writable.

**Stay inside `paths_allowed`.**
- Edit only files that match your task's `paths_allowed`, plus your own `.harness/handoffs/<task-id>.md`, `CONTRACT_CHANGE.md` and `ENV_ISSUE.md`.
- Need a file outside it? Say so in the handoff and stop. Don't widen the scope yourself.

**Write the handoff before finishing.** `.harness/handoffs/<task-id>.md`, from HARNESS.md section 7: Goal, Status, What changed (and why), Decisions made, Tried and abandoned (required, "none" if none), Known risks, Next step, Docs (required, "none" if none: every doc change this work needs), Evidence (test counts, commands run). A task without a complete handoff is not done. Edit the docs inside your `paths_allowed`; the rest is applied at close-out (HARNESS.md section 10).

**Rotate before the context fills** (HARNESS.md section 7a). Check `/context`; above about 50% on an unfinished task, write a partial handoff and stop, so a fresh session continues from it. To pause, write the handoff with status `partial` and commit WIP. Rotations and usage limits are not failed attempts.

**Spend few tokens** (HARNESS.md section 7b). Chat replies terse (caveman style); code minimal (ponytail: simplest thing that works); docs, commits and PRs in normal English. Tool output small:
- `pytest -q --tb=short`, single files or test IDs while iterating, full suite only before finishing.
- FFmpeg and subprocess: `-hide_banner -loglevel error`; long logs go to `out/logs/<step>.log`, then grep them.
- Search first (`grep -n`), then read only the line ranges you need. Use a subagent for wide searches.
- Never print JSON queues, `.ass` files, transcripts, media or install logs (`pip -q`). `git diff --stat` before full diffs.
- An install or environment problem not fixed in 2 tries: write `ENV_ISSUE.md` and stop.

**Pass the gates in order** (HARNESS.md section 6a): Gate 1 automated checks, then Gate 2 Opus review, then Gate 3 merge plus full suite.

**Gate 2 review checklist** (reviewer is read-only and returns JSON):
1. Contract: does what the task and PLAN.md say, not just what the tests check
2. Test integrity: no special-casing of test inputs
3. Edge cases: empty or long input, unicode in captions, odd audio lengths, API errors, timeouts
4. Failure handling: errors caught, logged, surfaced; nothing silently swallowed
5. Security: no secrets in code or logs, no shell injection in FFmpeg or subprocess, pinned dependencies
6. Fit: existing interfaces, no duplicate helpers, nothing outside `paths_allowed`
7. Maintainability: clear names, no dead code, docstrings on public interfaces
8. Docs aligned: handoff Docs section complete; no doc made false by the diff

Every blocking finding from any reviewer needs file:line, severity, a concrete failure scenario and a fix hint; otherwise it is a note. Specialist reviews (security, visual QA, phase-end QA Lead, CSO, Auditor) follow HARNESS.md section 6b and the triggers in `.harness/config.yaml`.

## Project rules

- Tests before code. Every fixed bug gets a regression test that fails without the fix.
- No new dependency outside spec.md section 7 without owner approval.
- Numbers (resolution, loudness, durations, thresholds) live only in `pipeline/constants.py`.
- Subprocess calls take argument lists, never `shell=True`.
- No secrets and no personal details in code, config, logs or commits.
- Work on a branch. Commit or push only when the owner asks.
- If PLAN.md or HARNESS.md looks wrong, tell the owner before working around it.
- End of session: update Status here if the project changed shape; add a lessons.md entry for any mistake found.
