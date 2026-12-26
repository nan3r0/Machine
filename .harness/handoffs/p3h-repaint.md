# Handoff: p3h-repaint

## Goal
Add a `repaint` dispatch to `weekly_scripts.yml` that finds the sprites on main that are missing or fail
the key check, paints only those with the stricter prompt, and opens a PR with images only.

## Status
partial: awaiting CI, Gate 2 and the security review. The code is complete and every local gate ran. The
security review is adding locked tests on top of the base; this branch must be rebased onto them.

## What changed (and why)
- `pipeline/visuals/toon/preflight.py`: `failing_sprites` and `main --list SCRIPTS_DIR IMAGES_DIR OUT`.
  `key_flags` and `failing_sprites` share one generator, so the list and the report cannot disagree.
- `pipeline/visuals/paint.py`: `repaint` and `main --only TARGETS_TXT ...`. The loop of `paint_batch` moved
  into `_paint`, so both modes share the cap, the quota stop and the flags. Each target line is checked
  against the schema's ScriptId and CastId before any call. An error names the line by number and never
  quotes it, because the file is untrusted and this job's log belongs to the job with the token.
- `.github/workflows/weekly_scripts.yml`: the `repaint` input, the `repaint-list` job, and a repaint branch
  in paint, key-check and open-pr.

## Decisions made
- The security points, and how each is met:
  1. open-pr commits only `queue/images/<script id>/<cast id>.jpg`. In repaint mode no script is copied in,
     so `queue/approved` is main's own copy, and `jq` must find the cast id in `<script id>.json` there.
     Unknown ids, `<n>.jpg`, odd names, links, directories and fifos fail the job before a commit. Only
     `queue/images` is staged, so a script planted in an artifact cannot be committed. Shell branches test
     for exactly `true`; any other value keeps the normal filter.
  2. key-check in repaint mode keys every approved script, on main's sprites with the new ones laid over
     them. That covers all listed sprites, and also those that still fail because nothing was painted.
  3. Every job `if:` with `!cancelled()` names each result it needs with `== 'success'`, so a cancelled or
     timed out job counts as failed. As in the other modes, open-pr does not require paint or key-check.
  4. No new `continue-on-error`, no GITHUB_ENV or GITHUB_PATH, and every `if:` is on one line. The only
     runner file written is GITHUB_OUTPUT, in `repaint-list`, with the fixed text `any=true`.
- An empty list skips paint, key-check and open-pr, and the run stays green. If sprites were listed but no
  image changed, open-pr fails with a clear message.
- Steps that only read the `weekly-scripts` artifact carry `if: !inputs.repaint`; their text is unchanged.
- The PR branch is `scripts/repaint-<day>-<run id>`, so an owner's push to it gets CI (`scripts/**` in
  ci.yml). As with the weekly PR, the workflow's own push starts no CI.
- In repaint mode a missing key report puts "The key check did not finish" in the PR body, so a crashed,
  cancelled or skipped key-check never looks clean. An empty report (all clean) adds nothing, as today.
- A repeated target is painted once, so a bad list cannot spend the quota on one sprite.

## Tried and abandoned
- Folded multi-line `if: >-` conditions: valid, replaced by single lines as the security review asked.
- Branch name `repaint/...`: the owner's edits on it would get no push CI.

## Known risks
- The key report in a repaint PR covers every approved script, so it can flag one the repaint did not touch.
- Outside repaint mode a key-check that did not finish still leaves no note in the PR, as today.
- One dispatch paints at most FLUX_MAX_IMAGES_PER_BATCH sprites and shares the daily Flux allowance with
  the weekly run. The rest are flagged; dispatch again on another day.
- The time `repaint-list` needs to decode every sprite on main was not measured; its timeout is 15 minutes.
- As for the other modes, a dispatch from another branch uses that branch's checkout, not main's.
- `run_job` in the shell tests ignores a step's `if:`, so a repaint shell test must drop the steps marked
  `!inputs.repaint`. The fake `python` there runs `ls` on its third argument, which is `--only` in repaint
  mode, so a repaint test of the paint job needs another stand-in.

## Next step
Rebase onto the security review's locked tests, rerun the weekly files, then CI and Gate 2.

## Docs
- docs/runbook.md: how to dispatch a repaint, and what an empty list or "no sprite was repainted" means.
- docs/threat-model.md (p3h-cso): the repaint mode, its untrusted list and the open-pr filter.
- CLAUDE.md status line and `.harness/status.yaml` at close-out.

## Evidence
- `ruff check .`, `mypy --strict pipeline/` and `python tests/docs_check.py`: clean.
- Windows: `test_repaint.py`, the weekly files, the paint and the preflight tests: 111 passed, 74 skipped
  (Linux shell tests). Full suite once: 3158 passed, 245 skipped (heavy, unbuilt tasks, Linux shell tests).
  Later edits touched only shell and comments in the workflow; the weekly files were rerun after them.
- WSL (bash, git, jq; nothing installed): all `tests/test_weekly_*.py`, shell tests included: 136 passed,
  0 skipped.
- WSL, a scratch file that is not committed, running the workflow's own shell steps in repaint mode: 27
  passed. It covers a good sprite with scripts planted in both artifacts, repaint with respec, 17 refused
  cases, a missing and an empty key report, five other input values, and the shell of paint and key-check.
- Not run: heavy tests, actionlint, shellcheck, `--list` on real sprites (needs FFmpeg), a dispatch.
