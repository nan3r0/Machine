# Build Workflow

The process (roles, lifecycle, gates, escalation, handoffs, learning loop) is defined in HARNESS.md. This file is the Stage 0 how-to and the Phase 1 build record.

## Steps (Stage 0, one task)

1. Pick the next task in `.harness/tasks/phase1/` whose `depends_on` are all done.
2. Start a fresh session with the task id set, from the project root:
   - PowerShell: `$env:LOOM_TASK='p1-align'; claude --model sonnet`
   - Git Bash: `LOOM_TASK=p1-align claude --model sonnet`
   - Use `--model opus` for `test_author`, `architect` and `reviewer` tasks.
3. Tell the session: "Do task p1-align. Follow CLAUDE.md." It reads the task YAML and its `context_files`.
4. Gate 1: `ruff check .`, `mypy --strict pipeline/`, `pytest --cov=pipeline`, and check that changed files stay inside `paths_allowed` (the hook does not see Bash writes). Heavy tests skip locally, so for kokoro, align, compose, qa and render-cli, Gate 1 is a green CI run on the task branch's PR (a draft PR is enough; a push alone no longer starts CI). The session hands off as `partial` ("awaiting CI"); you push the branch, and if CI fails you paste the failure into the same session (a resume, not a new attempt) until it is green.
5. The implementer writes `.harness/handoffs/<task-id>.md` from the HARNESS.md section 7 template.
6. Gate 2: save the diff where the reviewer can read it (`git diff main... > .harness/reviews/<task-id>.diff`), then start a fresh read-only Opus session with no task set: `claude --model opus --disallowedTools "Edit,Write,MultiEdit,NotebookEdit,Bash"` and ask it to review the task as the `reviewer` agent (`.claude/agents/reviewer.md`). Blocking issues go back to step 2, at most 2 rounds, then Opus fixes (HARNESS.md section 6). If the task's changed files match `specialist_reviews` in `.harness/config.yaml`, run that specialist too, the same way (`security-reviewer` or `visual-qa` agent). In Phase 1 that means security for p1-contracts (`ci.yml`), p1-compose and p1-actions-workflow, and visual-qa for p1-captions-ass, p1-compose and p1-qa. Visual-qa reads the golden-render frames from the CI artifact, downloaded to `out/frames/`.
7. Gate 3: add the task id to `done` in `.harness/status.yaml`, merge to main, and check that CI is green on main.
8. Log the attempt: `python .harness/log_outcome.py <task-id> --attempt N --result <result> [--failing ...]`.
9. If a mistake was found, add a `lessons.md` entry and a regression test.

Failures repeat step 2 with the failing output in context. Escalation thresholds are in `.harness/config.yaml`.

**Rotation (HARNESS.md section 7a).** Failed tests or review changes: keep the same session. Context above about 50% (`/context`) or `max_turns` hit: ask for a partial handoff, then start a fresh session on the same task from it, and log `--result rotated --rotation-reason context_limit` (or `max_turns`). After 3 rotations on one task, the Architect splits it.

**Who runs the steps (since 2026-11-15).** An orchestrating Claude session drives Stage 0 for the owner: it launches each task as a fresh session with `LOOM_TASK` set (headless, or in a visible PowerShell window the owner can watch and type into), runs the gates and reviews, pushes branches, opens PRs and logs outcomes. The owner approves the contracts PR and merges PRs. Bookkeeping (outcome log, status lines) goes on a separate branch, never on a task branch, so CI's scope check stays clean.

**Changing the harness itself.** Hooks, settings, agents, commands, skills, plugins and `.mcp.json` are blocked in every session unless you launch it with `LOOM_ADMIN=1` (retrospectives that add skills need it too) (PowerShell: `$env:LOOM_ADMIN='1'; claude`). Never set it for an implementer session.

**Pausing (HARNESS.md section 10a).** Press `Esc`, then: "Stop here. Write handoff.md for this task (status: partial) and commit WIP." Next time, start a fresh session from the task YAML and handoff. Use `claude --continue` only if the task was nearly done.

**Usage limits (HARNESS.md section 10b).** Not a failure: log `--result usage_limit`, no attempt counted. Save each real limit message (5-hour and weekly) verbatim to `.harness/tests/fixtures/limit_messages/<type>-<date>.txt`; Stage 1's parser is built from them. After the reset, resume the same session if its context is under about 50%, otherwise rotate.

**ENV_ISSUE.md.** If a session writes it, fix the environment yourself or log `--category env_or_dependency`; don't let the agent loop on installs.

## Rules

- Every task passes all three gates before the next task that depends on it starts.
- A fresh session starts cold. Its context is the task YAML, its `context_files`, CLAUDE.md and lessons.md. Nothing else carries over except handoffs.
- A locked test that seems wrong becomes a `CONTRACT_CHANGE.md` for the Architect, never an edit.
- Stop and ask the owner for: new dependencies, contract changes, any open question in PRD.md section 8, commits and pushes.
- Small requests after a phase still go through the gates. Skipped reviews are where repeat mistakes come from.

## Phase 1 module order

```
p1-contracts -> p1-tts-kokoro, p1-align, p1-captions-ass, p1-compose, p1-qa
all five -> p1-render-cli -> p1-actions-workflow -> p1-qa-lead, p1-cso, p1-audit -> p1-phase-review
p1-captions-ass -> p1-font-fix (added after PR #32: static Montserrat Bold, run before p1-actions-workflow)
p1-actions-workflow -> p1-sample-65s (added 2026-11-16: render workflow defaults to the 65 s sample, run before the phase-end reviews)
p1-qa-lead -> p1-qa-tests (added 2026-11-16: locked tests for QA lead items 1 to 13 and 16, run before p1-phase-review)
p1-qa-tests -> p1-constants-timeout (added 2026-11-16: compose and qa numbers from constants.py, timeout on compose's FFmpeg calls, run before p1-phase-review)
```

Stage 0 runs them one at a time in file-name order (`.harness/tasks/phase1/00_*.yaml` to `14_*.yaml`; gaps in the numbers are tasks dropped with edge-tts). Tasks added later (`15_*.yaml` onward) run where their dependencies and the note above put them. Before p1-qa-lead and p1-audit, run the CI report job and download its reports to `out/reports/`.

### Criterion to test map

Locked by p1-contracts. Every task's acceptance test is `test_acceptance` in its file.

| PRD criterion | Test |
|---|---|
| R1.1 to R1.3 | `tests/test_schema.py`; workflow default in `tests/test_render_default.py` (task p1-sample-65s) |
| R2.1 to R2.3 | `tests/voice/test_kokoro.py` (`test_acceptance`, `test_second_run_uses_cache_offline`, `test_unpinned_voice_fails_before_any_download`, `test_tampered_weights_fail_before_kokoro_loads`, `test_kokoro_failure_raises_voice_error`, `check_wav` tests); weight pins in `tests/test_pins.py` |
| R3.1, R3.2 | `tests/voice/test_align.py` (heavy acceptance on the fixture wav, plus a hypothesis property on `to_word_timings`) |
| R4.1 to R4.3 | `tests/render/test_captions_ass.py` (hypothesis property `test_every_word_shown_once_in_order_inside_the_audio`); caption font is static Montserrat Bold in `tests/render/test_font.py` |
| R5.1 to R5.3 | `tests/render/test_compose_toon.py::test_acceptance` (heavy); the painted `compose()` tests went with p3i-retire-tests |
| R6.1 | `tests/render/test_qa.py` |
| R6.2 | `tests/test_render_one_e2e.py::test_acceptance` (in-process wiring test with faked steps, not a heavy render; owned by p3i-render; the full-length proof is p3i-render's visual QA render); the short heavy render is `tests/visuals/board/test_render.py::test_acceptance` (owned by p3i-render) |
| R6.3 | `tests/test_render_one_board.py::test_qa_failure_exits_non_zero_and_names_checks` (owned by p3i-retire-flat) |
| R7.1 | `tests/test_workflows.py` plus a manual run |
| R7.2 | Manual, owner, on the 65 s sample |
| R7.3 | CI run on push; structure in `tests/test_ci_workflow.py` |
| R7.4 | `tests/test_conftest_selection.py` |
| R7.5 | CI `make check`; scope check in `tests/test_scope_check.py` |
| R7.6 | Handoffs of p1-qa-lead, p1-cso, p1-audit; owner approves |
| QA lead gaps (p1-qa-tests) | `tests/render/test_captions_exact.py`, `tests/render/test_compose_exact.py`, `tests/render/test_qa_exact.py`, `tests/render/test_ffmpeg_fixtures.py` (heavy fixture guard), `tests/voice/test_kokoro_audio.py`, `tests/voice/test_align_model.py`, `tests/test_render_one_board.py` (render_one file tests, moved by p3i-retire-tests) |
| Numbers in constants.py, compose FFmpeg timeout (p1-constants-timeout) | `tests/render/test_render_constants.py` |
| Phase 2 shapes (Fact, SourceFile, Flag, LineVerdict) | `tests/test_schema_sources.py` |
| R8.1 | `tests/test_sources_files.py` |
| R8.2 | Manual, owner, in the p2-seed-sources PR |
| R9.1, R9.2 | `tests/factcheck/test_exact.py` |
| R10.1 to R10.3 | `tests/script/test_generate.py` |
| R10.3 to R10.5 | `tests/script/test_batch.py` |
| R10.6, R10.7 | `tests/script/test_loop_hook.py` |
| R11.1 | `tests/factcheck/test_semantic.py` |
| R11.2, R11.3, R13.1 | `tests/script/test_batch.py` |
| R12.1 | `tests/script/test_validate.py`, `tests/script/test_validate_length.py` |
| R12.2 | `tests/test_render_one_validate.py` |
| R12.3 | `tests/test_queue_scripts.py` |
| R13.2 | `tests/test_weekly_workflow.py`, `tests/test_weekly_images.py` (the paint job) |
| R13.3 | `tests/test_workflow_safety.py` |
| R13.4 | PRD.md section 7 entry for owner decision D1 |
| R13.5 | Manual, owner, on the first Workflow A PR |
| R13.6 | Handoffs of p2-qa-lead, p2-cso, p2-audit; owner approves |
| R13.7 | `tests/test_weekly_hardening.py` (P2-1, P2-2, P2-4, P2-6), `tests/script/test_validate_urls.py` (P2-3), `tests/script/test_gemini_redirect.py` (P2-5) |
| R7.3 triggers (p2d-ci-triggers) | `tests/test_ci_triggers.py` |
| R14.1 to R14.3 | `tests/publish/test_pick.py`, `tests/publish/test_pick_ledger.py` (records on the ledger branch) |
| R15.1 to R15.4 | `tests/publish/test_youtube.py`, `tests/test_schema_publish.py` (constants, credit line), `tests/publish/test_youtube_placement.py` (paid placement, access token characters) |
| R16.1 to R16.4 | `tests/test_daily_publish_workflow.py`, `tests/test_daily_publish_ledger.py` (ledger branch, task p4b-ledger-workflow), `tests/test_schema_publish.py` (PublishRecord), `tests/test_workflow_safety.py` (allowlists, environment) |
| R17 | Manual, owner, first dispatch of Workflow B |
| R18 | Handoffs of p4-cso, p4-audit; owner approves |
| Phase 3 numbers and host asset (p3-contracts) | `tests/test_render_constants_visuals.py::test_acceptance` |
| R19.1 to R19.3 | none since p3i-retire-tests: the painted validate and router tests went with the paintings look |
| R20.1, R20.2 | `tests/visuals/test_ass_kit.py::test_acceptance`; the router and painted layer tests went with p3i-retire-tests |
| R20.3 | `tests/test_render_constants_paint.py::test_acceptance`; the stills, motion and overlay tests went with p3i-retire-tests |
| R20.4 | none once p3i-voice-contracts deletes `tests/visuals/test_sets_art.py` (emptied by p3i-scene-contracts; the sets tests went with p3i-retire-tests) |
| R20.6 | `tests/visuals/test_paint.py::test_acceptance` (sprite-only regression since p3i-scene-contracts), `tests/test_weekly_images.py::test_acceptance` (plus its shell tests, CI); since p3i-weekly-text a weekly run paints nothing: `tests/test_weekly_text_only.py`; repaint mode: `tests/visuals/test_repaint.py`, `tests/test_weekly_repaint.py`, `tests/test_weekly_modes.py` |
| R20.5 | none since p3i-retire-tests: the painted render_one test went with the paintings look |
| R21.1 | none since p3g-contracts-spec: the painted writer tests went with the writer's painted fields; the toon writer is `tests/script/test_generate_toon.py::test_acceptance` |
| R21.2, R21.3 | `tests/test_render_constants_visuals.py::test_seven_scripts_at_every_cap_fit_the_pr_body`; the painted batch tests went with p3i-retire-tests |
| R19d.1 to R19d.3 | none since p3i-retire-tests: the diagram validate tests went with the diagrams |
| R21d.1 | none since p3g-contracts-spec: the diagram writer tests went with the writer's diagram fields (see R21.1) |
| R21d.2, R21d.3 | `tests/test_render_constants_visuals.py::test_seven_scripts_at_every_cap_fit_the_pr_body`; the diagram batch tests went with p3i-retire-tests |
| R20d.1, R20d.2 | the diagram tests went with p3i-retire-tests; left: `tests/test_render_constants_diagram.py::test_widest_label_fits_the_area_above_the_floor`, `tests/test_render_constants_diagram.py::test_statement_zone_sits_above_the_area_and_holds_its_lines` |
| R20d.3 | none since p3i-retire-tests: the diagram router tests went with the diagrams |
| R20d.4 | none since p3i-retire-tests: the diagram render test went with the diagrams |
| Phase 3c Flux client | `tests/visuals/test_flux_cf.py::test_acceptance` |
| R22.1 to R22.3 | Manual, owner (M0, M1, M2) |
| R23.1 | `tests/test_schema_toon.py` (cast cases only; owned by no task, so it always runs) |
| R23.2 | `tests/script/test_validate_toon.py::test_acceptance` (cast rules only since p3i-retire-tests; the ToonScene rule tests went with it; the accent rule is gone, p3i-scene-contracts) |
| R23.3 | `tests/visuals/test_paint_sprites.py::test_acceptance`, `tests/test_weekly_sprites.py::test_acceptance` (shell, CI) |
| R23.4 | `tests/script/test_generate_toon.py::test_acceptance`, `tests/script/test_batch_toon.py::test_acceptance` (the cast parts; the toon spec parts went with p3i-retire-tests) |
| R23.5 | none since p3i-retire-tests: the respec tests went with the respec code; the weekly respec mode is gone (p3i-weekly-text), its shell tests deleted by p3i-weekly-text-tests |
| R26.1, R26.2 | tests/voice/test_gemini_tts.py::test_acceptance, tests/script/test_gemini_audio.py, tests/voice/test_heard.py (written by p3i-voice-contracts) |
| R26.3 | tests/test_voice_workflows.py, tests/test_render_one_voice.py::test_acceptance (written by p3i-voice-contracts) |
| R26.4 | tests/test_render_one_voice.py (heavy, a committed voice wav) |
| R26.5, R26.8 | tests/script/test_reveal.py::test_acceptance (written by p3i-voice-contracts) |
| R26.6, R26.7 | tests/render/test_music.py::test_acceptance, tests/render/test_qa_audio.py (written by p3i-voice-contracts) |
| R26.9 | none: a removal, checked by the suite and the CI lock job |

Phase 2 rows without backticks name test files that do not exist yet; the task that writes each file adds the backticks, so the docs check starts checking them.

`tests/test_ci_workflow.py`, `tests/test_pins.py` and `tests/test_scope_check.py` belong to no task, so they always run. CI uploads `out/frames/` as the `frames` artifact for the visual-qa reviewer.

### Phase 1 status

| Task | Status | Review |
|---|---|---|
| Harness setup (hook, config, agents, logger, status file) | done, 25 harness tests pass, hook confirmed live | none yet |
| p1-contracts | done, merged 2026-11-15 (PR #6), 100 passed, 110 skipped, CI green | Gate 2 and security approved after 5 fix rounds |
| p1-tts-kokoro | done, merged 2026-11-15 (PR #22), heavy tests passed in CI | Gate 2 approved |
| p1-docs-check | done, merged 2026-11-15 (PR #23), 127 passed, 110 skipped | Gate 2 and security approved |
| p1-align | done, merged 2026-11-15 (PR #26), heavy tests passed in CI | Gate 2 approved |
| p1-captions-ass | done, merged 2026-11-15 (PR #27), 127 passed, 83 skipped | Gate 2 and visual QA approved (code only, no frames yet) |
| p1-compose | done, merged 2026-11-15 (PR #28), heavy tests passed in CI after one fix round (two-pass loudnorm) | Gate 2, security and visual QA approved; Montserrat bold unverified on a real render |
| p1-qa | done, merged 2026-11-15 (PR #30), heavy tests passed in CI | Gate 2 and visual QA approved (code only) |
| p1-render-cli | done, merged (PRs #31 and #32), heavy tests passed in CI | Gate 2: one blocking finding (exit codes), fixed in #32; regression test added by the Architect in #33 |
| p1-font-fix | done, merged (PR #35); render run shows real Montserrat Bold | Locked name-table test; golden frame checked by the orchestrator |
| p1-actions-workflow | done, merged (PR #34); first render run on GitHub passed QA (35.5 s) | Gate 2 and security approved. Owner manual acceptance still open |
| p1-sample-65s | done, merged (PR #38); default render is the 65 s sample | Diff read by the orchestrator; no separate review (one default path) |
| Owner manual acceptance | done 2026-11-16: 69.6 s video from run 43873059742 approved (voice pacing and tone) | Owner |
| p1-qa-lead | reviewed 2026-11-16 (QA lead; read-only role, so not in status.yaml) | |
| p1-cso | reviewed 2026-11-16 (CSO; read-only role, so not in status.yaml) | |
| p1-audit | reviewed 2026-11-16 (Auditor; read-only role, so not in status.yaml) | |
| p1-phase-review | reviewed by the Architect (read-only role, so not in status.yaml), findings in .harness/handoffs/p1-phase-review.md; Phase 1 closes when the owner approves the Auditor report (R7.6) and main CI is green | |
| p1-qa-tests | done 2026-11-16: PRs #47 and #48 merged; real FFmpeg fixtures from CI run 43917100099; CI green with LOOM_TASK (run 43918370324) | |
| p1-constants-timeout | done 2026-11-16: PR #50 (contracts) and #51 merged; CI green incl. heavy tests; Gate 2 and security review approved | |
| p1-golden-65s | done 2026-11-16: PRs #53 (contracts) and #54 merged; render.yml uses the shared frame helper; visual QA approved the 65 s frames | Gate 2, security review and visual QA approved |

## Phase 2 module order

Planned 2026-11-16 by the Architect (`.harness/handoffs/architect-p2-plan.md`). Owner decisions D2 to D8 taken with the defaults (PRD.md section 7); D1 decided 2026-11-18 as option (c), repo secret. Stage 0 (D7). Task files: `.harness/tasks/phase2/00_*.yaml` to `16_*.yaml`, run in dependency order. Tasks 14 to 16 (2026-11-18, `.harness/handoffs/p2-hardening-plan.md`) close CSO P2-1 to P2-6; they touch no common file, so they can run in parallel, and they come before the live run of Workflow A and before the remaining phase-end reviews.

```
p2-entry-ci, p2-factcheck-exact            (no owner decision needed; can start at once)
p2-entry-ci -> p2-contracts                (after owner decisions D2 to D6)
p2-contracts -> p2-validate, p2-gemini, p2-seed-sources
p2-validate, p2-gemini -> p2-generate
p2-gemini -> p2-semantic
p2-factcheck-exact, p2-generate, p2-semantic -> p2-batch
p2-batch, p2-seed-sources, p2-entry-ci -> p2-weekly-workflow
p2-weekly-workflow -> p2-cso
p2-validate -> p2-validate-urls; p2-gemini -> p2-gemini-redirects; p2-weekly-workflow -> p2-weekly-hardening
p2-weekly-hardening -> live run of Workflow A   (key is a repo secret; workflow disabled until then)
p2-validate-urls, p2-gemini-redirects, p2-weekly-hardening -> p2-qa-lead, p2-audit
p2-qa-lead, p2-cso, p2-audit -> p2-phase-review
```

Specialist reviews: security for p2-validate, p2-gemini, p2-batch, p2-weekly-workflow and the three hardening tasks (`specialist_reviews` in `.harness/config.yaml`). No visual QA: Phase 2 changes no render code.

### Phase 2 status

| Task | Status | Review |
|---|---|---|
| p2-entry-ci | done, merged 2026-11-16 (PR #60) | Gate 2 approved; non-blocking notes in architecture.md section 7 |
| p2-factcheck-exact | done, merged 2026-11-16 (PR #59) | Gate 2 approved |
| p2-contracts | done, merged 2026-11-16 (PR #62) | Owner approved |
| p2-validate | done, merged 2026-11-16 (PR #64) | Gate 2 and security approved; non-blocking notes in the orchestrator handoff |
| p2-gemini | done, merged 2026-11-16 (PR #63) | Gate 2 and security approved; non-blocking notes in the orchestrator handoff |
| p2-seed-sources | done, merged 2026-11-16 (PR #65) | Gate 2 approved after round 1; owner reviewed the facts |
| p2-generate | done, merged 2026-11-17 (PR #67) | Gate 2 approved after round 1 (nested delimiter fix) |
| p2-semantic | done, merged 2026-11-18 (PR #69) | Gate 2 approved round 1; non-blocking notes in the orchestrator handoff |
| p2-batch | done, merged 2026-11-18 (PR #71) | Gate 2 and security review approved round 1; non-blocking notes in the orchestrator handoff |
| p2-weekly-workflow | done, merged 2026-11-18 (PR #73); manual acceptance waits for p2-weekly-hardening (D1 decided, repo secret added) | Gate 2 and security review approved round 1; non-blocking notes in the orchestrator handoff |
| p2-qa-lead | done | proposed tests await owner decision |
| p2-cso | done, merged 2026-11-18 (PR #75); threat model version 2 | Owner signed off the threat model 2026-11-21 |
| p2-audit | done | report awaits owner approval |
| p2-phase-review | done | Phase 2 code can close; owner gates R13.5 and R13.6 remain |
| p2-validate-urls | done, merged 2026-11-18 (PR #81); closes CSO P2-3 | See the handoff for review rounds |
| p2-gemini-redirects | done, merged 2026-11-18 (PR #83); closes CSO P2-5 | See the handoff |
| p2-weekly-hardening | done, merged 2026-11-18 (PR #82); closes CSO P2-1, P2-2, P2-4, P2-6 | Gate 2 approved; security review round 1 fixed (see handoff). Workflow A stays disabled until the owner's first manual run |
| p2b-prompt-data | done, merged 2026-11-21 (PR #86) | Gate 2 approved; tests in the task YAML |
| p2b-gemini-shapes | done, merged 2026-11-21 (PR #87) | Gate 2 approved; tests in the task YAML |
| p2b-unicode-digits | done, merged 2026-11-21 (PR #88) | Gate 2 approved; tests in the task YAML |
| p2b-hook-check | done, merged 2026-11-21 (PR #89) | Gate 2 approved; tests in the task YAML |
| p2b-qa-tests-batch | done, merged 2026-11-21 (PR #91) | Gate 2 approved; tests in the task YAML |
| p2b-qa-tests-factcheck | done, merged 2026-11-21 (PR #92) | Gate 2 approved; tests in the task YAML |
| p2c-gemini-escapes | done, merged 2026-11-22 (PR #97) | Gate 2 and security review approved; tests in `tests/script/test_gemini_errors.py` |
| p2c-survivor-tests | done, merged 2026-11-22 (PR #98) | Gate 2 approved; tests in `tests/script/test_survivors.py` |
| p2d-ci-triggers | done, merged 2026-11-22 (PR #102) | Gate 2 and security approved, CI green; locked test `tests/test_ci_triggers.py`; plan in the Architect's Phase 4 plan handoff, part A |

## Phase 2b module order

Planned 2026-11-21 by the Architect (`.harness/handoffs/p2b-plan.md`): phase review N1 to N5 and the QA lead's ranked tests, before Phase 4. Task files: `.harness/tasks/phase2b/00_*.yaml` to `05_*.yaml`. At most two at once; no two tasks in a wave share a path.

```
wave 1: p2b-prompt-data, p2b-gemini-shapes          (no owner decision needed)
wave 2: p2b-unicode-digits, p2b-hook-check          (after owner decisions O2 and O1)
owner dispatches the CI reports job on main
wave 3: p2b-qa-tests-batch, p2b-qa-tests-factcheck  (scope: owner decision O3)
```

Specialist reviews: security for p2b-gemini-shapes, p2b-unicode-digits and p2b-hook-check.

## Phase 2c module order

Planned 2026-11-21 by the Architect (`.harness/handoffs/p2c-plan.md`): the two Gemini exceptions that still escape, and tests for the real mutation gaps left after Phase 2b. Task files: `.harness/tasks/phase2c/00_*.yaml` and `01_*.yaml`. The two tasks share no path.

```
wave 1: p2c-gemini-escapes, p2c-survivor-tests      (no owner decision needed)
close-out merges (status.yaml), then the owner dispatches the CI reports job on main
```

Specialist reviews: security for p2c-gemini-escapes.

## Phase 2d module order

Planned 2026-11-21 by the Architect (`.harness/handoffs/p4-plan.md`, part A): CI runs once per PR update and once per push to main, after the Actions allowance ran out. Task file: `.harness/tasks/phase2d/00_ci_triggers.yaml`. Role test_author, because `ci.yml` is locked. Security review applies.

```
wave 1: p2d-ci-triggers            (no owner decision; needs the minutes to reset)
```

Its status row is in the Phase 2 status table, which the docs check reads (`### Phase 2d status` would not match its heading rule).

## Phase 4 module order

Planned 2026-11-21 by the Architect (`.harness/handoffs/p4-plan.md`, part B): YouTube only, through the first automatic upload; Instagram and TikTok deferred (owner decision O5). Task files: `.harness/tasks/phase4/00_*.yaml` to `08_*.yaml`. At most two at once; no two tasks in a wave share a path.

```
wave 1: p2d-ci-triggers, p4-licences
wave 2: p4-contracts                         (after owner decisions O1 to O3)
wave 3: p4-pick, p4-youtube
wave 4: p4-daily-workflow
owner: first live run (R17), secrets added after O1
wave 5: p4-cso, p4-qa-lead                   (reports dispatch after the close-out merges)
wave 6: p4-audit
wave 7: p4-phase-review
```

Specialist reviews: security for p4-youtube and p4-daily-workflow. No visual QA: Phase 4 changes no render code.

### Phase 4 status

| Task | Status | Notes |
|---|---|---|
| p4-contracts | done, merged 2026-11-22 (PR #104) | Gate 2 round 2 and security approved, CI green; O1 (b), O2 true, O3 default; youtube environment rule |
| p4-pick | done, merged 2026-11-22 (PR #107) | Gate 2 and security approved (Opus: publish paths keep baseline review), CI green; note: file name is not checked against id in `_load_approved` |
| p4-youtube | done, merged 2026-11-22 (PR #106) | Gate 2 and security approved, CI green; notes: log real HTTP status, check token characters before add-mask, locked test for encoded-secret redaction owed |
| p4-daily-workflow | done, merged 2026-11-22 (PRs #114 and #118) | Gate 2 and security approved on round 3, CI green; #114 merged before the round 1 and 2 fixes, #118 carried them; runbook: never re-run failed jobs while a claim is kept, check the channel first |
| p4-licences | done, merged 2026-11-22 (PR #101) | audit A1 and A3 |
| p4-cso | done, merged 2026-11-22 (PR #120) | threat model v3; owner sign-off is a go-live gate; gaps P1-2, P1-4 heavy half, P4-1, P4-2 |
| p4-audit | done, merged 2026-11-22 (PR #122) | owner approval pending; F1 paid placement flag, F2 cadence, F7 weekly audit |
| p4-qa-lead | done, merged 2026-11-22 (PR #122) | ten ranked tests, no code bug found |
| p4-phase-review | done 2026-11-22 | Phase 4 code can close; R17 not run, go-live gates and follow-up tasks T1 to T11 in the handoff |
| p4b-youtube-contracts | done, merged 2026-11-23 (PR #127) | locked tests for the YouTube client follow-ups |
| p4b-drop-cottingley | done, merged 2026-11-23 (PR #126) | merged before the first weekly-scripts run |
| p4b-youtube | done, merged 2026-11-23 (PR #129) | security reviewed |
| p4b-ledger-contracts | done, merged 2026-11-23 (PR #128) | ledger branch contracts and locked tests |
| p4b-pick-ledger | done, merged 2026-11-23 (PR #131) | security reviewed; handoff still says partial |
| p4b-ledger-workflow-tests | done, merged 2026-11-23 (PR #130) | locked workflow tests |
| p4b-ledger-workflow | done, merged 2026-11-23 (PR #132) | security reviewed; handoff still says partial |
| p4b-youtube-survivors | done, merged 2026-11-23 (PR #133) | survivor tests; closed after p4b-youtube-redact |
| p4b-render-lock-tests | done, merged 2026-11-23 (PR #134) | locked tests for the render lock |
| p4b-render-lock | done, merged 2026-11-23 (PR #136) | security reviewed; handoff still says partial; Linux proof is the owner's render.yml run |
| p4b-audit-tests | done, merged 2026-11-23 (PR #137) | locked tests for the weekly audit |
| p4b-weekly-audit | done, merged 2026-11-23 (PR #140) | security reviewed |
| p4b-youtube-redact | done, merged 2026-11-23 (PR #138) | secret redaction in YouTube errors |
| p4b-runbook | done, merged 2026-11-23 (PR #143) | go-live runbook in `docs/runbook.md` |
| p4b-cso | done, merged 2026-11-23 (PR #144) | threat model v3.1; owner sign-off is a go-live gate |
| p4b-docs | done, merged 2026-11-23 (PR #145) | go-live docs in PRD, spec, CLAUDE.md and workflow.md |
| p4c-lock-pin | done, merged 2026-11-24 (PR #149) | render lock fix |
| p4c-lock-pin-2 | done, merged 2026-11-24 (PR #157) | pydantic-core, thinc, curated-transformers pins |
| p4c-lock-pin-3 | done, merged 2026-11-24 (PR #166) | curated-transformers 0.1.1, bare Dependabot ignores |
| p4c-batch-log-reason | done, merged 2026-11-24 (PR #165) | batch warning carries the clipped reason |
| p4c-lock-pin-4 | done, merged 2026-11-24 (PR #172) | rfc3986 back to 1.5.0, csvw and rfc3986 ignored in Dependabot |
| p4c-ci-lock-resolve | done, merged 2026-11-25 (PR #179) | `lock-resolve` job in `ci.yml`; making it a required check is the owner's step |
| p4d-gemini-quota-guard | done, merged 2026-11-25 (PR #181, contracts #182) | daily-quota 429 and repeated Gemini errors stop the weekly batch; real request count logged |
| p4c-lock-pin-5 | done, merged 2026-11-25 (PR #176) | num2words back to 0.5.6, num2words, docopt and srsly ignored in Dependabot; render.yml run green on main |
| p4e-batch-split | done (PR #280; contracts #278, PLAN.md #279) | Workflow A twice a week, 4 scripts each, due 3 days after the run; security review (workflow and batch.py) |
| p4e-writer-timeout | done (PR #284; plan #283) | M2 writer timeouts: writer thinking level low, one timing log line per Gemini attempt, honest retry-timeout message; security review (gemini.py) |
| p5-hashtags | done, merged 2026-12-07 (PR #300; plan `.harness/handoffs/p5-hashtags-plan.md`, task `.harness/tasks/phase5/00_hashtags.yaml`) | visible hashtag line (#Shorts plus 3 from tags) in the YouTube description and the approval PR body; security review (youtube.py, batch.py) |
| p3e-pauses | done, merged 2026-12-07 (PR #311; fix PR #312; plan `.harness/handoffs/p3e-pauses-plan.md`, revision 2026-12-07) | one Kokoro call per narration with sentence pauses spliced at sentence-end tokens; length model counts the same pauses; security review (validate.py, kokoro.py) |
| p3e-pause-gap | done, merged 2026-12-08 (PR #316; contracts PR #314) | the silence at a sentence end, counting the gap Kokoro already left (across a Result boundary too), is capped at GAP_CAP_S 1.2 s; heavy voice test green in CI |
| p3f-compose-overrun | done, merged 2026-12-08 (PR #322; contracts PR #318) | the solid-background render stops at round(voice_s x FPS) frames, so it no longer runs past the voice; security and visual QA reviews |
| p4f-loop-line | done, merged 2026-12-08 (PR #323; contracts PR #319) | writer prompt gets hook and loop-line rules; a loop line that ends a sentence is rejected, a hook over HOOK_MAX_WORDS is flagged; new scripts only; security review |

## Phase 4b module order

Planned 2026-11-22 by the Architect (`.harness/handoffs/p4b-plan.md`): the Phase 4 phase-end review follow-ups and the owner's decisions up to go-live (PRD R18). Task files: `.harness/tasks/phase4b/00_*.yaml` to `14_*.yaml`. At most two at once; no two tasks in a wave share a path.

```
wave 1: p4b-youtube-contracts, p4b-drop-cottingley   (drop-cottingley merges before the first weekly-scripts run)
wave 2: p4b-youtube, p4b-ledger-contracts
wave 3: p4b-pick-ledger, p4b-ledger-workflow-tests
wave 4: p4b-ledger-workflow, p4b-youtube-survivors
owner: ledger bootstrap (before wave 4 merges), rulesets and deny rules (after), R17 by hand
wave 5: p4b-render-lock-tests, p4b-audit-tests
wave 6: p4b-render-lock, p4b-weekly-audit            (owner dispatches render.yml on the render-lock branch as the Linux proof)
wave 7: p4b-runbook, p4b-cso
wave 8: p4b-docs
```

Specialist reviews: security for p4b-youtube, p4b-pick-ledger, p4b-ledger-workflow, p4b-render-lock and p4b-weekly-audit. No visual QA: no render code changes, only how it is installed. Status rows for these tasks go in the `### Phase 4 status` table above.

## Phase 4e module order

Planned 2026-12-04 by the Architect (`.harness/handoffs/p4e-batch-split-plan.md`) after the owner split Workflow A into two runs a week of 4 scripts. Task file: `.harness/tasks/phase4e/00_batch_split.yaml`. The contracts commit on `plan/p4e-batch-split` (constants, tests, docs) merges right before the implementation: its tests are skipped as pending until then, but on its own it sets 4 scripts while the Sunday cron and next-Monday dates stay.

```
done 2026-12-04: p4e-batch-split (weekly-scripts stays disabled until M2)
done 2026-12-04: p4e-writer-timeout                  (M2 run 47417689664 timed out; plan .harness/handoffs/p4e-writer-timeout-plan.md; then re-run M2)
```

Status row in the `### Phase 4 status` table above.

## Phase 3 module order

Planned 2026-11-25 by the Architect (`.harness/handoffs/p3-plan.md`, revision 3, method A from `.harness/handoffs/p3-spike.md`), owner addendum 2026-11-26 (host intro and outro on a generic backdrop). Slice 1 only. Task files: `.harness/tasks/phase3/00_*.yaml` to `17_*.yaml`. At most two at once; no two tasks in a wave share a path. The contracts PR merges to main before any implementer starts (lessons.md 2026-11-25).

```
wave 1: p3-spike                              (M0 stills)
wave 2: p3-character-art                      (owner approves the still sheet)
wave 3: p3-contracts on plan/p3-contracts     (owner merges it)
wave 4: p3-validate-visuals, p3-ass-kit
wave 5: p3-character, p3-sets
wave 6: p3-sets-art, p3-cards                 (owner approves the set stills)
wave 7: p3-charts, p3-compose
wave 8: p3-router
wave 9: p3-wiring                             (M1: render.yml on sample-65s and demo-data)
```

Waves 10 to 12 (writer, batch, CSO, QA lead, phase review) were replaced on 2026-11-28 by Phase 3c below.

Specialist reviews: visual QA for every task touching `pipeline/visuals/**`, `pipeline/render/**` or `assets/**`; security for p3-compose and p3-validate-visuals.

## Phase 3h module order

Planned 2026-12-19 by the Architect (p3h-contracts), task YAMLs in `.harness/tasks/phase3h/`, at most 2 in parallel:

| Wave | Tasks | Criteria |
|---|---|---|
| 3 | p3h-look, p3h-director | R24.2, R24.3, R24.4 |
| 4 | p3h-shots-a, p3h-critic | R24.4, R24.5 |
| 5 | p3h-shots-b, p3h-act | R24.4 |
| 6 | p3h-render, p3h-repaint (then the owner dispatches the repaint) | R24.6 |
| 7 | p3h-shots-job with p3h-writer-slim-tests, then p3h-workflow-a (after p3h-workflow-a-tests) | R24.5 |
| 8 | p3h-writer-slim, p3h-cso (then the owner dispatches `shots` for the queue) | R24.3 |

Waves 9 and 10 (retirement) and gate M3b were dropped on 2026-12-26, when the owner chose the whiteboard look: Phase 3i below retires every older look first.

## Phase 3i module order

Planned 2026-12-26 by the Architect (p3i-plan), task YAMLs in `.harness/tasks/phase3i/`, at most 2 in parallel. The look is `docs/DESIGN.md`:

| Wave | Tasks | Criteria |
|---|---|---|
| 0, before Wed 2026-12-30 06:00 UTC | p3i-weekly-text-tests, then p3i-weekly-text | R25.8 |
| 1 | p3i-ink and p3i-trace in one lane; p3i-retire-tests, then p3i-retire-flat, then p3i-retire-painted in the other | R25.1, R25.2, R25.9 |
| 2 | p3i-library-contracts (after p3i-retire-tests) | |
| 3 | p3i-figure, p3i-props | R25.3 |
| 4 | p3i-globe, p3i-scenery | R25.3 |
| 5 | p3i-scene-contracts (after p3i-retire-painted) | |
| 6 | p3i-layout, p3i-checks | R25.4, R25.7 |
| any time | p3i-voice-measure (spike on `spike/gemini-voice`, after the owner reads the TTS free limit) | R26.8 |
| 7 | p3i-render; no video can be rendered from p3i-retire-flat until here. Beside it p3i-voice-contracts (after p3i-scene-contracts and p3i-voice-measure) | R25.4 |
| 7 | p3i-look-contracts, then its fix tasks; p3i-voice-wire-tests | R25.4 |
| 7b | p3i-voice, p3i-music | R26.1, R26.2, R26.4, R26.6, R26.7 |
| 7c | p3i-voice-writer | R26.5, R26.8 |
| 7d | p3i-voice-wire (after p3i-render and 7b, 7c); then p3i-voice-cso | R26.3 |
| gate G2 | Owner watches antikythera-mechanism, voiced by Gemini with the tune (plan `.harness/handoffs/p3i-voice-plan.md`) | R25.4, R26 |
| 8 | p3i-director; beside it p3i-retire-kokoro | R25.5, R26.9 |
| 9 | p3i-workflow-tests | |
| 10, 11 | p3i-workflow, then p3i-cso | R25.5 |
| gate G3 | clever-hans with no hand edits | R25.6 |

## Phase 3c module order

Planned 2026-11-28 by the Architect after the owner's M1 review (`.harness/handoffs/p3c-plan.md`): host retired, painted scenes, art overlays, deep male voice. Task files: `.harness/tasks/phase3c/`. Owner gates G1 to G4 are in the plan. Wave 1b, G2b and G5 were added after wave 1 (`.harness/handoffs/p3c-wave1b-plan.md`).

Re-planned 2026-12-01 (`.harness/handoffs/p3c-replan-animation.md`): diagram scenes for chart and steps scripts, the am_liam voice (G1b), the G2b remainder and G6.

```
done: p3c-voice-samples, p3c-render-spike, p3c-motion-spike, p3c-blender-spike, p3c-flux-client, p3c-contracts-voice
done 2026-12-02: p3c-voice-liam, p3c-diagram-spike, p3c-contracts-voice-liam, p3c-contracts-script, p3c-contracts-diagram-script, p3c-validate-images, p3c-syllables, p3c-contracts-render, p3c-contracts-render-rest, p3c-contracts-diagram-render, p3c-overlays, p3c-compose-stills, p3c-paint, p3c-batch-images, p3c-writer-images, p3c-compose-motion, p3c-weekly-images, p3c-diagram, p3c-router-paint
done 2026-12-03: p3c-router-diagram, p3c-retire-host, p3c-cso, p3c-audit, p3c-render-fixes
done 2026-12-04: p3c-statement-check, p3c-diagram-scenes, p3c-qa-lead, p3c-phase-review
open: M2 (owner's first Workflow A run, R13.5)
wave 9: p3c-diagram
wave 9b: p3c-compose-motion
wave 10: p3c-router-paint                      (M1 painted re-render)
wave 11: p3c-router-diagram                    (M1b diagram render)
wave 12: p3c-weekly-images, p3c-retire-host
wave 12b: p3c-render-fixes                     (M1 visual QA: ripples edge, last fog tail)
wave 12c: p3c-statement-check (now), p3c-diagram-scenes (after p3c-render-fixes)   (P3c-1, M1b visual QA)
wave 13: p3c-cso, p3c-audit
wave 14: p3c-qa-lead
wave 15: p3c-phase-review                      (M2: first Workflow A run)
```

p3c-i2v-spike: nothing waits for it (G5, recommended no-go).

Specialist reviews: visual QA for overlays, compose-stills, compose-motion, router-paint, diagram and router-diagram; security for flux-client (by hand), validate-images, batch-images, compose-stills, compose-motion, weekly-images and router-diagram.

### Phase 3 status

| Task | Status | Notes |
|---|---|---|
| p3-spike | done | method A chosen by the owner 2026-11-25 |
| p3-character-art | done | owner approved the still sheet 2026-11-26 (PR #187) |
| p3-contracts | done (PR #188) | constants, art model, stubs, locked tests, fixtures, sample-65s visuals |
| p3-validate-visuals | done | wave 4, merged |
| p3-ass-kit | done | wave 4, merged |
| p3-character | done | wave 5, merged |
| p3-sets | done | wave 5, merged; push-in anchoring checked at M1 (backlog) |
| p3-sets-art | done (PR #199) | owner approved runner stills 2026-11-26; spike branch deleted |
| p3-cards | done (PR #198) | needed 3 rounds; Architect fixed the text-fit estimate; regression tests via PR #197 |
| p3-charts | done (PR #201) | round 1 fixed unescaped ASS override tags; regression test via PR #200 |
| p3-compose | done (PR #202) | heavy test ran in CI |
| p3-router | done | wave 8; locked test fixture needed `model_validate_json` (CONTRACT_CHANGE) |
| p3-wiring | done (PR #206) | wave 9; render_one writes scenes.ass and passes it to compose; heavy acceptance ran in CI |
| p3b-host-placement | done | push_in zooms about the frame centre via `\move`, `\org` dropped; render check is the owner's M1 re-render |
| p3b-host-lipsync | done (PR #210) | mouth state machine over loudness windows; body cuts only at bob half-cycles and blinks |
| p3b-lipsync-wiring | done (PR #214) | `voice_levels` reads voice.wav and the router passes levels to the host; acceptance test fixed on `plan/p3b-lipsync-wiring-tests` (PR #213); owner still watches the mouth in a render |
| p3c-voice-samples | done | owner picked bm_lewis at 0.9 (G1) 2026-11-28; `spike/p3c-voice` is to be deleted |
| p3c-render-spike | done | owner approved K1 4x, F1, T1 and the Flux stills (G2 partial); G4 decided: Workflow A. `spike/p3c-paint` kept until the motion spike copies its code |
| p3c-motion-spike | done | re-run 2026-12-01 made 19 of 19 real paintings; painted baseline accepted (G2b in part); results in `.harness/handoffs/p3c-motion-spike.md` |
| p3c-blender-spike | done | owner chose hybrid 2026-11-29: Blender is a later phase, nothing in Phase 3c |
| p3c-flux-client | done (PR #223) | stdlib Cloudflare Flux client; wiring into the painting stage is next |
| p3c-contracts-voice | done (PR #226) | bm_lewis pin, syllable rate constants, locked length tests (`test_validate_length.py` skipped until p3c-syllables); the length decision is predicted seconds, words are a size cap |
| p3c-voice-liam | done | spike; owner chose `am_liam` at 0.75 (G1b) 2026-12-01 |
| p3c-diagram-spike | done | spike; owner chose the D3 teal palette, no particles, no title kind, a bigger layout with real motion (G6) 2026-12-01; handoff brought to main with the 2026-12-02 docs branch |
| p3c-contracts-voice-liam | done (PR #237) | am_liam pin and 0.75 speed |
| p3c-contracts-script | done (PR #238) | painted script contracts and locked tests |
| p3c-contracts-diagram-script | done (PR #239) | diagram scene contracts (G6) |
| p3c-validate-images | done (PR #240) | validates painted and diagram scene data |
| p3c-syllables | done (PR #241) | predicted spoken length from syllables and full stops |
| p3c-contracts-render | done (PR #242) | painted render constants and compose contracts; split into compose-motion and contracts-render-rest |
| p3c-contracts-render-rest | done (PR #245) | locked tests for router, render_one and the weekly paint job |
| p3c-overlays | done (PR #246) | count-up overlays; visual QA of real frames still owed |
| p3c-compose-stills | done (PR #244) | painted shots, K1 zoom, T1 xfade; heavy test passed in CI after `stills_kit` probe fix (PR #248); visual QA still owed |
| p3c-paint | done (PR #249) | Flux painting stage; test helper fixed on PR #247; three round 1 fixes have no regression tests (locked) |
| p3c-batch-images | done (PR #250) | overlay and diagram checks in the batch; whitespace-only value fix has no regression test (locked) |
| p3c-writer-images | done (PR #252) | writer schema and prompt with the spike wording |
| p3c-contracts-diagram-render | done (PR #251) | diagram render contracts plus the statement line (owner decision 2026-12-02), `diagram.statement_events` |
| p3c-compose-motion | done (PR #253) | fog, ripples, particles and iris reveal; calm-top fix keeps rows above 672 out of displace; PR CI never ran on the final head, main CI green |
| p3c-weekly-images | done (PR #254) | paint job in the weekly workflow; prunes old paintings after checkout; Cloudflare secrets owed before M2 |
| p3c-diagram | done (PR #256) | counter, percent, compare and steps diagrams plus the statement line; imports overlays' private font reader; layout numbers still private (backlog) |
| p3c-router-paint | done (PR #257) | painted shots and overlays, host modules deleted; merged before visual QA, so the M1 re-render runs on main |
| p3c-router-diagram | done (PR #260) | diagram scripts get one background, one diagram per keyed scene and a statement per scene; heavy acceptance green in CI; visual QA waits for the M1b render |
| p3c-retire-host | done (PR #261) | host constants, HostArt and host assets removed; DATA_PANEL, CARD_FONT_SIZE and CARD_ACCENT_RGB kept (still used) |
| p3c-cso | done (PR #264) | threat model v4 for Cloudflare paintings and diagram scenes; owner signed off 2026-12-03; P3c-1 fixed by p3c-statement-check |
| p3c-audit | done (PR #265) | Auditor report for Cloudflare, FLUX.1 schnell and YouTube terms; owner approved 2026-12-03 |
| p3c-render-fixes | done (PR #267) | ripples gbrp round trip on an aligned width; last reveal runs to the overlay end; heavy test green in CI; visual QA of a fresh render still owed |
| p3c-statement-check | done (PR #270) | statement line capped at 40, numbers exact-checked, shown on a Text: line in the PR body; one unit per compare; closes P3c-1 |
| p3c-diagram-scenes | done (PR #271) | keyless scenes clear the diagram and show their statement large; labels keep their written case; heavy render test green in CI; the diagram-demo re-render passed visual QA (run 47346241028) |
| p3c-qa-lead | done | read-only review of CI reports run 47346800257; 14 proposed tests in the handoff and backlog; its voice-end bug was refuted (align clamps word ends) |
| p3c-phase-review | done | Phase 3c code can close; F1 cadence, F2 R22.3 rewrite and F3 Sunday cron are owner items before M2 and go-live (backlog) |
| p3g-contracts-spec | done (PR #330, fix #331) | toon spec models and constants, fixtures, world.json, locked tests for R23.1 to R23.5; the workflow shell tests are proven only in CI |
| p3g-validate | done (PR #334, cue tests #332 and #333) | validate.py enforces the toon caps; the locked-test bug was fixed on main (#333) |
| p3g-paint-sprites | done (PR #335) | paint job writes `<cast id>.jpg` sprites for scripts with a cast; paint report capped at PAINT_REPORT_MAX_CHARS | |
| p3g-writer-length | done (contract fixes PRs #338, #341) | locked test: the writer prompt gives a scene count and a per-scene word budget, derived from constants |
| p3g-writer | done (PR #339) | writer returns `cast` and flat toon fields per scene in one call, with a per-scene budget (superseded by p3g-writer-retry: 20 words a scene). Its length bug (weekly-scripts run 48794407872, four scripts left out) is fixed by p3g-writer-retry; the real run is still owed (backlog) |
| p3g-batch | done (PR #340) | exact check of toon counter, grid, locate and headline numbers; PR body shows the cast and one `Spec:` line per scene |
| p3g-respec | done (PR #342; scripts PR #343, 2026-12-12) | `respec` dispatch gives up to 4 approved scripts with no cast a toon spec; a run that respecs nothing ends red (expected). Its weekday rule is replaced by p3g-respec-guard |
| p3g-gen-check | done | handoff `.harness/handoffs/p3g-gen-check.md`; T8 decided go on 2026-12-12 (plan rules and M3 pass bar) |
| p3g-writer-retry-contracts | done (PR #347) | locked constants and tests for the writer length fix and the Pacific respec guard (`.harness/handoffs/p3g-writer-retry-plan.md`) |
| p3g-respec-guard | done (PR #348) | respec refused on the writer's Pacific quota days (`RESPEC_BLOCKED_WEEKDAYS`, `GEMINI_QUOTA_LAG_HOURS`) |
| p3g-writer-retry-tests | done (PR #349) | the always-failing fake writer in `test_survivors.py` accepts the retry reason |
| p3g-writer-retry | done (PR #350) | per-scene budget (`SCENE_WORDS` 20) that clears the floor, retry with the first rejection's reason, reason logged, generate job 60 minutes. Owner's real weekly-scripts run still owed (backlog row 101) |
| p3g-spec-rules-contracts | done (PR #355) | locked T8 writer and validate rules, `CastMember.kind`; respec widening dropped |
| p3g-spec-rules | done (PR #357, strip #356) | validate rejects the T8 faults; six queued toon specs stripped until a respec |
| p3g-spec-writer | done (PR #359) | writer prompt and cleaning carry the T8 rules: `tests/script/test_spec_writer.py` (deleted by p3i-retire-tests) |
| p3g-contracts-render | done (PR #363) | toon renderer contracts, locked tests per module, golden plans, YAMLs 14 to 22. Next: wave 7 p3g-sprites and p3g-globe, then p3g-key-check; wave 8 p3g-layout and p3g-effects; wave 9 p3g-scene; wave 10 p3g-checks; then p3g-compose-toon and p3g-wire. Each task's criterion is the `acceptance` test in its YAML under `.harness/tasks/phase3g/` |
| p3g-globe | done (PR #365) | `pipeline/visuals/toon/globe.py`, wave 7 |
| p3g-sprites-test | done (PR #366) | Architect ruling: the heavy decode test image is 540x660, inside the Flux size bounds |
| p3g-sprites | done (PR #367) | `pipeline/visuals/toon/sprites.py`, wave 7; heavy decode tests green in CI |
| p3g-key-check-tests | done (PR #368) | Architect ruling: the downloaded key report is `keys/report.md` |
| p3g-key-check | done (PR #369) | `preflight.py` and the `key-check` job in weekly_scripts.yml; shell tests green in CI |
| p3g-effects | done (PR #371) | `pipeline/visuals/toon/effects.py`, wave 8; visual QA deferred to p3g-scene |
| p3g-layout | done (PR #372) | `pipeline/visuals/toon/layout.py`, wave 8 |
| p3g-scene-tests | done (PR #374) | Architect ruling: paint-demo golden plan regenerated without the slide trail |
| p3g-scene | done (PR #375) | `pipeline/visuals/toon/scene.py`, wave 9; `test_scene.py`, `test_golden.py` (deleted by p3i-retire-tests) |
| p3g-checks | done (PR #376) | `pipeline/visuals/toon/checks.py`, wave 10; `test_checks.py` (deleted by p3i-retire-tests) |
| p3g-compose-toon | done (PR #377) | wave 10; `test_layer.py` (deleted by p3i-retire-tests), `test_compose_toon.py`, `test_captions_toon.py` |
| p3g-wire | done (PR #378) | wave 11; `test_wire.py` (sprite and timing tests kept), `test_render_one_toon.py` (deleted by p3i-retire-tests). Next: timed render of a cast script, visual QA, gate M3 |
| p3h-spike-shots | done (PR #389) | wave 1; hero, x-ray and locate shots in the 4a look (`spike/shots/`) |
| p3h-spike-act | done (PR #388) | wave 1; stickman act shot spike (`spike/act/`) |
| p3h-spike-director | done (PR #390) | wave 1; beats, director dry run, critic probe, dispatch-only workflow. Run 50509939379: 20 beats and 20 shots valid first try, critic caught the swapped pair |
| p3h-spike-look | done (PR #394) | look fix: dust opt-in, lit maps, ice tint, re-paired act stills |
| p3h-spike-look2 | done (PR #396) | look fix: glow removed, grain 3 |
| p3h-contracts | done (PR #397) | shot library contracts, locked tests, YAMLs 06 to 20 |
| p3h-look | done (PR #399) | wave 3; channel look in numpy, one antialiased rasterizer |
| p3h-director | done (PR #398) | wave 3; beat split, shot plan checks, Gemini director. Tests emptied by p3i-scene-contracts; replaced by `tests/script/test_director_board.py` (p3i-director) |
| p3h-critic | done (PR #404) | wave 4; critic and the image-capable Gemini call |
| p3h-shots-a | done (PR #410, constants #403) | wave 4; `posed.py`: hero, many, versus, cause, detail |
| p3h-act | done (PR #407) | wave 5; the stickman act shot |
| p3h-shots-b | done (PR #415, rulings #408, #409, #412) | wave 5; `moving.py`: locate, timeline, xray, crack, travel |
| p3h-render | done (PR #417, rulings #414) | wave 6; `shots/__init__.py`, critic frames, routing. Owed: a render.yml run on painted sprites, its visual QA and frame time |
| p3h-repaint | done (PR #418, tests #413) | wave 6; `repaint` dispatch of weekly-scripts. First run 2026-12-26 (images PR #422) |
| p3h-shots-polish | done (PR #423, rulings #420) | wave 6; visual fixes, `-max_pixels` decode limit |
| p3h-workflow-a-tests | done (PR #421) | wave 7; contract of the shot jobs, artifact binding by id |
| p3h-workflow-a | done (PR #426) | wave 7; director, frames and critic jobs and the `shots` dispatch in weekly-scripts. Never run on GitHub yet |
| p3h-writer-slim-tests | done (PR #427, contract #428) | wave 7; toon spec tests moved to respec |
| p3h-shots-job | done (PR #425) | wave 7; `shots_job.py`: direct, critic, report |
| p3h-key-fill | done (PR #429) | key check and cutout fill; sprites are judged on edges |
| p3h-writer-slim | done (PR #432) | wave 8; the writer keeps the cast and writes no toon spec. P3h-4 closed by PR #433 |
| p3h-shots-fix | done (PR #440) | real counts, date ruler, silent stickman |
| p3h-director-fix | done (PR #441) | hook sentences as beats, truthful counts and dates |
| p3h-director-counts | done (PR #442) | two `many` shots may follow each other when counts differ. Tests emptied by p3i-scene-contracts; replaced by `tests/script/test_director_board.py` (p3i-director) |
| p3h-detail-xray | done (PR #443) | detail shots clear of captions, smoother edges, x-ray opens closed |
| p3i-plan | done (PR #449) | whiteboard contracts, wave 1 locked tests, 21 YAMLs; old looks retire first |
| p3i-weekly-text-tests | done (PR #448) | locked weekly tests that demanded the old jobs cleared |
| p3i-weekly-text | done (PR #455) | weekly run writes and checks scripts only; paint runs only on `repaint` |
| p3i-trace | done (PR #457) | painted line art to vector rings; 51 committed sprites trace, one refused for low match |
| p3i-ink-fullscreen | done (PR #458) | contract fix: the drawing fills the whole frame, outlined caption over it |
| p3i-ink | done (PR #460) | pen, hand lettering with per-letter widths, paint and the one-take camera |
| p3i-retire-tests | done (PR #462) | old renderers' locked tests cleared, frame pool and `board.render` contracts; owner approved the list |
| p3i-retire-flat | done (PR #464) | flat shot library, toon scenes and spikes deleted; frame pool in `board/frames.py`; `render_one` calls `board.render` |
| p3i-retire-painted | done (PR #466) | painted compose, router, sets, overlays, diagrams and respec deleted |
| p3i-library-contracts | done (PR #468) | stubs, constants and locked tests of figure, props, globe and scenery |
| p3i-figure | done (PR #470) | `board/figure.py`: figure, five outfits, eight actions; Gate 2 and visual QA |
| p3i-props | done (PR #472) | `board/props.py`: calendar, counted copies, lettered numbers; Gate 2 and visual QA |
| p3i-globe | done (PR #474) | `board/globe.py`: the globe with named places; Gate 2 |
| p3i-scenery | done (PR #477) | `board/scenery/`: sea, seabed, land, ice, street, room and sky sets with a name slab; Gate 2, frames rendered by the orchestrator |
| p3i-scene-contracts | done (PR #491) | BoardPlan schema, built-scene types, stubs and locked tests for wave 6 to 8; the emptied files (art.py, test_sets_art.py, test_approved_queue.py, test_director.py, test_director_counts.py) are deleted at the start of p3i-voice-contracts |
| p3i-layout | done (PR #494) | stations, cues and camera path; visual QA follow-ups in `.harness/handoffs/p3i-render-visual-qa.md` |
| p3i-checks | done (PR #493) | the owner's look rules as checks on the built scene |
| p3i-voice-contracts | done (PR #497) | voice, tune and reveal contracts; wire tests split into p3i-voice-wire-tests |
| p3i-render | done (PR #495) | whiteboard renderer; visual QA findings go to p3i-look-contracts |
| p3i-look-contracts | done (PR #499) | rules and tests for the first render's look findings; fix tasks run 45, 44, 46, 47; a hard colour edge between two different sets is accepted, a paper gap or broken floor line is not |
| p3i-look-art | done (PR #502) | place coloured and zoomed, sky behind the subject, seamless sets; the valleys and street plaza still need visual QA on the re-render |
| p3i-look-layout | done (PR #504) | rest inside one set, hold for a late word, place slot; the raised last beat and corner glides still need visual QA |
| p3i-look-checks | done (PR #506) | empty, set and place checks on the built scene |
| p3i-look-captions | done (PR #508) | captions break at sentence ends; one critic frame a beat |
| p3i-look-land | done (PR #510) | Architect: contracts and tasks for the land sky, place zoom inside the reveal and stack order; next p3i-land-art, p3i-land-layout, p3i-land-checks |
| p3i-voice-measure | done (PR #490) | six Gemini takes measured (run 52527901068): about 0.78 s a thinking pause, 0.232 s a syllable; results in its handoff, nothing changed in code |
