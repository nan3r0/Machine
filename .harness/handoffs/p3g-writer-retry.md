# Handoff: p3g-writer-retry (implementer)

## Goal
Fix the writer length bug: a per-scene budget that carries the floor, a retry that names the first
rejection, and a 60 minute generate job.

## Status
partial. Code is complete and `test_writer_retry.py` passes. One older locked test cannot pass with
the new contract: see `CONTRACT_CHANGE.md`. CI will be red until the Architect rules on it.
Session rotated at 76% context. A fresh implementer session has nothing to build until that ruling.

## What changed (and why)
- `pipeline/script/generate.py`: the prompt asks for `TARGET_SCENES` scenes of `SCENE_WORDS` words
  and aims at `WRITER_AIM_WORDS`; `_SCENE_WORDS` and `TARGET_WORDS` are gone. `write_script` takes
  `problem`, added after the data block, cleaned, on one line, clipped to `REASON_MAX_CHARS`.
- `pipeline/script/batch.py`: `_write` passes the first error as `problem` and logs it, clipped
  through `_flag` like the left-out warning. Docstrings updated.
- `.github/workflows/weekly_scripts.yml`: generate job `timeout-minutes` 30 to 60 (owner O2).

## Decisions made
- "a video of about 65 seconds" is dropped from the prompt, not replaced with 70: there is no
  constant for it, and the word aim sets the length.
- The first writer call passes no `problem` keyword, only the retry does. The three-argument fakes in
  `test_batch_toon.py` and `test_batch_visuals.py` keep working.
- The problem text is flattened to one line because it can quote model text outside the data block.

## Tried and abandoned
- A shim script in the scratchpad for the local `tests` package: the lock hook blocks tasks from
  writing outside the project. Used `python -c` instead.

## Known risks
- Gemini may still undershoot the budget; only a real run shows it (plan, "How to verify").
- No weekly-scripts or respec dispatch until both p3g-writer-retry and p3g-respec-guard merge.

## Next step
Architect rules on `CONTRACT_CHANGE.md`, on a `plan/p3g-writer-retry-tests` branch merged to main
first; then merge main into this branch. Then Gate 1, Gate 2 and the security review (workflow).

## Docs
- Applied here: the `batch` module and `run` docstrings; this handoff.
- Owed at close-out: spec.md numbers (SCENE_WORDS 20, LOOP_LINE_WORDS 8, WRITER_AIM_WORDS 156,
  GEMINI_TIMEOUT_S 180, generate job 60 minutes); PLAN.md section 4 (about 156 words, 70 s);
  PRD.md writer row; lessons.md 2026-12-12 entry from the plan handoff; `.harness/backlog.md` rows
  101 and 103; CLAUDE.md Status.

## Evidence
- `test_writer_retry.py` alone, same env: 8 passed.
- Full suite, `LOOM_TASK=p3g-writer-retry`, `pytest tests -m "not heavy"`: 2595 passed, 1 failed
  (the test above), 152 skipped, 31 deselected.
- Run through `python -c` that puts the repo's `tests` into `sys.modules` first (lessons 2026-11-27).
- `ruff check` on the two changed files, `mypy --strict pipeline/` (36 files) and
  `python tests/docs_check.py`: clean.
- Not run: `.harness/tests`, bandit, semgrep, actionlint (CI).
