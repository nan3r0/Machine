# Handoff: p3c-phase-review

## Goal
Phase-end review of Phase 3 (slice 1 and 3c), following HARNESS.md 6b. It checks the merged code against PLAN.md section 11's done line ("two videos on similar topics look clearly different") and the owner's directions of 2026-11-28, 2026-12-01 and 2026-12-03. It maps the Phase 3c PRD criteria to tests or evidence, checks the docs against the code, and lists what still blocks M2 (R13.5) and go-live.

## Status
done (read-only). Phase 3c code can close: every build task is in status.yaml and nothing in the code blocks. Phase 3 cannot close yet: M2 has not run, the F2 rewrite of R22.3 is owed, and the phase close-out docs below are owed.

## What changed (and why)
none (read-only review). The orchestrator added the findings to `.harness/backlog.md`, closed backlog row 62 and marked the task done.

## Decisions made
- Owner directions are delivered in the code:
  - The host is retired. No host modules or `POSES` remain.
  - "story" and "map" (`PAINTED_TEMPLATES`, constants.py:164) are painted by Flux, with the C1 chain to `CHAIN_END_ZOOM` 1.25, per-scene motion layers, overlays and the O2 reveal (router.py:61-98).
  - "chart" and "steps" (constants.py:214) render as D3 diagram videos with zero Flux calls: `plan_shots` returns [] for them (router.py:75), and `diagram_lines` replaces the set path (router.py:134).
  - Decisions (a) to (d) of 2026-12-03 are built: (a) and (b) a keyless scene shows its statement large and holds no earlier diagram (router.py:162-166); (c) labels keep their written case; (d) compare values share one unit (test_statement_check).
  - The voice is `am_liam` at 0.75 (constants.py:29-30).
- The done line is met by the contrast between templates: paint-demo (story, painted) and diagram-demo (chart, D3) share a topic (the sailing stones of Death Valley), look entirely different, and both passed visual QA. Two painted videos looking alike is backlog row 66 (owner accepted the risk).
- Backlog row 62 closes: run 47346241028 passed visual QA. Rows 77 and 78 stay open.

## Findings
- F1 medium, go-live blocker: the cadence contradicts itself. PRD.md:198 (R18) says "7 a week" and `SCRIPTS_PER_BATCH` is 7 (spec.md:96); the 2026-12-03 p3c-audit decision (PRD.md:302) says "keep 3 to 4 videos a week until monetisation is approved". At go-live, daily-publish posts 7 a week against that decision, or the owner merges only 3 to 4 and the daily cron goes red with "queue empty" on off days. Fix: the owner confirms the cadence in PRD section 7; if 3 to 4, bring back the dropped T7 (constants, batch tests, cron days in `daily_publish.yml:6`).
- F2 medium, M2 blocker: R22.3 (PRD.md:133) asks for a PR "whose scripts choose sets and poses", and poses no longer exist, so nobody can say whether M2 passed. Fix: rewrite R22.3 against R19c, R19d, R20.6 and R21d: the PR's story and map scripts carry prompts and their `queue/images/<id>/<n>.jpg`; chart and steps scripts carry diagrams and "Text:" lines; the flags read well on mobile. The same stale wording is in R21.2 (:127) and R19.3 (:116), and R22.2 (:132) still names the p3-wiring branch.
- F3 medium, operational: `weekly_scripts.yml:5` runs `0 6 * * 0` and the workflow is active (checked 2026-12-04), so the next run, 2026-12-06 06:00 UTC, would be M2 unattended. Orchestrator correction: the reviewer's first scenario (secrets missing, every prompt flagged) does not apply; both Cloudflare secrets are set (`gh secret list`, 2026-12-04). The rest stands: a hand dispatch the same UTC day breaks the one-Flux-job-a-day rule (lessons.md 2026-11-29), and the run would happen before F2 and the writer quota decision. Fix: disable weekly-scripts until M2 is ready, or accept the Sunday run as M2.
- N1 note: paint treats a missing secret like a per-image failure (one flag per prompt, up to 56 lines). Stopping the batch on the first "not set" error, as for the quota, would be cleaner. PR body size risk is backlog row 67.
- N2 note: R20.5 names sample-65s and paint-demo, but the budget test is a synthetic 90 s, 8-shot render from paint-demo's stills (test_compose_motion.py:73-95). sample-65s's real compose time is evidenced only by the M1 render.yml runs.

## PRD coverage (mapped by test file name and grep hits, tests not opened)
There is no R20c. The painted render rules are R20.1 to R20.6, tagged Phase 3c.

| Criteria | Covered by |
|---|---|
| R19c | test_validate_visuals, test_render_constants_paint |
| R19d.1 to R19d.3 | test_validate_diagram |
| R19d.4 and the one-unit compare rule | test_statement_check |
| R20.2 | test_router |
| R20.3 | test_compose_stills, test_compose_motion, test_reveal_tail, test_ripples_edge |
| R20.4 | test_sets, test_push_in |
| R20.5 | test_compose_motion (see N2) |
| R20.6 | test_paint, test_weekly_images |
| R20d.1 to R20d.3 | test_diagram, test_diagram_scenes, test_router_diagram, test_router_diagram_clear, test_render_constants_diagram |
| R20d.4 | heavy test_diagram_render, plus run 47346241028 |
| R21c | test_generate_visuals, test_batch_visuals |
| R21d | test_generate_diagram, test_batch_diagram, test_statement_check |

Missing evidence for the done line and M1: the render.yml run ids of the sample-65s and paint-demo re-renders after PR #267, and a record that the owner watched the mp4s (R22.2).

## Tried and abandoned
none

## Known risks
- The writer's free limit is 20 requests a day, but spec.md:99 says each model's daily limit must cover 28 HTTP requests. The R13.5 PR may hold fewer than 7 scripts. The owner's decision on fitting a batch under the limit is still open.
- The writer picks the template, and the template decides the look, so the weekly mix of painted and diagram videos is not controlled.

## Next step
Before M2 (owner): F3 (disable the cron or accept the Sunday run as M2); backlog row 71 (Cloudflare steps in the runbook); decide how a batch fits under the writer quota; rewrite R22.3 (F2); dispatch M2 by hand on a day no other Flux job runs.

Go-live then also needs R17, the `main` and `ledger` rulesets and the agent deny rules, F8 (log and artifact retention), the F1 cadence decision, R18 updated to threat model v4.1, and re-enabling daily-publish last.

## Docs
Owed at phase close-out (logged in `.harness/backlog.md`; none changes behaviour, but each line is false today):
- PLAN.md :55, :57, :103 and :133-134 name matplotlib, Manim and Pexels; :207 maps chart to charts and story to "Flux scenes + b-roll"; :335 "Chart + Flux + b-roll".
- architecture.md: no Phase 3c section (sections 1, 2, 4 and 7 owe the painted and diagram paths, the paint job and the voice); :150 gives the bm_lewis syllable fit (current fit is spec.md:81).
- spec.md: section 2 has no Phase 3 layout (`pipeline/visuals/*`, `queue/images/`); section 5 omits the two Cloudflare secrets and the read-only paint job; section 7 should say Phase 3 adds no dependency.
- PRD.md :24 still describes the slice 1 host, sets and cards; R18 (:198) names threat model v3.1; R22.3 per F2.
- `.harness/backlog.md`: row 62 closed (done).

## Evidence
Read-only; nothing run. Read: the task YAML, PLAN.md sections 2, 3, 6 and 11 (by grep), p3c-replan-animation.md, p3c-qa-lead.md, p3c-diagram-scenes.md, p4-phase-review.md, orchestrator.md; PRD.md :20-27, :105-174 and :280-309, spec.md :1-152, architecture.md (by grep), status.yaml, backlog.md :55-83; router.py :55-168, paint.py, flux_cf.py (secret handling), constants.py (by grep), weekly_scripts.yml :100-330; the fixture topics and templates, the committed paintings under queue/images, and the test file list. The orchestrator checked `gh workflow list --all` and `gh secret list`.
