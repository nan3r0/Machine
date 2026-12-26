# Handoff: p3h-workflow-a

## Goal
Add the director, frames, critic, frames-final and critic-final jobs and the `shots` mode to Workflow A.

## Status
partial, awaiting CI. The locked tests pass under WSL with 0 skipped. actionlint did not run (not installed
here) and the workflow has never run on GitHub. Gate 2 and the security review are still to do.

## What changed (and why)
Only `.github/workflows/weekly_scripts.yml`.
- New `shots` dispatch input. Repaint wins over shots, shots over respec.
- Five new jobs: `direct`, `frames`, `critic`, `frames-final`, `critic-final`, as the task YAML lays them out.
- Every upload has an id and fails when empty; every download is by id, after its producer succeeded and after
  an id check. Both `continue-on-error` lines are gone.
- The shared copy step has a shots rule, accepts `shots` in respec mode, prints sanitized names and drops
  jq's stderr (jq errors can quote file content, which is model text).
- `open-pr` needs `critic-final`, takes `shots` from `weekly-final` in a new step, puts dropped scripts and
  their sprites back to main's state, has a shots-mode branch and body, and ends the body with "## Shots".

## Decisions made
1. The copy step and the draw step are written once, with YAML anchors (`&copy_run`, `&draw_run`). Nine
   literal copies of a 60 line rule would drift. GitHub reads anchors, and so should the pinned actionlint
   1.7.12, which only CI can confirm.
2. Timeouts: `direct` and `critic` 60 minutes, `critic-final` 35. Worst case for 8 Gemini calls (180 s,
   10 s wait, 180 s each) is about 49 minutes; `critic --final` makes at most 4. A timeout past that leaves
   the job `cancelled`: no PR, the calls already made are spent, and the next run starts over (new scripts
   are not committed, so their sources stay unused).
3. `open-pr` copies the `weekly-final` file after the comparison instead of rewriting it with jq.
4. In shots mode the final step follows the YAML: any script on main with no `shots` may gain it. The "has a
   cast" rule is enforced by `direct`'s pick and the copy step, not again in `open-pr`.
5. Coordinator's security notes: both critic jobs fail before the Gemini step when `state.json` is missing,
   linked or not a regular file; the PR report is the one `critic-final` wrote.

## Tried and abandoned
- Literal copies of the shared step in every job: written first, then replaced by anchors.

## Known risks
- First real run is the first full proof: the test chain models neither GitHub nor upload patterns.
- If actionlint or GitHub rejects the anchors, expand them in place; the tests read the parsed YAML either way.
- The batch `pr_body.md` still describes scripts the shot jobs left out. Only "## Shots" says they were
  dropped, so the owner has to read it.
- "## Paintings", "## Sprite keys" and "## Shots" are appended after the batch body's size check (P3c-2).
- shots mode picks every script on main with a cast and no shots, published ones included, and directs at
  most 4 a run. The rest are listed as left out.
- A PR opened in a mode other than repaint now needs paint and the key check to succeed. A Cloudflare outage
  that fails the paint job means no scripts PR that run (by design, YAML "Modes").
- From the tests handoff: `pipeline.visuals.shots` and the preflight print untrusted text without stripping
  "##[". A masked digit there stops the run at the id check.
- `frames` and `frames-final` run pytest on model scripts, and a failure prints script text, as `validate`
  already does.

## Next step
**Do not merge this until `p3h-shots-job` is on main, or disable weekly-scripts until it is.** The cron runs
Wednesday and Saturday at 06:00 UTC. With `shots_job` still a stub, a run would spend the writer and paint
quota and then fail at `direct`, with no PR.

Open the PR for this branch (its base is `architect/p3h-workflow-a-tests`, PR #421, which merges first).

## Docs
None are inside paths_allowed. Owed at close-out:
- `docs/threat-model.md` (p3h-cso): the five new jobs and the two new Gemini key holders (`direct`, the two
  critic jobs); artifacts `weekly-directed`, `weekly-frames`, `weekly-judged`, `weekly-frames-final`,
  `weekly-final`; P2-4 now includes the final comparison (only `shots` may differ); binding by artifact id
  closes the p3h-repaint residual; file names are sanitized in logs; section 4.7 line references are stale.
- `docs/runbook.md`: the `shots` dispatch; a red weekly run can mean no script passed (the job log has the
  report); a paint or key check failure now means no PR. Section 7 step 3 ("Scripts already written are in the
  PR") no longer holds for scripts the shot jobs leave out. When the Flux allowance is gone the visible
  failure is in `frames`, not `paint`. Scripts that always fail in `shots` mode keep their place in line.
- `PRD.md` R20.6: the scripts PR no longer "still opens when the paint job fails"; in weekly and respec mode a
  failed paint or key check means no PR.
- `architecture.md`: the Workflow A job graph (direct, frames, critic, frames-final, critic-final, open-pr)
  and the `shots` mode. Two sentences become false: "A failed `paint` still opens the PR, except in repaint
  mode", and "three core jobs" with the copy step's `cast` and `visual.data` rule and what open-pr needs.
- `PLAN.md`: the section 2 diagram and the Workflow A steps in section 7 (direct, frames and critic between
  paint and the PR).
- `CLAUDE.md` Status and `.harness/status.yaml` at close-out.

## Evidence
- WSL (Python 3.12, `LOOM_TASK=p3h-workflow-a`), shell tests included: `tests/test_weekly_shots.py` 101 + 30
  = 131 passed, 0 skipped; modes, hardening, images, keys, repaint, respec, workflow and safety files 240
  passed.
- Windows: `ruff check .`, `mypy --strict pipeline/` (59 files), `tests/docs_check.py` clean;
  `.harness/tests` 90 passed; full non-heavy suite 3313 passed, 333 skipped (heavy, unbuilt tasks, Linux
  shell tests), 37 deselected (heavy).
- Not run: actionlint, any heavy test, FFmpeg, Gemini, Cloudflare, any dispatch.
