# Handoff: p3g-spec-rules-contracts (test_author)

## Goal
Task 4 of `.harness/handoffs/p3g-writer-retry-plan.md`: lock the T8 writer and validate rules (owner decided T8 go on 2026-12-12; rules from the plan's "T8 decision folded in" and p3g-gen-check's "What T8 needs"). That means `CastMember.kind`, the validate and writer rule tests, and the task YAMLs of p3g-spec-rules and p3g-spec-writer (tasks 5 and 6). No implementation.

The owner decided on 2026-12-12 that this task no longer waits for the writer re-test (plan task 3). It was written before that run.

## Status
done. The new tests fail today for the right reason, and the rest of the suite is green.

## What changed (and why)
- `pipeline/schema.py`: `CastMember.kind: Literal["object", "character"] | None = None`. None keeps the approved files parsing, and validate will reject it, so a cast without kinds cannot pass. A default of "object" would have let the old specs through the accent rule unseen.
- `pipeline/constants.py`: `TOON_CAST_KINDS`, `TOON_YEAR_RANGE = (1000, 2100)` and `TOON_THEORY_WORDS` (theory, guesses, suspected, blamed, perhaps and similar words).
- Contract docstrings, no code:
  - `validate.problems` now lists the T8 rules.
  - `generate.write_script` covers the kind schema, the prompt rules and the cleaning. `write_spec` cleans the same way. The generate module docstring now gives cast items as `{"id", "prompt", "kind"}`.
- New `tests/script/test_spec_rules.py` (owned by p3g-spec-rules, 84 cases). It covers:
  - a missing kind;
  - accent on a character;
  - beat order, with the hook before scene 1 and the loop line after the last scene, a repeated word that can cue a later beat, and two beats on one word;
  - a still pull_out or follow (every other motion passes);
  - year counters at both bounds, with or without a comma (a unit, or 999 or 2101, passes);
  - label words the scene does not say, including a word from another scene;
  - a label equal to the headline (a counter may show the headline's number: sample-65s scene 2 is the M3 parity fixture);
  - a theory beat with no theory word and no question, every word of the list, a question, and a theory word inside a longer word.
- New fixture `tests/fixtures/toon/blood-falls-t8.json`: a frozen copy of the writer-filled blood-falls spec that p3g-gen-check reviewed. `test_the_gen_check_faults_are_found` expects its real faults: order in scene 2, year and label in scene 3, still pull_outs in scenes 4 and 7, and no kinds. It also expects scenes 1, 5 and 6 to pass once kinds are set.
- New `tests/script/test_spec_writer.py` (owned by p3g-spec-writer, 19 cases). It covers:
  - the cast schema is exactly `id`, `prompt` and `kind`, with the kind enum, in both calls;
  - the prompt carries each T8 rule, and does not contain "rejected";
  - the cleaning: a missing or bad kind drops the member with its members and beats, a character's accent becomes false, out-of-order beats drop, a still pull_out or follow drops, a year counter, unsaid label or headline label turns the counter off, and a theory beat with no theory word becomes a fact;
  - `write_spec` cleans the same way.
- Both toon fixtures gain `kind`: whale, squid and creature are characters, everything else is an object.
- Locked tests of done tasks, edited so they pass before and after tasks 5 and 6:
  - `test_batch_toon.py` CAST and the capped cast get a kind. `model_dump` now emits `kind`, and two tests failed without it.
  - `test_validate_toon.py`:
    - cast members it adds get a kind;
    - the loop-line and cue-cap cases set the last beat, not the first, so beats keep spoken order;
    - the beats cap repeats one beat;
    - the passing label-cap case puts the label word in the narration.
  - `test_generate_toon.py`:
    - cast schema keys are a superset of `{"id", "prompt"}`, and the exact set is in test_spec_writer;
    - cast literals carry a kind, so each case still tests its own fault;
    - the "seventh beat" case copies the last beat, so the extra beats keep order.
- `test_schema_toon.py`: `TOON_CAST_KINDS` equals the values of `CastMember.kind`, like the other toon enums.
- Task YAMLs: `10_spec_rules_contracts.yaml` (this task, committed now), `11_spec_rules.yaml` (validate.py plus the strip of the four toon scripts) and `12_spec_writer.yaml` (generate.py).

## Decisions made
- **The respec candidate test became none, and respec.py does not change.** The plan widened respec candidates to "approved scripts whose spec fails current validate". That rule can never fire on a green main. `tests/test_queue_scripts.py` (R12.3, done task p2-validate) requires every `queue/**/*.json` file to pass `validate.problems`. Merging p3g-spec-rules with the four toon scripts as they are would turn main red, and p3g-spec-writer could not pass Gate 1 to fix it. So p3g-spec-rules strips the four scripts back to no cast and empty `visual.data` in the same PR as the validate change (the four files are in its `paths_allowed`). Checked: all four then pass validate, both today and with a prototype of the new rules. The existing no-cast rule then picks them up. Doing the strip in that task, not in a separate PR before it, leaves no window in which a respec could write kind-less casts that pass today's validate.
- "Moving" means the beat's motion is not `still`. This gives exactly the gen-check's counts (1 in antikythera, 2 in blood-falls, 2 in clever-hans). The spike counted `pulse` as moving, and paint-demo's `shake` pull_out passes.
- Beat order matching is greedy and non-decreasing. Each cue takes the first matching word at or after the previous beat's word. Two beats on one word are allowed, because the spike keeps the last mark at one time.
- Year: a "counter" value of digits and commas only (no unit) that reads as a number from 1000 to 2100. The ceiling is that a real count in that range with no unit is refused, so the writer must give it a unit.
- Headline repeat: the label's words equal the headline's words. A matching number is not a repeat, because the M3 parity fixture shows 3,219 under "Heard 3,219+ km apart". The blood-falls 1911 case is caught by the year and label rules.
- Theory: a word of `TOON_THEORY_WORDS` or a "?" anywhere in what the scene says. The question counts because the gen-check judged clever-hans scene 4's ghosted horse, under a question, as right.
- Cast-prompt rules (an isolated object on a plain ground, never a landscape or green, naming the visible feature) are prompt rules backed by the sprite key check, as the plan says. They are not validate checks.
- The respec cap stays at `SCRIPTS_PER_BATCH` (4). In name order the four stripped scripts come first, and linear-b waits for the next dispatch. The plan's "5 calls" was approximate.
- No `locks.yaml` change: `tests/**`, `pipeline/schema.py` and `pipeline/constants.py` are already locked.

## Tried and abandoned
- A test that the four live toon scripts in `queue/approved/` fail validate. They will pass after the respec, so a locked test would turn red: the same mistake as lessons 2026-12-08. It was replaced by the frozen `blood-falls-t8.json` specimen.
- The widened respec candidate rule and its three tests, removed for the R12.3 reason above.
- A separate owner strip PR before p3g-spec-rules. A `notes` line cannot hold back a task whose `depends_on` is met, and a respec between the strip and the validate change would write kind-less casts that pass today's validate. The strip moved into p3g-spec-rules.
- A set of "moving" motions (slide, drift and others). It was stricter than the spike and failed paint-demo scene 2 (`shake`).
- A checker script in the scratchpad. The lock hook blocks writes outside the repo, so it ran as `python -` on stdin.

## Known risks
- **Order:** p3g-spec-rules (with the strip), then p3g-spec-writer, then one respec dispatch on a Pacific Sunday, Monday or Thursday. A respec between the first two writes nothing for the four scripts, because validate refuses a cast without a kind, and wastes up to 8 Gemini requests. A respec before p3g-spec-rules touches only linear-b, since the four still have a cast.
- After the strip, `queue/images/<id>/` keeps the four scripts' sprites until the respec repaints them. paint writes by cast id, so a new cast with a different id leaves an orphan jpg. Not in any task's scope: check whether paint or the PR flow cleans those up, or delete them by hand.
- `tests/voice/test_kokoro_pauses.py` reads the four scripts' narration by name. The strip keeps the words, so it stays green; no other test reads them (grepped).
- `youtube.py` and `render_one.py` call `validate.problems`. Stripped scripts are painted-shape scripts until respecced. That matters only after go-live, which waits for the port.
- The label rule refuses unit abbreviations the narration does not say (for example "km" when it says "kilometres"). sample-65s keeps "km" in the value, which is not checked against the narration.
- The theory list is a fixed set. A theory phrased otherwise ("some said") turns into a fact frame, and the writer logs nothing about it.
- Local pytest needs a shim. A site-packages `tests` package (from py_clob_client, py_order_utils and py_builder_signing_sdk) shadows the repo's `tests` namespace, so `pytest` fails at collection with "No module named 'tests.script'". It runs with `python -c "import sys,types; sys.path.insert(0,'.'); m=types.ModuleType('tests'); m.__path__=['tests']; sys.modules['tests']=m; import pytest; sys.exit(pytest.main([...]))"`. CI is not affected.

## Next step
1. The orchestrator opens and merges this branch's PR.
2. Then p3g-spec-rules (validate plus the strip), then p3g-spec-writer (sequential, because task 6 depends on 5).
3. Then the owner dispatches one respec.

p3g-contracts-render (plan task 7) can start after this merge.

## Docs
- Applied here: this handoff, and the task YAMLs 10, 11 and 12.
- Owed at close-out (orchestrator):
  - `.harness/status.yaml`: p3g-spec-rules-contracts done.
  - `.harness/handoffs/orchestrator.md` and CLAUDE.md Status: T8 contracts merged, the queue strip inside p3g-spec-rules, the respec after p3g-spec-writer.
  - spec.md: `CastMember.kind` in the data model, and the T8 numbers (`TOON_CAST_KINDS`, `TOON_YEAR_RANGE`, `TOON_THEORY_WORDS`).
  - PRD.md: writer and validate rows (T8 rules).
  - `.harness/handoffs/p3g-writer-retry-plan.md`: tasks 4 to 6 as built (no respec widening; the queue strip is part of p3g-spec-rules).
  - `.harness/backlog.md`: a row for orphan sprites in `queue/images/` after the strip.
  - lessons.md: "2026-12-13: the plan widened respec candidates to scripts that fail validate, but R12.3 (test_queue_scripts) keeps every queue file valid on main, so the rule could never fire and the validate change would have turned main red. Rule: a validate tightening cleans the queue in the same PR or before it, and a plan checks the queue test before relying on invalid queue files."
  - lessons.md (environment): a site-packages `tests` package shadows the repo's tests namespace locally. The shim command is in this handoff's Known risks.

## Evidence
- `pytest -m "not heavy" tests .harness/tests` (through the shim): 2690 passed, 253 skipped, 0 failed.
- `LOOM_TASK=p3g-spec-rules pytest tests/script/test_spec_rules.py`: 21 failed, 63 passed. The failing cases are every rule's reject case (validate has no T8 rule yet). The pass cases are the allowed cases, which pass today too.
- `LOOM_TASK=p3g-spec-writer pytest tests/script/test_spec_writer.py`: 13 failed, 6 passed. The failures are: no `kind` in the schema, no T8 prompt rules, and no cleaning (so validate would reject, or the spec keeps the fault). The bad-kind cases ("animal", 3) already pass, because CastMember parsing drops them.
- After the gen-check specimen test was added, the validate prototype was applied again: test_spec_rules 84 of 84, then reverted with `git restore`.
- A throwaway prototype of both tasks, reverted with `git restore` before commit: test_spec_rules 83 of 83 and test_spec_writer 22 of 22 (it included the three respec tests since removed), and the full non-heavy suite green except test_queue_scripts. That one failure is what found the R12.3 conflict.
- Stripped copies of the four toon scripts: `validate.problems` is `[]` for each (story template, empty data), with and without the prototype.
- `ruff check .`: clean. `mypy --strict pipeline/`: clean. `mypy --strict` on both new test files: clean. `python tests/docs_check.py`: passed.
