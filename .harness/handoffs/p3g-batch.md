# Handoff: p3g-batch

## Goal
The batch exact-checks the words of a toon spec with no Gemini call, and the approval PR shows the cast and one spec line per scene.

## Status
Done locally and committed, not pushed. CI has not run.

## What changed (and why)
`pipeline/script/batch.py` only:
- `_check_visuals` hands a script with a cast to `_check_toon`: headline numbers, counter value and label, grid fill and locate place against the scene's cited facts. A counter, grid or locate miss drops that part; a headline miss keeps the text. One flag per scene.
- No paintings flag for a toon script.
- PR body: cast ids and prompts after the hook, a "Text: " line per scene, and one "Spec: " line in code spans instead of the camera, overlay and diagram lines.

## Decisions made
- The locate place is matched as whole words in one cited fact, not through `exact.unsupported`, which skips a capitalised first word.
- Particles, camera, motion, member places and counts stay out of the body for room. They are in the queue JSON in the same PR.
- A missing sprite is not flagged here. The task notes say it is a flag (owner T2); the locked test says it is paint's flag, so it stays with paint.
- Spec misses come before headline misses in a flag, so the 120-character clip cannot hide what was dropped.

## Tried and abandoned
none

## Known risks
- The counter label uses the overlay matching unchanged, so a name that is the first word of a label is not checked. The owner reads the label in the spec line.
- A rewrite can remove a cue word from the narration. p3g-respec or validate has to catch that; the batch does not.
- The body at every cap is close to `PR_BODY_MAX_CHARS` (4 scripts at every cap with every flag: 59,148 of 60,000, measured). Any new line per scene will break it.

## Next step
Gate 2 and security review (`batch.py` is in the security trigger list), then a draft PR for CI.

## Docs
- Updated in code: `_check_toon`, `_check_visuals` and `pr_body` docstrings.
- Owed at close-out: spec.md (the "PR body" row in the limits table and the model-text rule in the security section, which name neither the cast, the spec line nor the toon exact check).
- Owed at close-out: PRD.md R21.2, R21c.4 and R21d.3 describe painted and diagram scripts only (R23.4 supersedes them for toon scripts); the batch and PR-body parts of R21c.1, R21c.2 and R21d.1 too.
- Owed at close-out: workflow.md Phase 3g status, CLAUDE.md Status.
- Owed to the CSO: docs/threat-model.md boundary 6 and the "PR body injection" row do not list the cast prompts and spec words, both model text now shown in the body (in code spans). Its `batch.py` line numbers have moved.
- Owed at close-out: `.harness/status.yaml` has neither p3g-writer nor p3g-batch yet, so their tests skip in a run without `LOOM_TASK`.
- Owed to the backlog: the p3g-writer handoff offered p3g-batch the change to the writer retry prompt (lessons 2026-12-10). It needs `generate.py`, outside this task's paths, so it is not built.

## Evidence
- Red first: `LOOM_TASK=p3g-batch pytest tests/script/test_batch_toon.py`: 13 failed on the old batch.
- `LOOM_TASK=p3g-batch pytest tests -m "not heavy"`: 2524 passed, 204 skipped, 31 deselected.
- `LOOM_TASK=p3g-writer pytest tests/script/test_generate_toon.py`: 42 passed (it skips under another task id).
- `mypy --strict pipeline/`: no issues in 35 files.
- `ruff check pipeline/script/batch.py`: clean.
- `pytest .harness/tests`: 90 passed. `python tests/docs_check.py`: passed.
