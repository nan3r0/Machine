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
     Images must also be at most FLUX_IMAGE_MAX_BYTES and start with FF D8 FF, and a rejected name is
     printed with `printf '%q'`.
  2. key-check in repaint mode keys every approved script, on main's sprites with the new ones laid over
     them. That covers all listed sprites, and also those that still fail because nothing was painted.
  3. Every job `if:` with `!cancelled()` names each result it needs with `== 'success'`, so a cancelled or
     timed out job counts as failed. The locked tests ban paint and key-check `== 'success'` in open-pr's
     `if:`, so in repaint mode its steps check both results through env. Without a successful paint nothing
     is committed, so a weekly-images artifact planted by `repaint-list` is useless. A quota stop exits 0,
     so a partial paint still opens the PR.
  4. No new `continue-on-error`, no GITHUB_ENV or GITHUB_PATH, and every `if:` is on one line. The only
     runner file written is GITHUB_OUTPUT, in `repaint-list`, with the fixed text `any=true`.
- An empty list skips paint, key-check and open-pr, and the run stays green. If sprites were listed but no
  image changed, open-pr fails with a clear message.
- Steps that only read the `weekly-scripts` artifact carry `if: !inputs.repaint`; their text is unchanged.
- The PR branch is `scripts/repaint-<day>-<run id>`, so an owner's push to it gets CI (`scripts/**` in
  ci.yml). As with the weekly PR, the workflow's own push starts no CI.
- In repaint mode the key report counts only when `needs.key-check.result` is `success`. Otherwise, or when
  the report is missing or a link, the PR body says "The key check did not finish".
- In repaint mode both reports are shown as indented code, printable ASCII only, cut at
  PAINT_REPORT_MAX_CHARS bytes with a note, and the body ends with the list of changed images. The normal
  weekly body is unchanged.
- The two limits are read with `sed` from the checkout's `pipeline/constants.py`, so the workflow holds no
  copy. If one cannot be read, open-pr refuses.
- `targets.txt` must be a regular file, no larger than a list of every sprite in the scripts, so the bound
  needs no new constant. Unknown targets are flagged after the sprites that failed to paint.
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
  mode, so a repaint test of the paint job needs another stand-in. It also turns
  `${{ needs.paint.result }}` into `dummy`, so a repaint test of open-pr must set `PAINT_RESULT` and
  `KEYS_RESULT`, and put `pipeline/constants.py` in the scratch checkout.
- A paint job that fails or times out after some sprites opens no PR; those calls are lost.

## Next step
Rebase onto the security review's locked tests, rerun the weekly files, then CI and Gate 2.

## Docs
All outside this task's `paths_allowed`, for close-out:
- PRD.md R20.6: the repaint exception. A repaint dispatch paints listed sprites of approved scripts, after
  `repaint-list` instead of validate, its PR carries images only, and it opens no PR when paint fails.
- architecture.md line 46: the `repaint` input, the `repaint-list` job (no secret), key-check over all
  approved scripts in repaint mode, and the branch `scripts/repaint-<day>-<run id>`.
- architecture.md line 69: `paint` runs after `validate` or `repaint-list`; in repaint mode it paints only
  the listed sprites, and a failed `paint` opens no PR.
- spec.md line 136: `paint` runs after `validate`, or after `repaint-list` in repaint mode.
- workflow.md, the R20.6 row: add `tests/visuals/test_repaint.py`, `tests/test_weekly_modes.py` and the
  security review's repaint tests.
- docs/runbook.md: how to dispatch a repaint; what an empty list, "no sprite was repainted" and "the paint
  job did not succeed" mean; merge or close the first repaint PR before dispatching again, because the list
  is made from main and a second run would paint the same sprites.
- docs/threat-model.md (p3h-cso): the repaint mode, its untrusted list, artifact squatting and the open-pr
  checks.
- CLAUDE.md status line and `.harness/status.yaml`.

## Evidence
- `ruff check .`, `mypy --strict pipeline/` and `python tests/docs_check.py`: clean.
- Windows: `test_repaint.py`, the weekly files, the paint and the preflight tests: 111 passed, 74 skipped
  (Linux shell tests). Full suite once on the final code: 3158 passed, 245 skipped (heavy, unbuilt tasks, Linux shell tests).
- WSL (bash, git, jq; nothing installed): all `tests/test_weekly_*.py`, shell tests included: 136 passed,
  0 skipped.
- Scratch tests that are not committed: 40 passed in WSL, running the workflow's own shell steps (refused
  images, planted scripts and reports, each paint and key-check result, inert and capped reports, quoted
  names, unreadable limits), and 5 passed on Windows for the target list's bounds and the flag order.
- Not run: heavy tests, actionlint, shellcheck, `--list` on real sprites (needs FFmpeg), a dispatch.
