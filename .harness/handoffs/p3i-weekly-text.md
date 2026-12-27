# Handoff: p3i-weekly-text

## Goal
Make `weekly-scripts` write and check scripts only: no old-look shot plans, no paintings for the old look.
Owner decision 2026-12-26. Only `.github/workflows/weekly_scripts.yml` changed; no Python file.

## Status
done. CI run 52107851226 is green and all 37 `tests/test_weekly_text_only.py` tests ran (0 skipped), including
the shell tests that need bash, git and jq. Locally ruff and the docs check are clean.

## What changed (and why)
- Inputs: `respec` and `shots` removed; `repaint` stays (description shortened).
- Jobs `direct`, `frames`, `critic`, `frames-final`, `critic-final` deleted, with their comment block.
- `generate`: `if: !inputs.repaint`; the keyed step is the single `pipeline.script.batch` command, no `RESPEC` env.
- Shared copy step (validate, paint, key-check, open-pr): the jq rules, `allowed` and the env anchor are gone.
  A file that differs from an approved script fails the job; names, links and new files are filtered as before.
- `paint`: runs only when `repaint-list` succeeded with `any == 'true'`, behind `!cancelled()`. Steps kept.
  `needs` still lists `validate` (locked `test_paint_job_holds_only_the_cloudflare_secrets` asserts it).
  `key-check` unchanged apart from the copy step.
- `open-pr`: needs and `if` drop `critic-final`; runs after generate and validate, or after a repaint list.
  Removed its id check, its download, the step "Take the shot plans", the shots and respec branches of the
  commit step, and the `## Shots` block.

## Decisions made
- Left `is_respecced` in the paintings copy step: it is now always empty, but removing it is outside
  "deletions and shorter conditions" and the repaint path does not use it. Cleanup for p3i-workflow.

## Tried and abandoned
- Dropping `validate` from `paint`'s needs: locked images test requires it, so it stays.

## Known risks
- Shell tests run on Linux CI only. Security review applies (workflow with a write token).
- `paint` and `key-check` still carry steps that read the generate artifact; they are dead in repaint mode
  (generate skipped) but kept per the task.

## Next step
Merge after Gate 2. Then p3i-ink and p3i-trace.

## Docs
Each line below is made false by this diff. Not edited here (outside `paths_allowed`); close-out applies them.
- `architecture.md` line 46: says a `respec` dispatch input runs `pipeline.script.respec`, that the copy step lets
  a script change `cast` and `visual.data`, and that `repaint` "wins over `respec`". Delete the respec sentences;
  the copy step now allows no change to an approved script; `repaint` skips `generate` only for the text path.
- `architecture.md` line 52: the Workflow A chain `direct` -> `frames` -> `critic` -> `frames-final` ->
  `critic-final` -> `open-pr` is gone. Say Workflow A writes and checks scripts only; `open-pr` follows
  `generate` and `validate`. The render half of the paragraph stays until p3i-retire-flat.
- `architecture.md` line 71: `paint` no longer runs after `validate` in the normal run; it runs only after
  `repaint-list` with `any == 'true'`. `open-pr` commits paintings only in repaint mode, and the weekly scripts PR
  carries none. The "A failed `paint` still opens the PR" sentence is gone with the new-script painting.
- `architecture.md` line 75: `key-check` no longer runs "after `paint`" on a weekly batch, so the "## Sprite
  keys" block appears only in a repaint PR body.
- `spec.md` line 36: the module list entry for `pipeline/script/respec.py` ("respec mode of Workflow A") is
  wrong: no workflow runs it. Mark it unused until the module is deleted.
- `spec.md` line 120: the "Respec run" row (dispatch, `sample-65s` skip, quota-day refusal) describes an input
  that no longer exists. Delete the row or mark it gone.
- `spec.md` line 138: says `paint` "runs after `validate`" and "paints only the batch's new scripts". Now it runs
  only after `repaint-list` and paints only the listed sprites.
- `docs/runbook.md` line 102 (section 8): says the scripts PR commits paintings for story and map scripts. The
  weekly PR has no paintings now; only a `repaint` run commits `queue/images/`. Section 8 needs a rewrite.
- `docs/runbook.md` line 121 (section 8, daily quota): the "Paintings" section of the PR body with Flux quota
  flags no longer appears in a weekly PR body. Delete or limit to repaint.
- `docs/runbook.md` section 9 (respec) describes a dispatch input that no longer exists: delete or mark it gone.
- `docs/threat-model.md` 2026-12-12 notes on respec/shots in the copy step are out of date: the copy step now
  allows no change to an approved script, `respec/` branches and `scripts/shots-` branches are gone, and
  `direct`, `critic` and `frames` jobs no longer exist. CSO to refresh at the next pass.
- `CLAUDE.md` Status: weekly-scripts now writes scripts only (p3i-weekly-text).
- Handed to p3i-workflow, in `.github/workflows/weekly_scripts.yml`: stale comments at lines 190-191, 283,
  435-436 and the `break` at 506 (they still describe respec and shots paths), and the now always empty
  `is_respecced` map in the paintings copy step.

## Evidence
- CI run 52107851226 green; `test_weekly_text_only.py` 37 tests ran, 0 skipped.
- Local `pytest -q -k "weekly or workflow or docs"`: 225 passed, 258 skipped (shell tests, Linux CI).
- `ruff check .` clean; `python tests/docs_check.py` passed.
- `git diff --stat`: 1 workflow file, 15 insertions, 608 deletions.
