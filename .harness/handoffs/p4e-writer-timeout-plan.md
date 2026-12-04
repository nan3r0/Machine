# Handoff: p4e-writer-timeout-plan (Architect)

## Goal
Find why M2 (weekly-scripts run 47417689664, 2026-12-04 20:21 UTC, main 306cd49) wrote 0 of 4 scripts on "Gemini request timed out twice", and plan the smallest fix that stays at $0 and inside the call caps.

## Status
done (plan and contracts). Branch `plan/p4e-writer-timeout` from origin/main. One implementer task: `.harness/tasks/phase4e/01_writer_timeout.yaml`. Its two test files are listed under `tests`, so `tests/conftest.py` skips them until the task is done and main stays green if this branch merges first.

## Evidence
- M2 log: antikythera-mechanism left out at +250.5 s, blc1 at +250.2 s, blood-falls at +133.4 s, then "3 Gemini errors in a row", 6 requests. 250 s = 120 s timeout + 10 s wait + 120 s timeout.
- The 134 s case: the final message "timed out twice" comes from the retry alone (`gemini.py` builds it when attempt 2 times out, whatever attempt 1 did). 133.4 s = a fast first failure (about 3 s) + 10 s + a 120 s timeout. Earlier runs show fast 503s for this model (2 to 5 s each), so attempt 1 was most likely a 503 or a non-daily 429, but it was never logged. Unknown for sure.
- Not new with Phase 3c: run 45278431238 (2026-11-23, sha 03ed55d, before the writer images work) has the same shapes (clever-hans +250 s, face-on-mars +130 s), and run 46274627996 (2026-11-29) has a +131 s blood-falls ending in a 503. Timeouts came in the same windows as 503 "high demand" answers.
- Request size (built locally with the real `write_script`, Gemini faked): now 3.4 to 3.6 k chars of prompt (about 600 words) plus a 1.3 k char schema; at 03ed55d 1.6 to 1.8 k chars plus 0.66 k. Doubled, but about 1 k input tokens is not heavy.
- Thinking: gemini.py sends no `generation_config` for the writer, so gemini-3.8-flash thinks at its default, medium ("What's new in Gemini 3.8 Flash", ai.google.dev). It supports low, medium and high; minimal returns HTTP 400. The Interactions API takes `generation_config.thinking_level` (minimal, low, medium, high, xhigh) and `max_output_tokens`, and reports `usage.total_thought_tokens` and `total_output_tokens` (aistudio.google.com/api-reference/interactions-api). The checker gemini-3.5-flash-lite defaults to minimal.
- Timeout semantics: urllib's `timeout` bounds each blocking socket operation (connect, each read), not the whole call. The Interactions response is not streamed, so in practice 120 s bounds the wait for Gemini's answer.

## Root cause
Not fully separable from the logs. Confirmed: our client could not show why (no per-attempt log, a misleading "twice"). Likely contributors: Gemini latency under load (timeouts predate Phase 3c and cluster with 503s), and the writer's default medium thinking on a doubled prompt and schema, which spends seconds before any output. Ruled out: input size as such.

## What changed (and why)
- `pipeline/constants.py` (locked): `GEMINI_THINKING_LEVELS = {WRITER_MODEL: "low"}`; a comment on `GEMINI_TIMEOUT_S` saying what it bounds (value unchanged).
- `tests/script/test_gemini_timing.py` (new): the writer sends `thinking_level` low; the checker body is unchanged; every attempt logs (also a 404, a per-day 429 and an OSError) one INFO line with outcome, `<x.x> s`, `<n> bytes` and, on success, input, thought and output tokens; a 503 then a timeout logs both and does not say "twice"; two timeouts still say "twice"; no key, prompt or answer in the lines; usage that is not an int is not logged; acceptance.
- `tests/script/test_gemini.py`: `test_request_shape` and `test_temperature_sent_when_given` now expect the writer's thinking level in `generation_config` (both call the writer model).
- `.harness/tasks/phase4e/01_writer_timeout.yaml`: paths `pipeline/script/gemini.py` only. Security review applies (gemini.py is a trigger in `.harness/config.yaml`).
- `.harness/locks.yaml` unchanged: `tests/**` and `pipeline/constants.py` already cover the contracts.

## Decisions made
- Thinking level per model in gemini.py (from constants), not a new `generate_json` parameter: the callers' locked fakes (test_generate, test_batch, test_prompt_data, test_semantic) take `(model, prompt, schema, temperature)` and would break.
- Low, not high or medium: lowest the model accepts, and Google names it for latency-critical work. The writer's quality at low is the open risk (below), checked by M2's PR review.
- No `max_output_tokens`: the docs do not say whether thought tokens count toward it, and a cut answer is invalid JSON that costs one of 8 writer calls.
- Timeout stays 120 s: a longer wait does not fix slow thinking, and the job limit (30 min) fits 4 scripts at 250 s plus checks either way. Revisit with the new logs.
- Checker untouched: it already defaults to minimal thinking and has not timed out (it was never reached in M2).

## Tried and abandoned
- A first prototype gemini.py parsed usage unguarded inside the send loop and broke the deeply nested envelope tests in test_gemini_errors.py and test_gemini_quota.py::test_counter_counts_every_request_sent. A guarded second prototype passed all 1228 tests in tests/script and tests/factcheck with LOOM_TASK set (before the two extra tests below, which it fails as expected: it logged no line for an OSError and logged usage strings verbatim). Both discarded; the YAML warns the implementer.

## Known risks
- If Gemini itself was the slow part, low thinking may not be enough; the new log lines will show elapsed time against thought tokens on the next run.
- A request that timed out on our side may still count against the 20 a day; M2 sent 6 writer requests on 2026-12-04 (Pacific day).
- `generation_config.temperature` is still unconfirmed on the Interactions API (PRD section 7), and the 3.8 Flash migration notes call temperature deprecated. The checker sends 0.0 to gemini-3.5-flash-lite and has never had a live answer: if it returns HTTP 400 the batch fails on its first check. Not changed here; watch the next run.
- Writer quality at low thinking is unmeasured.
- Local pytest needs the repo `tests` dir preloaded as `sys.modules['tests']` (a stray `tests` package shadows it). CI is unaffected.

## Owner decisions
- O0 (urgent): `weekly-scripts` is active and its Saturday cron fires 2026-12-05 06:00 UTC (22:00 PST on 2026-12-04, the Pacific quota day M2 already used) on the unfixed client. Disable it until p4e-writer-timeout merges, or accept a likely second failure.
- O1: accept low thinking for the writer (default here). If M2 scripts read worse, try medium with a longer timeout.
- O2: when to re-run M2. Not on 2026-12-04 Pacific (6 writer requests already spent); after the task merges.

## Next step
Orchestrator: launch p4e-writer-timeout (Sonnet, security review alongside Gate 2) on a branch from `plan/p4e-writer-timeout`; merge this branch right before or with it. Then the owner re-runs M2 and reads the per-attempt lines.

## Docs
Done on this branch:
- spec.md: model calls row (timeout meaning, writer thinking level, per-attempt log line).
- workflow.md: status row and Phase 4e wave 2 line.
- lessons.md: 2026-12-04 entry on the hidden first failure and the default thinking level.
At close-out: gemini.py docstrings (in the task); CLAUDE.md Status line naming p4e-writer-timeout; PRD.md needs no change (no requirement moves).

## Evidence (commands)
- `gh run view 47417689664 --log` (grepped), plus runs 45300151673, 45674203276, 46274627996, 45278431238.
- `LOOM_TASK=p4e-writer-timeout pytest tests/script/test_gemini_timing.py tests/script/test_gemini.py`: 13 failed, 32 passed. Failures are the expected ones: `KeyError: 'generation_config'` / missing `thinking_level` (request shape), and no attempt log records (unpack of 0 lines).
- Without LOOM_TASK: full `pytest tests` 2294 passed, 162 skipped; `pytest .harness/tests` 90 passed; `python tests/docs_check.py` passed; `ruff check .` clean.
