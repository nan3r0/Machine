# Handoff: p3c-contracts-diagram-script (Architect, test_author)

## Goal
Lock the script-side contracts for diagram scenes (the `diagram` key and its `items` in validate, the writer and the PR body) with the owner's G6 answers, and add the `diagram-demo.json` fixture, before p3c-validate-images, p3c-writer-images and p3c-batch-images start.

## Status
done, on branch `plan/p3c-contracts-diagram-script` (from origin/main 7902d7c), committed, not pushed. Main stays green: the three new test files belong to unbuilt tasks, so conftest skips them.

## What changed
- `pipeline/constants.py`:
  - DIAGRAM_TEMPLATES ("chart", "steps");
  - DIAGRAM_KINDS ("counter", "percent", "compare", "steps"), with no "title" (G6);
  - DIAGRAM_ITEMS (counter 1, percent 1, compare 2, steps 2 to VISUAL_ITEMS_MAX);
  - DIAGRAM_TEXT_MAX_CHARS 280;
  - the VISUAL_DATA_SCENES_MAX comment now says it caps painted overlays.
- `tests/script/test_validate_diagram.py` (new, owner p3c-validate-images). It covers:
  - the key pair (both or neither) and the kinds, with "title" rejected;
  - item counts and value formats per kind, and the text rules on every label and value;
  - the summed text cap, checked just over it and exactly at it;
  - every scene may carry a diagram, and there is no scene-1 rule;
  - `diagram` and `items` are rejected in painted scripts, and set, pose and unknown keys in diagram scripts;
  - diagram-demo is valid and shows all four kinds.
- `tests/script/test_generate_diagram.py` (new, owner p3c-writer-images). It covers:
  - the flat `diagram` enum with "none", and `items` (maxItems 4, label and value strings);
  - fields that land in the scene data, only in diagram scripts;
  - 20 broken shapes, each dropped with no extra call;
  - text-cap drops in scene order;
  - the prompt rules (kinds, templates, cited numbers, sentence case, label cap), read by keyword;
  - rewrite keeps the diagram.
- `tests/script/test_batch_diagram.py` (new, owner p3c-batch-images). It covers:
  - the exact check on labels and values, with the overlay value matching;
  - drop rules for six miss cases;
  - one Flag per script for all diagram misses;
  - no flag for a diagram script without diagrams;
  - kind and items shown as code spans, and model text that cannot escape them;
  - a real body for 7 diagram scripts at every cap.
- `tests/test_render_constants_visuals.py`: the PR body arithmetic takes the larger of the painted and the diagram per-script cost.
- `tests/fixtures/scripts/diagram-demo.json` (new). It is demo-data's words and facts, template "chart", with the spike's diagram keys:
  - scenes 2 to 6 carry counter 300, steps Wind?/Magnets?/Pranks?, percent 40%, steps (thin ice, sun, wind) and compare 2 vs 5;
  - scenes 1 and 7 were the spike's title scenes and now show no diagram;
  - set, pose and camera are gone, and every scene's `visual.type` is "chart".
- Task YAMLs:
  - `09_batch_images.yaml` notes: the new drop rule and the one-flag rule replace the "becomes title" fallback;
  - `06b_contracts_diagram_render.yaml` notes: the G6 overrides (four kinds, no particles, D3, sentence-case labels);
  - `20_diagram.yaml`: four kinds in the title and notes.
- `PRD.md`: section 4 "Phase 3c: diagram scenes (script side)" with R19d and R21d; section 7 records G6 and its consequences.
- `.harness/locks.yaml`: no edit. `tests/**` and `pipeline/constants.py` already cover every new path.

## Decisions made
- **No title fallback, so a miss drops the diagram.** A label or value miss drops the scene's whole diagram, and the scene holds the previous one. The one exception is a value miss on a steps diagram: steps values are optional, so all of that diagram's values go and the labels stay. That keeps validate's rule that steps values are all set or all empty.
- **One diagram Flag per script, not one per scene.** About 1,222 characters per script are left above the Phase 2 worst case. Ten per-scene flags of about 140 characters would not fit even before the items. The single Flag (scene None) names each scene and missing token, clipped to REASON_MAX_CHARS.
- **DIAGRAM_TEXT_MAX_CHARS is 280, not 160.**
  - diagram-demo uses 152 in 5 diagrams. 160 leaves no room, and a diagram on each of 7 scenes at that average is about 213.
  - 320 fits on paper, but the prototype body measured 59,834 of 60,000. At 280 it measures 59,554 (446 spare, about 64 per script, close to the painted side's margin).
- **Labels in sentence case.** `exact.unsupported("HEAVIEST STONE, KG", ...)` returns heaviest, stone and kg as unknown names. All-caps labels would be flagged on every run, so the writer is asked for sentence case and the renderer sets the case. The fixture uses sentence case, and 06b's notes say so.
- **Compare takes counter-format values** ("2", "1,200 kg", "$3.5"). Steps values stay free short text (all or none), as before.
- **`items` without `diagram`, or `diagram` without `items`, is invalid.** The old chart/map `items` rule goes with p3c-validate-images.
- **No flag for a chart or steps script with no diagrams.** The re-plan's fallback (flat sets) covers it, and such a flag would break `tests/script/test_batch.py`, whose fixture is a "steps" script with no visuals (the warning from p3c-contracts-script).
- **Scene 4's 40% stays.** It is derived (slowest over fastest), not cited, and the fixture's description says so. It is the only percent in the fixture, so the M1b render shows the kind. diagram-demo is a render and validate fixture only: no test runs it through the exact check, and demo-data's fact ids 1 to 6 have no source file anyway.

## Tried and abandoned
- DIAGRAM_TEXT_MAX_CHARS 320 ("twice the demo"): it fits the arithmetic, but the prototype body left 166 characters for 7 scripts. A slightly wordier layout would fail, so it went down to 280.
- One Flag per diagram miss (the re-plan's "Each is a Flag"): it does not fit PR_BODY_MAX_CHARS. See Decisions.
- A prompt check that "title" is not named after "diagram": the prompt names the `title` field, so this would test phrasing. The schema enum test covers the dropped kind.

## Known risks
- **Tight PR body.** The prototype layout puts the kind span on the scene line and each item on its own line (`- \`label\` \`value\``). A layout that adds a label word to every item line can fail `test_real_body_at_every_cap_fits`, which is the intended check.
- The exact layer skips a capitalised first word as a sentence start, so "Navy call" passes while "the Navy call" is caught. This is existing behaviour of `normalise.proper_nouns`, also noted for overlays.
- `test_validate_diagram.py` and `test_validate_visuals.py` share validate.py. In the prototype, the old map-items path let `items` through in a "map" script; the real implementation must reject `items` in every painted script, as test_validate_visuals already requires.
- A non-dict scene in the writer answer must still raise GenerateError (`test_generate.py` "bad type"). The quick prototype broke it with `scene.get`.

## Next step
1. Owner: push and merge before p3c-validate-images.
   ```
   git push -u origin plan/p3c-contracts-diagram-script
   gh pr create --base main --head plan/p3c-contracts-diagram-script --title "p3c-contracts-diagram-script: diagram scene contracts, writer and PR body tests, diagram-demo" --fill
   ```
2. Owner items:
   - DIAGRAM_TEXT_MAX_CHARS 280 and the one-flag-per-script rule are new and come from arithmetic, with no gate behind them;
   - scene 4's derived 40% in diagram-demo. Keep it for M1b coverage, or drop it and lose the percent kind from the demo render.
   - no flag for a chart or steps script with no diagrams, while a painted script with too few prompts is flagged. Both fall back to the flat sets, which may not survive p3c-retire-host. Adding the flag means moving test_batch.py's writer answer to a script with diagram fields once p3c-writer-images accepts them.
   - labels are written in sentence case, because the exact check reads capitalised words as names.
3. Orchestrator: wave 6, p3c-validate-images and p3c-contracts-render.

## Docs
- Applied: PRD.md sections 4 (R19d, R21d) and 7 (G6); workflow.md criterion-to-test rows for R19d and R21d; the notes in `09_batch_images.yaml`, `06b_contracts_diagram_render.yaml` and `20_diagram.yaml`.
- Owed at close-out (orchestrator or Scribe):
  - CLAUDE.md Status: wave 5 p3c-contracts-diagram-script done; next is wave 6.
  - `.harness/handoffs/orchestrator.md` State.
  - status.yaml and the workflow.md Phase 3 status row.
  - `.harness/handoffs/p3c-replan-animation.md` "Data model" table and "Batch" bullets: no title kind, the new drop rule, one Flag per script, cap 280.
- Owed later: architecture.md and PLAN.md at phase close-out, as listed in p3c-replan-animation.
- lessons.md: none. The flag overflow and the all-caps exact-check miss were caught at contract time, before any build.

## Evidence
- Full suite without LOOM_TASK (repo `tests` preloaded as `sys.modules['tests']`): 1841 passed, 433 skipped.
- `pytest .harness/tests`: 90 passed. `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 35 files. `python tests/docs_check.py`: passed.
- Against today's code, with each owner task as LOOM_TASK:
  - test_validate_diagram: 58 failed, 27 passed;
  - test_generate_diagram: 30 failed;
  - test_batch_diagram: 10 failed, 3 passed (the no-flag cases and the escape guard).
- Against throwaway prototypes of validate.py, generate.py and batch.py (all reverted with `git restore`):
  - test_validate_diagram: 84 passed, 1 failed. The failure is the old map-items path, see Known risks.
  - test_generate_diagram: 30 passed. With test_generate and test_prompt_data, everything passed except the prototype's non-dict-scene case.
  - test_batch_diagram: 13 passed, along with test_batch and test_batch_hook.
- Capped diagram body measured with the prototype `pr_body`: 59,834 at cap 320 and 59,554 at cap 280. The arithmetic test computes 51,441 + 7 × 1,140 = 59,421 at 280 (59,701 at 320).
- `exact.unsupported` probe: "HEAVIEST STONE, KG" gives [heaviest, stone, kg]; "Heaviest stone, kg" gives [].
