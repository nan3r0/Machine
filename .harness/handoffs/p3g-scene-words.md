# p3g-scene-words
- Goal: raise `SCENE_WORDS` 20 to 23 (owner, 2026-12-12). Status: done, awaiting CI.
- What changed: `pipeline/constants.py` (23, aim 177, comment); new `test_scene_budget_survives_a_writer_that_falls_short` in `tests/script/test_writer_retry.py` (fails at 20: 0.8 * 140 + 16 = 128 < 137).
- Why: run 49035646345 left out blc1 and hubble-mirror at 134 words; the writer delivers about 80% of the scene budget.
- Decisions: `WRITER_DELIVERY = 0.8` lives in the test, from that run. 177 words is about 80 s at 132 wpm, under the 198 cap.
- Tried and abandoned: none.
- Known risks: a writer that follows the budget exactly gives about 80 s, still inside 62 to 90 s.
- Next step: owner pushes, then reruns weekly-scripts; option D of the retry plan if it still falls short.
- Docs: spec.md, PLAN.md section 4, PRD.md R23.4, CLAUDE.md Status, orchestrator State, lessons.md 2026-12-12 budget entry (all in this branch).
- Evidence: ruff clean, mypy --strict clean, pytest 2617 passed, 132 skipped, 31 deselected; docs_check passed. New test fails with SCENE_WORDS 20.
