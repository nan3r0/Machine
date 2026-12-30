# Handoff: p3i-look-captions (Phase 3i, wave 10)

## Goal
Board captions break at sentence ends, and `board.render` saves one critic frame a beat for visual QA (fix 6 in
`p3i-look-contracts.md`).

## Status
done, awaiting Gate 2 and CI (the heavy `test_acceptance` runs in CI only). No CONTRACT_CHANGE.md. Committed on the
branch, not pushed.
`test_build_of_tiny_passes_the_real_layout_and_checks` passes against the real layout and the new empty, set and
place rules, so none of them needs a contract change.

## What changed (and why)
- `pipeline/render/captions_ass.py`: `_build` takes a `cut_lines` function that gives each word the index of the
  first word of its line. `_fixed_lines` is the old grouping (`build_ass` and `build_toon_ass` unchanged).
  `_sentence_lines` also cuts after a word that ends in ".", "?" or "!" once closing quotes and brackets are
  stripped (`_ends_sentence`, `_CLOSERS`). `build_board_ass` uses it. Times, style and wrapping are shared.
- `pipeline/visuals/board/__init__.py`: `render` keeps the scene `build` returns, and after the .ass files writes
  `critic_frames(scene, captions.ass)` as `out_dir/critic/beat-NN.jpg`. Nothing is written when `build` raises.

## Decisions made
- One shared `_build` with a grouping function, not a second copy of the dialogue loop (DRY).
- The critic folder is created with `mkdir(exist_ok=True)` inside `render`, so a render into a fresh `out_dir` works.

## Tried and abandoned
none

## Known risks
- An abbreviation ("Dr.", "B.C.") ends a line too; known limit, in the `build_board_ass` docstring.
- `render.yml` uploads `out/render/`, so `critic/` is picked up by the next visual QA run without a workflow change.

## Next step
Gate 2 review, then CI (heavy `test_acceptance`).

## Docs
- docs/DESIGN.md "Caption": none needed, the docstring contract already states the sentence rule.
- architecture.md: none.
- CLAUDE.md Status: at close-out (captions break at sentence ends; the render saves critic frames).

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_render.py tests/render -m "not heavy"`: 159 passed,
  27 skipped, 9 deselected. `test_render.py` alone: 18 passed (heavy deselected).
- `ruff check pipeline tests/visuals/board`: clean. `mypy --strict` on the two changed files: clean.
- Plain `python -m pytest` fails to import `tests.media` here because a `tests` package in site-packages shadows
  the repo's; use the repo `.venv`.
