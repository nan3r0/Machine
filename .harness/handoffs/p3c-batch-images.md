# p3c-batch-images

## Goal
Weekly batch exact-checks overlay and diagram values, flags too few painted prompts, and shows each scene's shot, overlay and diagram in the PR body.

## Status
done (no heavy tests in this task's list; the full local suite passes).

## What changed
`pipeline/script/batch.py` only.
- `_check_visuals` runs after `_check_and_repair` in `run`: no Gemini call, no stop.
  - Overlay label and value go through `exact.unsupported` unchanged against the facts the scene cites. A miss is one Flag for that scene naming the tokens, and the overlay is dropped.
  - Diagram labels and values are checked the same way. A miss drops `diagram` and `items`. Exception: on a steps diagram a value-only miss blanks the values and keeps the labels. All diagram misses of a script make one Flag (scene None).
  - A script in `PAINTED_TEMPLATES` with fewer than `IMAGES_PER_VIDEO[0]` image prompts gets one Flag (scene None) naming that number.
- `_visual_lines` adds a "Shot:" line (camera, motion), an "Overlay:" line and a "Diagram:" line under each scene's narration, every model string as a code span. Image prompts are not shown.
- `_code(text, compact)`: the compact form pads with spaces only when the text touches a backtick. The visual lines use it because the padded form put the capped body at 60,933 chars, over the 60,000 limit. Existing flag and narration output is unchanged.

Round 2 fix (review blocker): `_code` also pads when the flattened text is empty, so a whitespace-only value is a real code span and not a bare two-tick run; `_visual_lines` also skips whitespace-only items. Checked by hand: `_code(" ", True)` and the NBSP case give a closed span. No regression test added: only batch.py is in paths_allowed and the two test files are locked. Suggested test (whitespace-only steps values plus a backtick label with an @name, checked through outside_code) for the next owner of tests.

## Decisions made
- Each overlay or diagram string is checked on its own, not joined, so a value miss can be told apart from a label miss on steps diagrams.
- The visual flags are appended after the narration and spoken-extras flags.

## Tried and abandoned
- Making `_code` compact everywhere: it broke 10 existing tests in test_batch_qa.py that expect the padded form. Compact is now opt-in.
- Labelled "Camera:" and "Motion:" lines: too long for the cap test. Replaced by one "Shot:" line.

## Known risks
- The cap test passes with about 100 chars to spare at most, so a larger visual cap needs a new budget.
- `_check_visuals` indexes `data["overlay"]["label"]` and the diagram items directly. validate.py guarantees their shape, and batch only sees validated scripts.

## Next step
Review and merge.

## Docs
none (the `pr_body` and `_code` docstrings are updated in the code).

## Evidence
- tests/script/test_batch_visuals.py and test_batch_diagram.py: all pass, including both `test_acceptance`.
- Full local suite plus .harness/tests: 1853 passed, 518 skipped (heavy).
- `ruff check .` clean, `mypy --strict pipeline/` clean.
