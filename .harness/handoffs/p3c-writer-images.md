# p3c-writer-images

## Goal
The script writer asks for per-scene visual data in the same Gemini call: image prompts, camera, motion and an overlay for story and map scripts; diagram kind and items for chart and steps scripts.

## Status
done (no heavy tests involved).

## What changed (and why)
`pipeline/script/generate.py` only. Scene schema gains flat fields (`diagram`, `items`, `image`, `camera`, `motion`, `overlay_kind`, `overlay_label`, `overlay_value`), no anyOf. New `_VISUAL_RULES` prompt constant. New helpers turn the flat fields into `visual.data` and drop anything validate would reject (no GenerateError, no extra call). Caps: images past IMAGES_PER_VIDEO[1], overlays past VISUAL_DATA_SCENES_MAX, diagram text past DIAGRAM_TEXT_MAX_CHARS. Scene 1 takes the first prompt given when it has none. rewrite_line is untouched and keeps the visual.

## Decisions made
- Reuse validate's private helpers (`_text_problem`, `_overlay_problems`, `_item_problems`) so the rules live in one place (DRY), at the cost of importing underscore names across the package.
- Scene 1 fill moves the first prompt from its later scene rather than copying it, so no picture is generated twice.
- A diagram that would exceed the text cap is dropped, later smaller ones may still fit.

## Tried and abandoned
none

## Known risks
- Fewer than IMAGES_PER_VIDEO[0] prompts is accepted here; the batch must flag it (per task notes).
- Prompt wording is long; Gemini may ignore parts, which the code fallbacks absorb.

## Next step
Gate 2 review, then the batch task for the minimum-image flag.

## Docs
none (module docstring in generate.py lists the older schema shape; left unchanged, outside no allowed doc).

## Evidence
`pytest tests/script`: 806 passed, 273 skipped (skips are other heavy/unrelated tests); the two task test files: 57 passed. `ruff check .` clean, `mypy --strict pipeline/` clean.
