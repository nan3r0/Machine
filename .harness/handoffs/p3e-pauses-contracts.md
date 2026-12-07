# p3e-pauses-contracts

**Goal:** lock the sentence-pause contracts (constants, sentence rule, voice and length tests) before p3e-pauses.

**Status:** done, pending owner approval of `.harness/handoffs/p3e-pauses-plan.md`.

**What changed (and why):**
- `pipeline/constants.py`: `SPEECH_SENTENCE_PAUSE_S` 0.35 and `SPEECH_QUESTION_PAUSE_S` 0.6; `TIKTOK_SYLLABLES` (234, 338) and `TARGET_SYLLABLES` 245 include the pause term.
- New `tests/script/test_sentence_pauses.py` and `tests/voice/test_kokoro_pauses.py`; `tests/script/test_validate_length.py` moved to the pause model (now owned by p3e-pauses); `tests/test_speech_rate.py` follows the new sizes and checks the pauses stay under `MAX_SILENCE_S`.
- Task YAMLs in `.harness/tasks/phase3e/`. PLAN.md section 4, spec.md (predicted length and format rows), PRD.md decision log.

**Decisions made:** see the plan: shared rule in `validate.py`; pause overrides as `synthesize()` keyword arguments; listening run as a throwaway spike branch, not a render.yml input; `SPEECH_FULL_STOP_PAUSE_S` kept until p3e-pauses drops its import.

**Tried and abandoned:** a new `pipeline/voice/sentences.py` module: the length model (domain) would have imported an adapter; the rule went into `validate.py`. Top-level `from pipeline.script.validate import sentence_pauses` in tests: it breaks collection on main before p3e-pauses lands, so tests call `validate.sentence_pauses`.

**Known risks:** in the plan (abbreviations, Kokoro edge silence, variant C near 90 s for sample-65s).

**Next step:** owner approves the plan and pushes `plan/p3e-pauses`; after merge, launch p3e-pauses.

**Docs:** done here: PLAN.md, PRD.md, spec.md. Owed at close-out: CLAUDE.md Status (Phase 3e open); architecture.md section 2 gets the kokoro-to-validate edge when p3e-pauses lands.

**Evidence:** with a throwaway correct implementation (discarded), `LOOM_TASK=p3e-pauses` full suite 2386 passed, 122 skipped. On current code: no `LOOM_TASK` 2319 passed, 189 skipped; `LOOM_TASK=p3e-pauses` only the 24 new-model tests fail. `pytest .harness/tests` green; `ruff check` on the five changed files clean; `python tests/docs_check.py` passed. Local runs need the stray `tests` package shim (lessons.md 2026-11-27).
