# Contract change request: p3g-key-check

## Which test
`tests/test_weekly_keys.py`, the helper `keys_of()`:

```python
def keys_of(tmp_path: Path) -> Path:
    return tmp_path / "runner" / "keys" / "out" / "keys" / "report.md"
```

It is used by `test_acceptance`, `test_no_key_section_without_flags` and `test_a_linked_key_report_is_not_read`.

## Why it is wrong
It puts the downloaded report at `keys/out/keys/report.md`. The real download is `keys/report.md`.

`test_key_check_uploads_its_report` pins the upload path to the single file `out/keys/report.md`. In `actions/upload-artifact` at the pinned commit (cf430e03, `src/shared/search.ts`, read 2026-12-15), one search path that matches exactly that one file gets the file's parent folder as the artifact root, so no folders are kept. `open-pr` downloads `weekly-keys` to `${{ runner.temp }}/keys`, so the file is `$RUNNER_TEMP/keys/report.md`.

The paint artifact keeps its folders only because it lists two paths.

A job written to match the helper would pass CI and never show "## Sprite keys" in a real PR, which loses the owner's T2 flag.

## What it should say

```python
def keys_of(tmp_path: Path) -> Path:
    return tmp_path / "runner" / "keys" / "report.md"
```

No other test change is needed.

## State of the task branch
`weekly_scripts.yml` already reads the real path, `$RUNNER_TEMP/keys/report.md`. Until the helper changes, `test_acceptance` fails on Linux CI. `test_a_linked_key_report_is_not_read` passes without testing anything, since its link sits where the job never looks.
