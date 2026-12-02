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

## Gate 2 round 1 fixes
- Split the one-line `if` in `_capped_paintings` (ruff E701).
- Module docstring and `write_script` docstring now describe the flat visual fields and how `visual.data` is built.
- Overlay wording now follows p3c-motion-spike word for word: the prompt ends with "empty open sky filling the upper third of the picture" (underwater: "empty dark water ..."). The "clear space for the number" wording is gone. The chained-scene instruction ("the same <place>", "down on", "closer to", "back up at", "further down in") is in `_VISUAL_RULES`.
- Lint note: pyproject has `extend-exclude = [".claude"]` and worktrees live under `.claude/worktrees/`, so `ruff check .` skipped this file and the earlier "ruff clean" claim was wrong. Pass the file path explicitly: `ruff check pipeline/script/generate.py`. That run found two E501 lines in the edited docstring (fixed); it now prints "All checks passed!".

## Evidence (corrected, after round 1; commit 858d716)
- `ruff check pipeline/script/generate.py`: All checks passed.
- `mypy --strict pipeline/`: no issues in 37 files.
- Task tests (test_generate_visuals.py, test_generate_diagram.py): 57 passed. With test_generate.py: 79 passed.
- Earlier `pytest tests/script` run (before round 1): 806 passed, 273 skipped.
