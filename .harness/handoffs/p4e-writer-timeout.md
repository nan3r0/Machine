# Handoff: p4e-writer-timeout

## Goal
Make the writer ask Gemini for low thinking and log one timing line per Gemini attempt, so the next timeout can be told apart from a slow Gemini (incident M2, run 47417689664).

## Status
done. Branch `task/p4e-writer-timeout` from origin/main. No heavy tests involved.

## What changed
- `pipeline/script/gemini.py`:
  - `generate_json` builds `generation_config` from the temperature (when given) and `constants.GEMINI_THINKING_LEVELS[model]` (when the model is there), and leaves it out when both are absent. The signature is unchanged, so callers and their fakes are untouched.
  - A module logger `log`. `_send_with_one_retry` takes the request body size, times each attempt with `time.monotonic()` and calls `_log_attempt` once per attempt in every branch: `<model> attempt <n>: <outcome>, <x.x> s, <n> bytes`, outcome "ok", "HTTP <code>", "timed out" or the exception type name. A per-day 429 and non-retryable errors log before they raise.
  - On "ok", `_token_counts` adds ", <i> input, <t> thought, <o> output tokens" only when all three usage fields are real ints (`type(x) is int`, so bool is out). It never raises: non-JSON, deeply nested JSON, a non-dict envelope or a non-dict usage give no suffix, and `_parse_answer` still raises the GeminiError the tests expect.
  - Final timeout message: "timed out twice" only when both attempts timed out; otherwise "Gemini request retry timed out".
  - The TimeoutError, URLError and OSError/HTTPException handlers are merged into one (`cause = error.reason` for a URLError). Same messages and retry rules as before, one log call per branch instead of three.
  - Module and `generate_json` docstrings describe the thinking level, the log line and what the timeout bounds.

## Decisions made
- Usage is parsed a second time in `_token_counts` rather than restructuring `_parse_answer`: the response is small, and keeping the parse guarded and separate is what the YAML warns about (the first prototype broke when usage parsing could raise inside the loop).
- Token counts are all or nothing: if any of the three is missing or not an int, the suffix is left out. Simpler than a partial line, and the test only needs non-ints kept out.
- Elapsed time for an HTTP error includes reading its error body, since the record is logged after the read. The difference is small and it keeps one log call per branch.
- `requests_sent` is untouched: still incremented once per attempt before the send.

## Tried and abandoned
none

## Known risks
- If Gemini itself is the slow part, low thinking may not be enough; the new lines will show it on the next run.
- Writer quality at low thinking is unmeasured (owner decision O1 in the plan handoff).
- `generation_config.temperature` on the Interactions API is still unconfirmed for the checker (plan handoff, Known risks). Not changed here.
- `pipeline/visuals/flux_cf.py` has the same "Flux request timed out twice" pattern (built from the retry alone, no per-attempt log). Out of scope here; worth a backlog item.
- Security review runs alongside Gate 2 (gemini.py is a trigger). The new log records carry only the model id, numbers, an HTTP status and an exception type name; the key, prompt, answer and error body never reach them. No new endpoint, header or secret.

## Next step
Gate 2 plus security review. After merge, the owner re-runs M2 (not on the 2026-12-04 Pacific quota day) and reads the per-attempt lines.

## Docs
- gemini.py docstrings: done in this task.
- CLAUDE.md Status line: name p4e-writer-timeout as done (close-out).
- workflow.md status row: mark p4e-writer-timeout done (close-out).
- spec.md, lessons.md: already updated on the plan branch; nothing more.
- PRD.md: none.

## Evidence
- `LOOM_TASK=p4e-writer-timeout pytest tests/script/test_gemini_timing.py tests/script/test_gemini.py`: 45 passed (acceptance included).
- `pytest tests/script/test_gemini_errors.py test_gemini_quota.py test_gemini_redirect.py test_gemini_shapes.py test_survivors.py test_batch_stop.py test_batch_log.py`: 90 passed.
- `pytest tests/script tests/factcheck -q`: 1232 passed.
- Full `pytest tests -q` with LOOM_TASK set: 2339 passed, 121 skipped (heavy and other tasks' tests; none of this task's).
- Grep for "timed out twice" outside tests: no code, workflow or runbook reads the message; spec.md's model calls row already matches the new behaviour.
- `ruff check pipeline/script/gemini.py`, `ruff format --check pipeline/script/gemini.py`: clean. `mypy --strict pipeline/`: no issues. `python tests/docs_check.py`: passed.
- pytest was run with the repo `tests` dir preloaded as `sys.modules['tests']` (a stray site-packages `tests` shadows it locally).
