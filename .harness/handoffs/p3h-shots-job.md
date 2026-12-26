# Handoff: p3h-shots-job

## Goal
The director, critic and report steps of Workflow A, as `pipeline/script/shots_job.py`.

## Status
done. Gate 2 and the security review (Gemini caller) are still to come. Branch `task/p3h-shots-job`, on
BASE a5d09c1 (PR #421, not yet merged when this was written). Not pushed.

## What changed
- `pipeline/script/shots_job.py`: the three modes and `main`, written to the docstrings (contract unchanged).
  Every script is parsed before the first Gemini call, so a bad file cannot fail the job after quota was
  spent. Only `shots` is set in a script file, written the way `batch.py` writes scripts.

## Decisions made (and why)
- The report quotes with `batch._code` (private) rather than a second quoting helper. `_inert` first makes the
  text printable ASCII, breaks every "#[" and clips to `REASON_MAX_CHARS`.
- A pydantic `ValidationError` from the critic step costs one script only (see Known risks).
- The director budget counts `DIRECTOR_ATTEMPTS` per attempted script, failed ones included.
- `main` catches a wide tuple on purpose: the state file is untrusted and a traceback could print its text.

## Tried and abandoned
none

## Known risks / fragile spots
- Defect outside `paths_allowed`: a lone surrogate in a critic reason makes `critic.judge` raise pydantic
  `ValidationError`, not the `CriticError` it promises. Contained here per script; the fix in
  `pipeline/visuals/critic.py` and a locked regression test are owed. No locked test covers it here either.
- A script marked for redo is in neither list of the report until `critic --final` runs. If that step never
  runs, the report omits it, and says "No script in this run." when it was the only one. p3h-workflow-a should
  know this.
- No locked test covers a linked `frames/<id>` folder; probed by hand (left out as missing frames).

## Next step for whoever picks this up
Gate 2 and the security review, then p3h-workflow-a.

## Docs
- `.harness/status.yaml`: add p3h-shots-job at close-out.
- `CLAUDE.md` Status and the wave 7 row of `workflow.md`: mark the task done at close-out.
- `.harness/backlog.md`: the critic surrogate defect and its regression test.

## Evidence
- `ruff check .`, `mypy --strict pipeline/` (59 files), `tests/docs_check.py`: clean.
- `tests/script/test_shots_job.py`: 24 passed, 0 skipped (the link case ran).
- Full suite, Windows, in parallel groups: 3419 passed, 354 skipped (heavy, Linux shell and unbuilt-task tests;
  a skip is not a pass), 0 failed. `.harness/tests` is 90 of the passed. A comment was added to `main` after
  this run; ruff, mypy and the task tests were run again.
- Hand probe with `critic.judge` real and the Gemini call faked: a surrogate reason left out the first script
  and kept the second; a linked frames folder counted as missing.
- No FFmpeg, torch, heavy test, Gemini or Cloudflare call.
