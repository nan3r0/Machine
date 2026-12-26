# Handoff: p3h-cso (threat model version 5)

## Goal
Refresh `docs/threat-model.md` for the director, critic, frames, repaint and shots jobs.

## Status
partial: written, owner sign-off pending. Replaces version 4.1 as the go-live gate (PRD R18) once signed off.

## What changed (and why)
- Section 1: a table of the eleven Workflow A jobs and the four modes. 4.6: what goes to Google now. 4.7 rewritten: artifact ids, what open-pr accepts, the extraction assumption. Closed seeds and old notes trimmed.
- Section 7: four owner decisions, then the settings only the owner can see.

## Decisions made
- The owner, not the orchestrator, decides P3h-1 (agents merge PRs with the owner's account since 2026-12-25).
- No gap blocks a first `shots` dispatch.

## Tried and abandoned
none

## Known risks: ranked gaps
- Before the next weekly run: P3h-4 (drop `cache: pip` beside the Gemini key in `generate`).
- Before go-live: P1-2 rulesets (critical), P3h-1 who merges (high), P1-1 `youtube` environment rule (high), P1-4 a green render.yml run, P3h-3 show the shot plan in the PR and check `locate` places, P3h-14 caches in the daily render, P3h-2 key report raw and PR body caps, P3h-11 safe extraction in download-artifact, P3h-5 checker model daily limit, P3h-6 `spike_director.yml` key.
- Later: P3h-7, P3h-8 (also in `flux_cf.py`), P3h-9, P3h-10, P3h-12.
- P3h-13 (sprite decode cap): p3h-shots-polish merged in PR #423 after the text was written, so it can be closed.
- Not verified: extraction in the pinned download-artifact, what a restored cache can write, masking of an escaped secret, every setting outside the repo, the new jobs on GitHub.

## Next step
The owner answers the four decisions in section 7. Then record the sign-off and merge.

## Docs
- `docs/runbook.md:107`: "section 7, item 9" is now item 8. `PRD.md` R18 names version 4.1. `workflow.md` needs a row, `CLAUDE.md` Status version 5.
- `.harness/backlog.md`: close or repoint the older threat model rows and add the P3h gaps.

## Evidence
Read-only check of the code by the CSO; no test covers this file. `tests/docs_check.py` passes.
