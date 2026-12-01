# p3c-validate-images

## Goal
validate.py checks painted scene data (image, camera, motion, overlay) and diagram scene data (diagram, items); sample-65s migrated to a painted story.

## Status
partial, awaiting CI: the heavy `tests/test_render_one_visuals.py::test_acceptance[sample-65s]` is skipped locally and must pass in CI.

## What changed (and why)
- `pipeline/script/validate.py`: `_visual_problems` now routes by `script.template` (PAINTED_TEMPLATES or the diagram templates). Painted: image prompt rules, cap per script, scene 1 needs one when any scene has one; camera and motion choices; overlay shape and value format per kind (counter, timer, percent); overlay cap. Diagram: diagram kind, items always together, item count per kind from DIAGRAM_ITEMS, value format per kind, steps all-empty-or-all-set, DIAGRAM_TEXT_MAX_CHARS total. Any other key (set, pose, items in a painted script, ...) is "not an allowed visual key". Old `_item_problems` and `_PLAIN_NUMBER` replaced; `_item_text_problems` reused for overlays.
- `queue/approved/sample-65s.json`: `template` "story"; set, pose and items dropped; chained prompts from p3c-motion-spike table (A) on scenes 1, 2, 3, 5, 6, 7 (scene 4 keeps scene 3's painting), top-zone wording, camera and motion per the table; overlays counter "3,219" on scene 2 and percent "95%" on scene 7. Narration unchanged.

## Decisions made
- Used the "top" zone prompts (not "2 mid") for the overlay scenes 2 and 7, matching G2b's answer O1 "top zone" recorded in p3c-replan-animation.md.
- Review round 1: the diagram kind is normalised once in `_diagram_problems` (unknown or non-string kind becomes None), so a list or dict `diagram` gives a named "diagram" problem instead of a TypeError.
- Checked origin/ledger: it holds only `data/published/.gitkeep`, no record for sample-65s, so migrating is safe.
- Counter overlay "3,219" (not "3219") to match the narration's number format.

## Tried and abandoned
none (a bash python heredoc to rewrite the JSON was refused by the sandbox; edited with the Edit tool instead).

## Known risks
- Count of images on sample is 6 (inside IMAGES_PER_VIDEO 4 to 8).
- Other code reading `visual.data` set/pose/items (router, compose, writer) is owned by other tasks; full suite is green here.

- For the QA lead: the locked tests have no regression case for a list-valued or dict-valued `diagram` (for example `{"diagram": ["counter"], "items": [...]}`), which crashed before the round 1 fix. Suggested: add it to `test_bad_diagram_named_by_scene_and_field` with field "diagram". Verified by hand only.

## Next step
Later p3c tasks (router, writer) consume these keys.

## Docs
none (validate.py docstring updated in the same change).

## Evidence
- `ruff check .` clean, `mypy --strict pipeline/` clean.
- `pytest` (tests package preloaded as sys.modules['tests']): 2036 passed, 238 skipped (heavy). tests/script: 944 passed, 135 skipped, including test_validate_visuals.py and test_validate_diagram.py in full.
