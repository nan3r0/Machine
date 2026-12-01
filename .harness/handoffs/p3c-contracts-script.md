# Handoff: p3c-contracts-script (Architect, test_author)

## Goal
Lock the script-side contracts for painted scenes (image prompts, camera, motion, overlays) in validate, the writer and the PR body, with the owner's G2b answers and the 2026-12-01 routing split, before p3c-validate-images, p3c-writer-images and p3c-batch-images start.

## Status
done, on branch `plan/p3c-contracts-script` (from origin/main 0f1893a), committed, not pushed. Main stays green: the three new or rewritten test files belong to unbuilt tasks, so conftest skips them.

## What changed
- `pipeline/constants.py`: PAINTED_TEMPLATES ("story", "map"), OVERLAY_KINDS ("counter", "timer", "percent"), OVERLAY_UNIT_MAX_CHARS 3, OVERLAY_TIMER_MAX_S 3599 (m:ss up to 59:59), MOTION_LAYERS ("fog", "ripples", "snow", "dust", "bubbles"). CAMERA_MOVES, the VISUAL_* caps, IMAGE_PROMPT_MAX_CHARS and IMAGES_PER_VIDEO are reused.
- `tests/script/test_validate_visuals.py` (owner p3c-validate-images, rewritten): the painted keys and their value rules, the routing split (painted keys rejected in "chart" and "steps" scripts; set, pose and items rejected in painted ones), the scene-1 image rule, the image and overlay caps, the paint-demo fixture, and the migrated sample-65s (template "story", no set, pose or items, a "percent" overlay of "95%"). Nothing about chart or steps `items` or diagrams: that is p3c-contracts-diagram-script.
- `tests/script/test_generate_visuals.py` (new, p3c-writer-images): one call, flat per-scene schema fields with no anyOf, data mapping ("none" and "" mean absent), broken fields dropped without a call, caps kept in scene order, scene 1 gets a prompt, diagram templates drop painted fields, prompt rules read by keyword, rewrite keeps the visual.
- `tests/script/test_batch_visuals.py` (new, p3c-batch-images): overlay exact check and value matching, a miss flagged and the overlay dropped with no Gemini call, the fewer-paintings flag for painted scripts only, the body shows camera, motion and overlay in code spans but no prompt text, model text cannot escape, and a real body at every cap with 16 flags a script.
- `tests/test_render_constants_visuals.py`: the PR body arithmetic replaces the set, pose and items terms with camera, motion, overlays and the new flags, and asserts that the prompts cannot fit.
- `tests/script/test_batch.py`: `writer_answer` uses template "steps" instead of "story", so the painted-only fewer-paintings flag does not break the existing batch tests (test_batch_hook asserts exact flag lines).
- `tests/fixtures/scripts/paint-demo.json` (new): the render spike's sailing-stones draft with p3c-motion-spike's chained (S) prompts for scenes 1, 2, 3, 5, 6 and 7 (top-zone stills), motion per the spike table, template "story", two counters.
- `.harness/tasks/phase3c/09_batch_images.yaml`: notes say no prompt text in the body, the flag rule and the value-matching rule.
- `PRD.md`: section 4 "Phase 3c: painted scenes (script side)" with R19c and R21c; section 7 records G2 (2026-11-28), G2b (2026-12-01) and the no-prompts-in-the-body decision.
- `.harness/locks.yaml`: no edit needed. `tests/**` and `pipeline/constants.py` already cover every new contract and test path.

## Decisions made
- **Image prompts are not in the PR body.** The plan's own numbers do not fit: the Phase 2 worst case measures 51,441, and 7 x 8 x 300 = 16,800 more goes past both PR_BODY_MAX_CHARS (60,000) and GitHub's 65,536. Even 100-character prompts overflow once overlays and flags are added. The prompts are in the committed `queue/approved/<id>.json` diff, next to the paintings (G4 a). Asserted in the arithmetic test. **Owner item** (see below).
- **Value matching is the existing exact layer, unchanged.** `exact.unsupported` already reads "3219" as "3,219" and "95%" as "95 percent" (checked). The batch passes the label and value through it against the scene's own cited facts. No new normaliser.
- Overlay value formats: counter `$`? digits with commas and decimals, then an optional unit of 1 to 3 letters after one space or none; timer whole seconds 1 to 3599; percent `0%` to `100%`. `motion: "none"` is invalid in the data (absent means none); the writer maps "none" to absent.
- An empty or blank `image` is invalid in the data. The writer turns "" into "keeps the previous picture".
- One Flag per overlay miss (label and value together) and one fewer-paintings Flag per script, to keep the body inside the cap.
- paint-demo was lengthened with sourced facts only (102 width, 107 broke up in light winds, 109 not strong winds or thick ice): the draft predicted 60.1 s under the locked syllable rate (254 syllables at 253.5 a minute), under the 62 s floor that p3c-syllables will enforce. Now 176 words, 281 syllables, about 66.5 s. Every scene, the hook, the loop line and both overlays pass `exact.unsupported` against `sources/sailing-stones.yaml`.
- The draft's overlay label "meters, the longest trail" is 25 characters (cap 24), so it is "the longest trail" with value "224 m" (a counter unit).
- Routing keys off `script.template`, not the scene's `visual.type`.

## Tried and abandoned
- Showing the prompts (or clipped prompts) in the PR body: does not fit the cap, see Decisions.
- Flagging only scripts with 1 to 3 prompts so the old batch tests stay as they are: a painted script with no prompts falls back to flat sets for the whole video, the case the owner most needs to see. The batch test fixture moved to "steps" instead.
- Using sample-65s as the validate test base: it stays "steps" with set and pose until p3c-validate-images migrates it, so the tests use paint-demo.
- An overlay label "kilometres apart" in the body test: the same words sit in the plain-text fact line, so the code-span check could not tell them apart. The label is "between the posts".

## Known risks
- **Tight PR body.** The prototype layout (camera and motion spans appended to the scene line, one overlay line of three spans) leaves about 80 characters a script. A wordier layout ("Camera: ...") fails `test_real_body_at_every_cap_fits`. That is the intended check.
- The exact layer skips a capitalised first word as a sentence start, so an overlay label that opens with an unknown name ("Bloop deep") is not caught; "the Bloop deep" is. Existing behaviour of `normalise.proper_nouns`, not changed here.
- Writer edge case for the implementer: if scene 1 has no usable prompt and the cap is already full, copying a prompt into scene 1 must not make 9. The tests do not hit it; validate would reject it.
- `tests/test_render_one_visuals.py` (heavy) still renders demo-data, which the new validate rejects. It is owned by p3c-router-paint (not done), so it is skipped on main; p3c-contracts-render rewrites it.
- p3c-contracts-diagram-script: the batch fixture is now a "steps" script with no diagram keys. If that task adds a flag for a diagram script without diagrams, the old batch tests break the same way; move the fixture or scope the flag.

## Next step
1. Owner: push and merge before p3c-validate-images:
   ```
   git push -u origin plan/p3c-contracts-script
   gh pr create --base main --head plan/p3c-contracts-script --title "p3c-contracts-script: painted scene contracts, writer and PR body tests, paint-demo" --fill
   ```
2. Owner items:
   - Confirm prompts stay out of the PR body (PRD section 7 marks it "owner to confirm"). The alternative is a PR comment with the prompts, posted by the weekly workflow, which is p3c-weekly-images scope.
   - OVERLAY_TIMER_MAX_S 3599 and OVERLAY_UNIT_MAX_CHARS 3 are new numbers with no spike or gate behind them.
3. Orchestrator: wave 5, p3c-contracts-diagram-script.

## Docs
- Applied: PRD.md sections 4 and 7; `09_batch_images.yaml` notes.
- Owed at close-out (orchestrator or Scribe): CLAUDE.md Status (wave 4 contracts-script done; next p3c-contracts-diagram-script); `.harness/handoffs/orchestrator.md` State; status.yaml and the workflow.md Phase 3 status row for p3c-contracts-script; `.harness/handoffs/p3c-plan.md` "Script writer" (the PR body shows camera, motion and overlay, not the prompt) and "Scene format" (`motion` decided, values as in R19c.3).
- Owed later: architecture.md and PLAN.md at phase close-out, as listed in p3c-replan-animation.
- lessons.md: none. The PR body overflow is a plan arithmetic gap caught before any build.

## Evidence
- Full suite without LOOM_TASK (repo `tests` preloaded as `sys.modules['tests']`): 1841 passed, 305 skipped.
- `pytest .harness/tests`: 90 passed. `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 35 files. `python tests/docs_check.py`: passed.
- Against today's code, with each owner task as LOOM_TASK: test_validate_visuals 84 failed and 26 passed, test_generate_visuals 27 failed, test_batch_visuals 10 failed and 6 passed (the passes are the no-flag cases and the escape guard).
- Against throwaway prototypes (validate.py with the sample-65s migration, generate.py, batch.py, all reverted): test_validate_visuals plus test_queue_scripts 112 passed; the full suite with LOOM_TASK=p3c-validate-images 1951 passed; test_generate_visuals, test_generate and test_prompt_data all passed except one old generate case that the quick prototype broke (a non-dict scene; a real implementation must keep it); the batch suites with test_batch_visuals 71 passed.
- Heavy renders after the sample-65s migration: `pipeline/visuals/router.py` reads `visual.data` only with `.get` (set, pose, camera, items), so the new keys are ignored by the old router; `tests/test_render_one.py` extracts golden frames but compares none to committed images, and `tests/test_render_default.py` only checks the workflow default path. Its non-heavy tests passed in the prototype run.
- PR body measured with `batch.pr_body` at every cap: 51,441 with 11 flags a script, 52,393 with 12, 56,201 with 16.
- paint-demo counted with the spike's counting rules: 176 words, 281 syllables, 66.5 s predicted.
