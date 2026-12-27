# Handoff: p3i-weekly-text-tests

## Goal
Clear the locked tests that demand the old weekly jobs, so p3i-weekly-text can remove the shot jobs and the
`shots` and `respec` modes before Wed 2026-12-30 06:00 UTC. Exactly the four edits the owner approved on
2026-12-26 (`.harness/handoffs/p3i-plan.md`, "Locked tests p3i-weekly-text needs cleared").

## Status
partial: awaiting CI. Gate 2 passed (no blocking findings). The shell tests skip on Windows, so the
edits are proven only in CI; a draft PR runs it.

## What changed (and why)
1. `tests/test_weekly_shots.py`: `pytestmark = pytest.mark.skipif("direct" not in workflow()["jobs"], ...)`.
   No module-level `pytest.skip`, because `tests/test_weekly_text_only.py` imports helpers from this module.
   Its import line now reads from `tests/weekly_kit.py`.
2. `tests/test_weekly_respec.py`: deleted (respec mode is gone). The helpers three files import (`APPROVED`,
   `SAMPLE`, `PAINTED`, `TOON`, `DEMOS`, `needs_jq`, `text`, `approved`, `sprites`, `checkout`) moved
   verbatim to the new `tests/weekly_kit.py`. Only the import lines changed in `test_weekly_repaint.py`,
   `test_weekly_shots.py` and `test_weekly_text_only.py` (ruff sorted them). The `needs_jq` reason now
   says "the copy step" instead of "the respec copy step".
3. `tests/test_weekly_images.py`: deleted `test_paint_job_paints_only_the_new_scripts`.
4. `tests/test_weekly_modes.py`, `mode_problems`: with no `direct` job a weekly run requires generate and
   validate only, and paint and key-check must not run. With `direct` (today's workflow) it requires the old
   set as before. `unready_downloads` and `binding_problems` now always run, without the `critic` gate. The
   `binding_problems` docstring now names the test that holds the hostile-id cases (test_weekly_text_only).

## Decisions made
- Paint and key-check were added to the skip set when there is no `direct` job. Shrinking `writing` alone
  would only stop requiring them, not forbid them.
- The `for bad in ("paint", "key-check")` loop and its `critic` branch are left as they were. Once the jobs
  are skipped on a schedule, a forced result does not apply (`job_results` forces only jobs that run), so
  the loop passes without asserting anything there.

## Tried and abandoned
- A scratchpad script for the after-state check: the lock hook refuses writes outside the repo in task
  sessions, so the check ran as inline Python on stdin. No file was written.
- Updating memory with the owner's new visual feedback: the same hook refused it (see Known risks).

## Known risks
- `tests/test_weekly_text_only.py` cannot pass until p3i-weekly-text changes the workflow. Its non-shell
  cases currently pass or skip locally. The p3i-weekly-text handoff must show it passing in CI with 0 skipped.
- Owner feedback received during this session, for the orchestrator (outside this task, nothing changed here):
  - The channel name shows up too often (on the coat and on a sign in many frames). It should appear only
    once per video. The memory note `b9-visual-rules` still says to print it on the shirt and large props.
    Update it, and update `docs/DESIGN.md`, p3i-render and the layout rules to match.
  - Faded sign: the caption band is kept as bare paper, so drawings fade out over `BOARD_FADE_PX` (60 px,
    `pipeline/constants.py:818`) above `BOARD_CAPTION_TOP`. The sign was laid out reaching into that band.
    Layout should keep drawings above the fade instead of letting the fade cut them. Once the name appears
    only once, this sign goes away anyway.
  - The owner wants a faster voice. `VOICE_SPEED = 0.75` (owner gate G1b) lives in the locked
    `pipeline/constants.py`. Changing it moves the timing constants measured at 0.75 (the comment at line
    52) and the words-per-minute rule, so it needs its own contracts task plus the owner's choice of value.

## Next step
Blocked on the plan: draft PR #448 fails CI's scope check ("no task p3i-weekly-text-tests in .harness/tasks/
on origin/main") because the task YAML lives on `architect/p3i-retire-first`, which has no PR yet. The
orchestrator opens and merges that plan PR (Gate 2 plus security review), then rebases this branch on main
(drop the three plan commits) and reruns CI on #448. Then p3i-weekly-text.

## Docs
- workflow.md rows R20.6 (a weekly run paints nothing since p3i-weekly-text; names test_weekly_text_only)
  and R23.5 (the weekly respec shell tests are gone): applied.
- PRD.md R20.6 and R23.5 already note at line 192 that p3i-weekly-text removes this code. Close-out can
  reword them when p3i-weekly-text merges.
- `.harness/tasks/phase3g/06_respec.yaml` still names the deleted file. It is a done task, kept as history.
- `docs/DESIGN.md` and memory `b9-visual-rules`: channel name once per video (owner feedback above), to be
  applied by the orchestrator.

## Evidence
- Before the edits: weekly test files, 72 passed, 247 skipped (shell cases skip on Windows).
- After: `tests/test_weekly_modes.py`, `test_weekly_shots.py`, `test_weekly_images.py`,
  `test_weekly_repaint.py`, `test_weekly_text_only.py`: 69 passed, 227 skipped (the 3 non-shell respec
  tests are gone).
- `pytest .harness/tests` plus modes and shots: 137 passed, 141 skipped. `ruff check .`: clean.
  `python tests/docs_check.py`: passed.
- After-state check (inline Python against a deep copy of `workflow()` with the five shot jobs and the
  `shots`/`respec` inputs removed, paint and key-check repaint-only, open-pr needs and if adjusted):
  `mode_problems` and `binding_problems` both return `[]`. Letting paint run on a schedule is reported
  ("schedule (outputs 'true'): paint runs").
- Shim: the system Python has a site-packages `tests` package (lessons.md 2026-11-15), so the runs used
  the p3h-look worktree's `.venv`.
- Full light suite (`-m "not heavy"`): 3465 passed, 514 skipped, 37 deselected.
- Gate 2 (reviewer): pass, no blocking findings. Note: R23.5 says respec "is gone" while the input stays in
  weekly_scripts.yml until p3i-weekly-text merges; close-out can reword it then.
