# Handoff: p3h-writer-slim-tests (Architect, before p3h-writer-slim)

## Goal
Narrow the locked p3g cases that make the writer, batch or validate produce or check a toon spec for new
scripts, keep the cast, sprite and respec cases, and check that YAML 17 is ready.

## Status
done. Five test files, then the contract change (branch `architect/p3h-writer-slim-contract`): YAML 17 and 20,
`tests/script/test_writer_slim.py`, the backlog rows. No pipeline code. p3h-writer-slim is ready to launch.

## What changed (and why)
All five files belong to done tasks, so they always run. Every case passes on today's code and on the slim writer.
`write_spec` (the respec dispatch) keeps the same schema fields, prompt rules and cleaning until p3h-retire, so the
spec cases moved to it instead of being deleted.

`tests/script/test_generate_toon.py`
| Case | Change | Reason |
|---|---|---|
| helpers | new `Asked` fake (answers only the scene fields the schema asks for), `ask_writer`, `fill` (write_spec on the old sample-65s), `spec_rules` | the writer cases get a spec answer today and a slim one after |
| `test_acceptance` | writer: cast and narration only; specs through `write_spec` | new scripts have no spec |
| `test_schema_asks_for_a_cast_and_flat_scene_specs` | split: `test_schema_asks_for_a_cast` (writer), `test_write_spec_schema_asks_for_flat_scene_specs` | same |
| `test_prompt_carries_the_spec_rules` | split: `test_prompt_carries_the_cast_rules` (writer), `test_write_spec_prompt_carries_the_spec_rules` | same |
| `test_a_field_validate_would_reject_is_dropped` (17) | runs on `write_spec` | the cleaning lives on there |
| bad cast member (4), repeated id, cast past its cap | cast checked in both calls, spec in `write_spec` | cast rules stay. The cap case's extra member had no `kind`, so it was dropped for that and never tested the cap; it has one now |
| `test_a_cast_member_no_scene_uses_is_dropped` | `write_spec` only, renamed | a slim scene names no member, so the writer cannot know |
| `test_an_unusable_scene_raises_after_one_call` (4) | removed; its cases joined `test_write_spec_rejects_after_one_call` | the writer has no scene spec |
| `test_a_cast_with_no_usable_member_raises_after_one_call` | new | the removed case also covered this: a cast the cleaning empties must stay a rejected answer, not a script with no cast |
| two `rewrite_line` cases | start from the old fixture script | the writer no longer makes one with a spec |
| `test_write_spec_cleans_like_the_writer` | removed | same as the "cue not said" case above |

`tests/script/test_spec_writer.py`
| Case | Change | Reason |
|---|---|---|
| `test_prompt_carries_the_t8_rules` | split: kind and sprite wording in both prompts; accent, order, camera, year and label in `write_spec`'s | new scripts have no spec |
| missing kind (3), `test_kinds_are_kept` | cast in both calls, spec in `write_spec` | same |
| accent, beat order, hook word, still camera (2), moving camera, year, label (2), theory (2) | run on `write_spec` | same |
| `test_write_spec_cleans_by_the_t8_rules` | removed | the cases above now run on `write_spec` |

The other three have no case removed or narrowed:
- `test_validate_toon.py`: docstring, and the id `empty` is now `empty beside specs`. It stays a problem.
- `test_spec_rules.py`, `test_batch_toon.py`: docstrings only. Their specs are what respec still sends through
  `validate.problems`, `batch._check_toon` and `batch.pr_body`.

## Decisions made
1. Empty means the whole script. A cast script skips the ToonScene rules only when **every** scene's
   `visual.data` is empty. A mix is a damaged old file and would crash the toon renderer, so it stays a problem.
   YAML 17 reads as if the skip were per scene; the locked case rejects that.
2. The cast rules (`_cast_problems`) apply to a slim script as before.
3. An empty or missing cast still gives a script with no cast (until retire). A cast that cleaning empties is an error.
4. The batch still checks the headline's numbers on a slim script and shows "Text:" lines. Nothing in the shots look
   draws the headline, so this is only a false flag at worst; p3h-retire decides.

### Rulings on today's three findings
All three are prompt wording, so they are one contract change to YAML 17. The Flux prefix stays as it is. No model call
was made, so none of this is proven on the real models; the first weekly run after the merge shows it.
1. **Undrawable cast** (`pixel-grid`, `sun-beam`): approved. The cast rules, shared by the writer and `write_spec`, get
   "It is one solid thing with a clear outline: never light, a shadow, a pattern, a grid or an idea."
   No word filter in code: it would refuse a lighthouse or a light bulb.
2. **Cut-off figure** (`teacher`): approved, same line for characters: "A character is one whole figure, head to feet, in
   a plain standing or sitting pose." The prefix already asks for a fully visible subject, and the key check's
   `border` check is meant to catch a subject that touches the image edge, so this only lowers how often it happens.
3. **Refused harmless prompt** ("subtle posture shift"): approved, covered by the plain pose. Which words set the filter
   off is unknown. A refusal is flagged as today.

The rule does not repair prompts already in the queue, and a repaint sends the same words again: backlog row 1.

## Gaps in YAML 17, closed by the contract change
Both crashes came from running the scratch version; no locked test caught either before.
- **G1: the key check crashes on a slim script.** `preflight.dry_flags` calls `scene.build`, which raises
  pydantic's `ValidationError` on `{}`; only `ToonError` is caught, so `main` dies. Today the PR then opens without its
  "Sprite keys" section; with p3h-workflow-a a failed key-check means no PR, so every weekly run with a slim script
  whose sprites all key is lost. `preflight.py` was not in YAML 17's paths. Fix: skip a script with no visual.data.
- **G2: the PR body crashes on a slim script.** `batch._spec_line({})` raises `KeyError: 'ground'` before any script
  is written, so the whole batch is lost after its Gemini calls. In YAML 17's paths, but it was untested.
- **G3: `test_writer_slim.py` is weak.** Its writer case checks only the schema, so a prompt that keeps every spec rule
  passes. Its validate case already passes on today's code: the message is "scene 1: not a toon scene", which it does
  not look for. The new cases close both.
- **G4: merge order.** YAML 17 may be built beside p3h-workflow-a but must merge after it and p3h-shots-job: before
  that, a weekly run (Wednesday and Saturday, the workflow is active) opens a PR with scripts that have neither specs nor
  shots, which cannot render. `depends_on` now names p3h-workflow-a as a merge gate.

YAML 17 holds the rules for all four, with `preflight.py` in its paths. Six cases joined `test_writer_slim.py` and its validate
case now asks for no problem at all. The preflight case is there too: any other file would be red on main until
p3h-writer-slim is done. YAML 20 gets the paths of the respec code. The Gate 2 note on `test_generate_toon.py` is taken:
each cap is matched with its words ("4 members"), since a bare digit also matched "Scene 4" or "40".

## Tried and abandoned
- Deleting the spec cases: it would leave respec's cleaning with almost no test.
- Slim batch and prompt cases in the five files: they fail on main until p3h-writer-slim is done; only
  `test_writer_slim.py` waits for its task.

## Known risks
- `rewrite_line`'s cue rule is now only reached by old scripts, which nothing rewrites. Dead until p3h-retire.
- The prompt lines are untested on Gemini and Flux.

## Next step
Merge both PRs, then launch p3h-writer-slim. It may be built beside p3h-workflow-a and merges after it.

## Docs
- At p3h-writer-slim's close-out: PRD.md R23 (new scripts carry a cast and no spec; respec still writes one), spec.md
  Script row, architecture.md section on `weekly_scripts.yml`, workflow.md status row.
- `.harness/status.yaml`: add p3h-writer-slim-tests; the backlog rows are in.
- lessons.md: when a producer stops filling a field, run every later job on its new output, not only the tests of the
  files that change (G1 sat two jobs downstream).

## Evidence
- Today's code, rebased on origin/main (PR #421 in): full suite 3306 passed, 433 skipped (heavy, Linux shell, tasks not
  done). `ruff check .`, `python tests/docs_check.py` and `.harness/tests` green.
- Scratch slim writer, `LOOM_TASK=p3h-writer-slim`: `test_writer_slim.py` and the five files together 233 passed; all of
  `tests/script` green; toon, shots, render_one and queue tests 407 passed, 62 skipped (before the preflight fix; after it
  `test_wire.py` and `test_preflight.py` pass). `mypy --strict pipeline/` and ruff clean. Patch, with the preflight fix, in
  `out/scratch/p3h-writer-slim.patch` of this worktree (uncommitted).
- Contract change: full suite on today's code 3306 passed, 439 skipped. `test_writer_slim.py` fails all 8 cases there; on the
  scratch version it and the five files give 239 passed.
- Ten wrong variants of the scratch version each fail: an emptied cast accepted, an uncleaned cast, a "Spec:" line on empty
  data, spec rules left in the prompt, a per-scene skip, no cast rules, no preflight skip, and the members, beats or cast
  cap missing from the prompt.
- No FFmpeg, torch, heavy test or model call.
