# Handoff: p3g-key-check-tests

## Goal
Rule on the contract change p3g-key-check raised (`git show task/p3g-key-check:CONTRACT_CHANGE.md`): `keys_of()` in `tests/test_weekly_keys.py` puts the downloaded key report under `keys/out/keys/`, but the real download is `keys/report.md`.

## Status
done (shell tests run on Linux CI only; see Evidence)

## Ruling
Approved. The request is right:
- `test_key_check_uploads_its_report` pins the upload to the single file `out/keys/report.md`. `actions/upload-artifact` roots the artifact at the least common ancestor of the matched files, which for one file is its own folder, so the artifact holds just `report.md`.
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
none (the path detail lives in the test's docstrings; no source-of-truth doc names the download path)

## Evidence
- `ruff check tests/test_weekly_keys.py`: all checks passed.
- `pytest -q tests/test_weekly_keys.py` (with the local `tests` shim from lessons.md 2026-11-27): 9 skipped. 5 skip because p3g-key-check is not done; 4 shell tests skip off Linux.
- Path match checked against the task branch: `git grep -n keys task/p3g-key-check -- .github/workflows/weekly_scripts.yml` shows the upload `path: out/keys/report.md`, the download `path: ${{ runner.temp }}/keys` and the read `keys="$RUNNER_TEMP/keys/report.md"` with `-f`, `! -L` and `-s` checks.
