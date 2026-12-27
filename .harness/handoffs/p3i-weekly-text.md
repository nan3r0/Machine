# Handoff: p3i-weekly-text

## Goal
Make `weekly-scripts` write and check scripts only: no old-look shot plans, no paintings for the old look.
Owner decision 2026-12-26. Only `.github/workflows/weekly_scripts.yml` changed; no Python file.

## Status
partial: awaiting CI. The shell tests (`test_acceptance`, `test_no_mode_changes_an_approved_script`,
`test_replaced_images_stop_a_repaint`, ids and log-name tests) need bash, git and jq and run on Linux CI only.
Locally the workflow-shape tests pass (225 passed, 258 skipped, `-k "weekly or workflow or docs"`), ruff and
the docs check are clean. CI must show `tests/test_weekly_text_only.py` with 0 skipped.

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
- Shell tests unrun locally (Windows). Security review applies (workflow with a write token).
- `paint` and `key-check` still carry steps that read the generate artifact; they are dead in repaint mode
  (generate skipped) but kept per the task.

## Next step
Push, open a PR for `task/p3i-weekly-text`, read CI. Then p3i-ink and p3i-trace.

## Docs
- `docs/runbook.md` section 9 (respec) describes a dispatch input that no longer exists: delete or mark it gone.
- `docs/threat-model.md` 2026-12-12 notes on respec/shots in the copy step are out of date: the copy step now
  allows no change to an approved script, `respec/` branches and `scripts/shots-` branches are gone, and
  `direct`, `critic` and `frames` jobs no longer exist. CSO to refresh at the next pass.
- `CLAUDE.md` Status: weekly-scripts now writes scripts only (p3i-weekly-text).

## Evidence
- `pytest -q -k "weekly or workflow or docs"`: 225 passed, 258 skipped (shell tests, Linux CI).
- `ruff check .` clean; `python tests/docs_check.py` passed.
- `git diff --stat`: 1 workflow file, 15 insertions, 608 deletions.
