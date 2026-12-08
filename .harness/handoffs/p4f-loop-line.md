# Handoff — p4f-loop-line
## Goal
New scripts get a loop line that stops mid-sentence (writer rejection) and a hook of at most `HOOK_MAX_WORDS` spoken words (batch flag), plus the hook and loop rules in the writer prompt.
## Status
done
## What changed
- pipeline/script/validate.py: two new public pure functions. `loop_line_problem` looks through trailing whitespace, closing quotes and brackets, then rejects ".", "!", "?" or "…". `hook_problem` counts `spell_numbers(hook).split()` against `HOOK_MAX_WORDS`. Neither is called from `problems`, so approved scripts still render and upload.
- pipeline/script/generate.py: `_HOOK_RULES` and `_LOOP_RULES` added to the writer prompt (after the format rules, with the one worked example pair). `write_script` raises GenerateError with the `loop_line_problem` message after the existing checks; `rewrite_line` and `_checked` unchanged. Docstring updated.
- pipeline/script/batch.py: `run` adds a scene-None flag from `validate.hook_problem` after the spoken-extras flags. No Gemini call, no rewrite. Docstring updated.
## Decisions made (and why)
- Loop check sits in `write_script` only, not `_checked`, since `rewrite_line` also uses `_checked` and never touches the loop line (plan handoff).
- The existing "End with a loop line that leads back into the hook" sentence in `_FORMAT_RULES` stays; the new loop rule makes it concrete.
- Flag reason holds only the count and the constant, and goes through `_flag` like every other flag (security review point).
## Tried and abandoned
- none
## Known risks / fragile spots
- The tone rule still says "Eerie, never graphic" while the hook rule names "eerie" as a mood adjective to avoid. They don't contradict (tone vs. hook wording), but the model may read them as mixed signals. Watch the next Workflow A hooks.
- The loop tail strip is a Unicode-aware regex (`\s`), so a full stop before a no-break space (which `problems` lets through) is still caught. Checked by hand only; the locked tests have no such case.
- A loop line ending in a bare abbreviation with a dot ("in the U.S.") is rejected; the model has to rephrase. Intended (it is a full stop for the voice too).
## Next step for whoever picks this up
- Gate 2 review plus security review (batch.py trigger). After merge, read the hooks and loop lines in the next Workflow A PR.
## Docs
- none inside paths_allowed. PLAN.md, PRD.md, workflow.md and backlog were updated on the plan branch. At close-out: workflow.md task status row, CLAUDE.md Status line (add p4f-loop-line).
## Evidence
- tests/script/test_loop_hook.py: 26 passed.
- tests/script + tests/test_queue_scripts.py: 1175 passed.
- Full `pytest -q --tb=short` with LOOM_TASK=p4f-loop-line: 2422 passed, 135 skipped (heavy, CI only; none are this task's tests).
- `ruff check .` clean; `mypy --strict pipeline/` no issues (35 files); `python tests/docs_check.py` passed.
- No `tests` shim was needed in this worktree's venv.
