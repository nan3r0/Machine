# Handoff: p3g-key-check

## Goal
Key every cast sprite of a weekly batch in a job with no secret, and flag each failure in the scripts PR (owner T2).

## Status
partial, awaiting CI. The Architect approved the contract change (PR #368, merged) and the request file is removed. The open-pr shell tests skip on Windows and run first on Linux CI from this branch's PR. Gate 2 and security review approved.

## What changed (and why)
- `pipeline/visuals/toon/preflight.py`: `key_flags` and `main`. `dry_flags` stays a stub for p3g-wire, and `main` does not call it yet.
- `.github/workflows/weekly_scripts.yml`: new `key-check` job after paint (read-only, no secret, FFmpeg from apt, uploads `weekly-keys`). `open-pr` needs it, downloads the report with `continue-on-error`, and adds it under "## Sprite keys" after the paintings.
- `CONTRACT_CHANGE.md`: `keys_of()` in `tests/test_weekly_keys.py` points where the report never lands.

## Decisions made
- `open-pr` reads `$RUNNER_TEMP/keys/report.md`, the real location of a one-file artifact, which the helper now also uses (fixed by the ruling in #368).
- `main` returns 2 if either SCRIPTS_DIR or IMAGES_DIR is missing. The job creates the images folder first, because an artifact with no paintings has none, and every sprite should then read "not painted".
- Flag reasons have their whitespace flattened so each flag stays on one report line.
- The copy step in `key-check` carries the same `RESPEC` env as the other jobs; without it a respec run would fail there.

## Tried and abandoned
- A Python rewrite of `preflight.py`. It turned `\n` inside an f-string into a real line break, which was fixed with the Edit tool. The rule in lessons.md (Edit or Write only) stands.

## Known risks
- `key-check` is skipped when paint fails as a job (not on ordinary paint flags, which exit 0). The PR then opens with no key section.
- The key report is appended after the PR body cap (60,000) and the paint report (up to 5,000), with no cap of its own. A very bad batch could pass GitHub's 65,536 limit, and then no PR opens. This widens threat model P3c-2. A cap needs a constant, which is locked.
- A linked-report refusal is in the job, but its locked test proves nothing until `keys_of()` is fixed.
- The real FFmpeg decode path has not run in this job; the preflight tests fake `decode` and `key`.

## Next step
1. Open a draft PR and wait for green CI (the shell tests run there).
2. Merge, then close-out.

## Docs
Owed at close-out, all outside `paths_allowed`:
- architecture.md section 1b: the `key-check` job in Workflow A.
- workflow.md: the wave 7 row for p3g-key-check.
- docs/runbook.md: a "rejected, sprite" flag means rewording that cast prompt and respeccing.
- docs/threat-model.md (for p3g-cso): the new job decodes untrusted JPEGs with no secret; the PR body growth above.
- lessons.md: "A single-file artifact keeps no folders. A workflow test that fakes a download must use the layout the real upload produces."

## Evidence
- Before the code: `test_preflight.py` and `test_weekly_keys.py`, 16 failed, 4 skipped (`NotImplementedError`, missing job).
- After: those two plus `test_weekly_workflow.py`, `test_weekly_hardening.py`, `test_weekly_images.py`, `test_workflow_safety.py`, `test_ci_workflow.py`, `test_ci_triggers.py`: 109 passed, 40 skipped (shell and Windows skips). Run with `LOOM_TASK=p3g-key-check` and the `tests` preload shim.
- `ruff check pipeline/visuals/toon/preflight.py`: clean. `mypy --strict pipeline/visuals/toon/`: no issues.
- The full light suite and actionlint were not run here; CI runs them.
