# Contract change: p3g-writer-length needs a scene-count constant

**Test:** a new prompt test in `tests/script/test_generate_toon.py` (task p3g-writer-length), not yet written.

**Why it can't be written against today's constants.** The owner decision of 2026-12-10 says the writer prompt gives a scene count and a word count for each scene, summing to `TARGET_WORDS`, derived from constants. `pipeline/constants.py` has no scene-count target:

- `SCENES_MAX` (10) is a PR-body size cap. As a target it gives about 10 scenes of about 14 words, which matches neither fixture (paint-demo has 6 scenes, sample-65s has 7).
- The loop line has no word budget, and `HOOK_MAX_WORDS` (8) is a cap, not a share.

So no test can tie the prompt's scene count to a constant. A test that only checks the arithmetic of whatever numbers the prompt states would also pass if the implementer typed `7` into `generate.py`. That breaks the owner's decision and the project rule that numbers live only in `constants.py`.

## What the contract should say

1. **New constant** `TARGET_SCENES = 7` in `pipeline/constants.py`, anchored on sample-65s (7 scenes, a 65 s video). It must be at most `SCENES_MAX`.
2. **What the sum covers.** Proposed: `TARGET_WORDS` stays the whole narration (hook, scenes and loop line), as the prompt says today. The scene budgets then sum to `TARGET_WORDS - HOOK_MAX_WORDS - LOOP_LINE_WORDS`, which needs a second constant `LOOP_LINE_WORDS` (sample-65s and paint-demo loop lines are 20 words each). Alternative: the scene budgets alone sum to `TARGET_WORDS`, and the hook and loop line come on top (about 170 words in all, still inside `TIKTOK_WORDS`). That needs no second constant but changes what `TARGET_WORDS` means in the prompt. The owner picks one.
3. **Rounding.** 143 / 7 is not a whole number. Proposed: the prompt may give one word count per scene, or one count for every scene. The stated per-scene counts must sum to the scene budget within `TARGET_SCENES - 1` words, so the tolerance comes from a constant, not a literal.

## Test sketch, once approved

- `rules(monkeypatch)` gives the prompt outside the data block.
- A sentence holds the number `TARGET_SCENES` next to the word "scenes". The test must require that number. Today's sentence "Aim for 143 spoken words in total (hook, every scene narration and the loop line)" already has "scene", "word" and a number, so a keyword-only check would pass against today's prompt.
- The per-scene counts in the budget sentence (one repeated count times `TARGET_SCENES`, or `TARGET_SCENES` separate counts) sum to the scene budget from point 2, within the tolerance from point 3.
- `test_acceptance` calls the new test, and the module docstring gains one contract line for it.
