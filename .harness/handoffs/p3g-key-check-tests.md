# Handoff: p3g-key-check-tests

## Goal
Rule on the contract change p3g-key-check raised (`git show task/p3g-key-check:CONTRACT_CHANGE.md`): `keys_of()` in `tests/test_weekly_keys.py` puts the downloaded key report under `keys/out/keys/`, but the real download is `keys/report.md`.

## Status
done (shell tests run on Linux CI only; see Evidence)

## Ruling
Approved. The request is right:
- `test_key_check_uploads_its_report` pins the upload to the single file `out/keys/report.md`. `actions/upload-artifact` roots the artifact at the least common ancestor of its search paths, which for one path matching one file is that file's folder, so the artifact holds just `report.md`.
- `open-pr` downloads `weekly-keys` to `${{ runner.temp }}/keys`, so the file lands at `$RUNNER_TEMP/keys/report.md`. The task branch's open-pr step already reads that path.
- The paint artifact keeps its folders only because it lists two paths (`queue/images` and `out/paint/report.md`), whose common ancestor is the workspace.
- A job built to match the old helper would pass CI and never show "## Sprite keys" in a real PR, losing the owner's T2 flag.

## What changed (and why)
- `tests/test_weekly_keys.py`: `keys_of()` now returns `<tmp>/runner/keys/report.md`, with a one-line docstring giving the reason. The module docstring says the report is `keys/report.md` after download. No other test changes.

## Decisions made
- The linked-report test (`test_a_linked_key_report_is_not_read`) now tests something: the symlink sits exactly where open-pr reads, so it passes only because of the `[ ! -L "$keys" ]` guard. Before, the link sat where the job never looks and the test passed vacuously.
- `test_acceptance` and `test_no_key_section_without_flags` ("empty") now write the report where the job reads it, so they exercise the real path.

## Tried and abandoned
none

## Known risks
- The three shell tests are skipped on Windows; they first run on Linux CI from the p3g-key-check PR.

## Next step
p3g-key-check: rebase or merge this change into `task/p3g-key-check`, delete its `CONTRACT_CHANGE.md`, and get a draft PR's CI green (the acceptance test was failing there only because of the old helper).

## Docs
- lessons.md (outside paths_allowed, apply at close-out), new entry:
  - What happened: the p3g-contracts-render helper `keys_of()` pinned the downloaded key report at `keys/out/keys/report.md`, a path GitHub never produces.
  - Why it happened (root cause, not symptom): `actions/upload-artifact` with one search path matching one file roots the artifact at that file's folder, so no folders survive the download. The paint artifact keeps folders only because it lists two paths.
  - How it was caught: p3g-key-check read the action's source and raised CONTRACT_CHANGE.md.
  - Rule going forward: when a contract pins a downloaded path, derive it from the upload's search paths; a single file lands at `<download dir>/<basename>`.
- No other doc changes: a grep of all `*.md` for `out/keys`, `keys/report` and `weekly-keys` finds no doc that states the nested path (the p3g-contracts-render handoff names only the artifact).

## Evidence
- `ruff check tests/test_weekly_keys.py`: all checks passed.
- `pytest -q tests/test_weekly_keys.py` (with the local `tests` shim from lessons.md 2026-11-27): 9 skipped. 5 skip because p3g-key-check is not done; 4 shell tests skip off Linux.
- Path match checked against the task branch: `git grep -n keys task/p3g-key-check -- .github/workflows/weekly_scripts.yml` shows the upload `path: out/keys/report.md`, the download `path: ${{ runner.temp }}/keys` and the read `keys="$RUNNER_TEMP/keys/report.md"` with `-f`, `! -L` and `-s` checks.
