# Handoff: p3h-quota-research (Architect, Phase 3h wave 1, order step 3)

## Goal
Read Google's Gemini rate-limit and image input docs, record the dated facts in PRD.md section 7 and
fill the quota table in `.harness/handoffs/p3h-plan.md` before p3h-contracts.

## Status
Done (docs only). Branch `docs/p3h-quota-research`, committed, not pushed.

## What changed
- PRD.md section 7: new block "Research for Phase 3h, 2026-12-18" (rate limits, model pages, image
  input, media resolution). Section 8's Gemini limits question gets a "still open" note.
- `.harness/handoffs/p3h-plan.md`, Quota: table with free RPM and RPD per model, request counts per
  run and per daily video, image limits, four flags.

## Decisions made
- No numbers invented: the docs publish no free RPM or RPD for `gemini-3.8-flash` or
  `gemini-3.5-flash-lite`, so the cells say "not published". The writer's 20 a day stays labelled
  measured.
- Batch enqueued-token figures (10M, 500M) from search results are paid tiers, left out.
- Director count corrected: first try, validation retry and critic redo is 24 HTTP per run (32 if the
  redo gets its own retry), not 16.

## Tried and abandoned
- The AI Studio rate-limit dashboard needs a login, so it was not fetched.

## Known risks
- Google says limits are "not guaranteed"; even dashboard numbers can move. The p4d quota guard
  (stop on a per-day 429) remains the real protection.
- Free TPM is not published; the critic request is about 4k to 17k image tokens depending on
  `resolution`.

## Next step
Owner reads aistudio.google.com/rate-limit for `gemini-3.5-flash-lite` and any candidate director
model (RPM, TPM, RPD), or the p3h-spike-director probe records a 429. Then the Architect sets
`DIRECTOR_MODEL` and the per-batch caps in p3h-contracts. This blocks p3h-contracts, not the spike.

## Docs
- PRD.md section 7 and 8: done here.
- `.harness/handoffs/p3h-plan.md` Quota: done here.
- spec.md model calls row: at p3h-contracts, once the caps are chosen.

## Evidence
Read 2026-12-18: aistudio.google.com/docs/rate-limits, /docs/models, /docs/models/gemini-3.8-flash,
/docs/models/gemini-3.5-flash-lite, /docs/image-understanding, /docs/media-resolution; one web search
(no free figures found). `python tests/docs_check.py` run before commit.
