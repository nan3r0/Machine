# Handoff: p3g-spec-rules (implementer)

## Goal
Task 5 of `p3g-writer-retry-plan.md`: add the T8 rules to `validate.problems` and strip the toon
specs in the queue so every queue file still passes.

## Status
partial. The rules are done and `test_spec_rules.py` passes. `test_queue_scripts.py` fails on two
toon scripts outside `paths_allowed` (see `CONTRACT_CHANGE.md`), so CI will be red until the task
YAML on main allows them. Not pushed.

## What changed (and why)
- `pipeline/script/validate.py`:
  - a cast member with no kind is a problem;
  - new `_meaning_problems` (accent, theory), `_beat_problems` (spoken order, still pull_out or
    follow) and `_counter_problems` (year, unsaid label word, label equal to the headline);
  - what a scene says is now joined as hook, narration, loop line, because beat order needs it.
- `queue/approved/` antikythera-mechanism, blood-falls, clever-hans, face-on-mars: `cast` is `[]`
  and every `visual.data` is `{}`. Checked against HEAD: nothing else differs.

## Decisions made
- A cue that is no word of the scene gets only the cue rule's message, not an order message too.
- `generate._spoken` builds the same string as validate. It was not shared: `generate.py` is outside
  `paths_allowed`.

## Tried and abandoned
none.

## Known risks
- mechanical-turk and perytons fail validate on this branch until they are stripped.
- After that, seven scripts have no cast and respec takes 4 a run, so two dispatches are needed.
- `queue/images/<id>/` keeps the old sprites of stripped scripts until they are repainted.
- Any weekly-scripts run before p3g-spec-writer merges can add more toon scripts that break this
  again. Pause it, or check `queue/approved/` just before merge.

## Next step
0. Disable weekly-scripts until p3g-spec-writer merges; its next scheduled run is Wednesday
   2026-12-16 at 06:00 UTC. A run before this merge adds more kind-less toon scripts; one after it,
   with the old writer, writes nothing and wastes Gemini requests.
1. Orchestrator re-lists the toon scripts in `queue/approved/` on main, then adds every one to
   `paths_allowed` in the task YAML (`CONTRACT_CHANGE.md`; today these two).
2. Merge main into `task/p3g-spec-rules`, strip the two scripts, delete `CONTRACT_CHANGE.md`, rerun
   the suite, set this handoff to done.

## Docs
- Applied here: this handoff and `CONTRACT_CHANGE.md`.
- Owed at close-out: `.harness/status.yaml` done; CLAUDE.md Status and `orchestrator.md` (scripts
  stripped, respec waits for p3g-spec-writer and takes two dispatches); the T8 rows in spec.md and
  PRD.md and the orphan-sprite backlog row listed in the contracts handoff.
- lessons.md: "2026-12-13: a task YAML named the queue files to strip, but a weekly-scripts run had
  already added two more, so the task could not pass R12.3. Rule: a validate tightening lists the
  queue files that fail at launch time, and weekly-scripts is paused until the writer obeys the rule."

## Evidence
- `LOOM_TASK=p3g-spec-rules`: `test_spec_rules.py` 84 of 84, `test_validate_toon.py` 67 of 67.
- `pytest -m "not heavy" tests .harness/tests` (through the `tests` shim): 2773 passed, 1 failed
  (`test_queue_scripts.py::test_acceptance`), 169 skipped, 31 deselected.
- The heavy cases of `tests/voice/test_kokoro_pauses.py` were skipped locally: awaiting CI.
- `ruff check pipeline/script/validate.py`, `mypy --strict pipeline/`, `python tests/docs_check.py`:
  clean.
