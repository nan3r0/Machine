# Handoff: docs-p3-closeout

## Goal
Docs-only Phase 3 close-out (Architect). Close backlog rows 87 (Phase 3 close-out docs), 71 (runbook Cloudflare steps, threat model P3c-6), 58 (architecture.md lip sync weak point) and 85 (F3 Sunday cron). Branch `docs/p3-closeout` from origin/main at 85a86af. Row numbers are line numbers in `.harness/backlog.md`.

## Status
done (docs only; owner questions below block nothing in this branch)

## What changed
- PLAN.md
  - Section 2 mermaid: Workflow A gains the `paint` job (Cloudflare Flux, `queue/images/id/n.jpg`) before the PR; Workflow B's visuals are libass diagrams (chart, steps) and committed paintings (story, map), b-roll shown as deferred (p3-plan D10). The ASCII line now reads "diagrams / paintings / b-roll deferred", same width.
  - Section 3: AI images row says only story and map scripts are painted, in Workflow A, committed for owner review, and the square painting is centre-cropped to 9:16 (F1, gate G2), replacing the blurred fill. Charts row: libass drawings, no Flux call, no drawing package (p3-plan D3, owner 2026-12-01, G6). Stock motion row marked "Deferred out of Phase 3 (D10)"; its terms are kept for if it returns.
  - Section 6 item 1, section 8 Workflow B step 4, section 10 Copyright row and section 11 Phase 3 Goal column: the template mapping, the render reading committed paintings with no API call, b-roll deferred, paintings under the standing paragraph in `assets/LICENSES.md` (owner, 2026-12-03). The Phase 3 Done-when column is unchanged.
- PRD.md: line 24 rewritten to the current state (host slice replaced by Phase 3c, M0, M1, M1b and M2 passed, Phase 3 closes once R22.2's M1 evidence is recorded; R13.5's first run 47417689664 timed out and the rerun 47451416305 wrote 3 of 4 scripts). R18 now names threat model v4.1 (signed off 2026-12-04) instead of v3.1.
- architecture.md: new section 1b (Phase 3c visuals: paint job, router, compose, with a flowchart). Section 2 layers table gains the visuals modules, and the "imports only point upward" sentence is replaced by the real edges (compose imports router's `Shot` and `Reveal`; visuals use `render/captions_ass.escape_ass_text`). Section 4 gains four Phase 3c decisions (G4 a, libass diagrams, centre crop and Ken Burns, character retired) and the docs-check bullet lists all its checks (orchestrator open item, the old ":54"). Section 7: the word-count length bullet is removed (the syllable check exists), the bm_lewis fit bullet now gives the am_liam fit (`SPEECH_SYLLABLES_PER_MIN`, `SPEECH_FULL_STOP_PAUSE_S` at 0, largest residual 3.34 s), and "Workflow A stays disabled" now says it is active.
- spec.md: section 2 gains the Phase 3 layout (`pipeline/visuals/*`, `assets/sets/`, `queue/images/`) and an import rule that matches the code; section 5 gains the Cloudflare secrets and paint job bullet; section 7 says Phase 3 adds no dependency.
- docs/runbook.md: new section 8, Cloudflare and the paintings: token setup and scope, rotation, the daily quota, a prompt edit not repainting, deleting a painting, removing one already public. Sections 1 to 7 are not renumbered.
- .harness/backlog.md: rows 58, 71, 85 and 87 marked `done: docs/p3-closeout` with the reason.

## Decisions made
- B-roll is deferred, not retired: p3-plan D10 (owner, 2026-11-25) defers it out of Phase 3 and says it narrows the PLAN section 11 Phase 3 line. So the Pexels and b-roll lines are annotated as deferred, not deleted, and the Phase 3 Goal column is narrowed. The Done-when column is not touched.
- matplotlib and Manim replaced by libass diagrams: p3-plan D3 (no new drawing package, owner 2026-11-25), the 2026-12-01 re-plan and G6, and p3c-replan-animation.md:85 and :242, which flag PLAN section 3 for this change at close-out.
- Blurred fill replaced by centre crop: owner gate G2 (F1, 2026-11-28), `IMAGE_FIT = "crop"`.
- Phase 3 is not called closed. M1b is done (backlog line 62: re-render run 47346241028 passed visual QA 2026-12-04), so the open item is backlog line 88 (M1 run ids and the owner having watched the mp4s, R22.2).
- Runbook section 8 is a new section so the cited sections 5 and 7 keep their numbers. Dashboard steps the repo does not record are marked "owner to confirm".
- `docs/threat-model.md` is left alone (the CSO owns it). P3c-6 there should be closed by the CSO.

## Tried and abandoned
none

## Known risks
- The runbook's GitHub and Cloudflare menu paths are not verified from the repo; each is marked "owner to confirm".
- `architecture.md` section 2 lists the visuals modules in the Domain layer by judgement; flux_cf is the adapter and paint.py the wiring.

## Next step
Owner: push `docs/p3-closeout`, open the PR with the body below, answer the owner questions. CSO: close P3c-6 in the threat model. Orchestrator close-out: update the CLAUDE.md status (see Docs).

## Docs
- Changed here: PLAN.md, PRD.md, architecture.md, spec.md, docs/runbook.md, .harness/backlog.md.
- Owed, not in this branch:
  - CLAUDE.md Status still says "Owed: a diagram-demo re-render with visual QA". Backlog line 62 records it passed on 2026-12-04 (run 47346241028). It also says "Next: p3c-qa-lead and p3c-phase-review", both done.
  - `docs/threat-model.md` P3c-6 (line 259) and section 4.12 "runbook owed" notes: the CSO closes them now that runbook section 8 exists.
  - PLAN.md section 6 item 6 ("start at 3–4/week") and the Workflow A mermaid title ("Sun 06:00 UTC") are stale against the 2026-12-04 cadence decisions (7 a week; Wednesday and Saturday). Outside row 87, left for the owner.

## Evidence
- `python tests/docs_check.py`: docs check passed.
- `python -m pytest .harness/tests -q`: 90 passed (system Python; no repo `.venv` exists).
- Stale-term grep (`matplotlib|Manim|Pexels|Pixabay|host|bm_lewis|v3\.1|sets and poses`) over PLAN.md, architecture.md, spec.md, PRD.md. Remaining hits and why they stay:
  - PLAN.md:26 ("public hosting") and PRD.md:187 ("allowed host"), PRD.md:240 ("video hosting"): other meanings of the word.
  - PLAN.md:58, :135, :324: Pexels and Pixabay marked deferred (D10); owner question 1.
  - PRD.md:109 and :111: the dated "Superseded in part (2026-11-28)" banner and the slice 1 goal under it.
  - PRD.md:114, :119, :120: requirement rows that already carry their dated retirement notes (2026-12-03, Phase 3c).
  - PRD.md:131: R22.1 M0, done 2026-11-25 and 2026-11-26 (history).
  - PRD.md:237, :243, :291 to :295, :301: dated decision-log entries.
- `git diff --stat origin/main...` lists only the six docs above plus this handoff.

## Owner questions
1. B-roll: p3-plan D10 deferred it out of Phase 3. Retire it for good (drop the Pexels and Pixabay rows and nodes from PLAN.md), or keep it as a later phase? Until you say, PLAN.md marks it deferred.
2. PLAN.md section 11, Phase 3 Done-when "Two videos on similar topics look clearly different": what evidence meets it? Suggested: the M1 renders (sample-65s and paint-demo) and the M1b diagram-demo render, which are different templates on different topics. The line is unchanged until you decide.
3. R22.2 (M1): please confirm you watched the post-#267 sample-65s and paint-demo mp4s, and give the render.yml run ids (backlog line 88). Phase 3 closes once that is recorded.
4. R13.5 asks for a PR with `SCRIPTS_PER_BATCH` scripts; the rerun 47451416305 (after the first run 47417689664 timed out) wrote 3 of 4 (blc1 left out, narration too short) and you approved PR #286 as the M2 pass. Does that count as R13.5 met, so Phase 2 can be called closed?

## PR body
Title: Phase 3 close-out docs

Docs-only close-out of Phase 3. Closes backlog rows 58, 71, 85 and 87.

- PLAN.md: visuals now match the build (libass diagrams for chart and steps, Flux paintings made in Workflow A and committed for review, centre crop instead of blurred fill). B-roll and Pexels are marked deferred (p3-plan D10), not removed. The Phase 3 Done-when line is unchanged.
- PRD.md: the current-phase paragraph is rewritten (host slice replaced by Phase 3c; M0, M1, M1b and M2 passed). R18 now names threat model v4.1, signed off 2026-12-04, instead of v3.1.
- architecture.md: new Phase 3c visuals section, layer table and real import edges, Phase 3c decisions, am_liam syllable fit.
- spec.md: Phase 3 layout, Cloudflare secrets and paint job, no new dependency.
- docs/runbook.md: new section 8 for Cloudflare (token, rotation, quota, deleting and removing paintings). Menu paths the repo does not record are marked "owner to confirm".

Owner questions (details in `.harness/handoffs/docs-p3-closeout.md`):
1. Retire b-roll for good, or keep it deferred?
2. What evidence meets the Phase 3 Done-when line?
3. Confirm you watched the M1 mp4s and give the run ids (backlog line 88); Phase 3 closes after that.
4. Does the rerun 47451416305 (3 of 4 scripts) count as R13.5 met?

🤖 Generated with [Claude Code](https://claude.com/claude-code)
