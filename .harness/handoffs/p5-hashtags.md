# p5-hashtags handoff

## Goal
Visible hashtag line (`#Shorts` plus up to 3 from tags) at the end of the YouTube description and in the approval PR body.

## Status
Done locally (branch `task/p5-hashtags`, not pushed). Security review runs alongside Gate 2 (youtube.py, batch.py).

## What changed (and why)
- `pipeline/script/hashtags.py` (new): `hashtag_line(tags)`, shared so a TikTok publisher can reuse it. Rule in its docstring.
- `pipeline/publish/youtube.py`: sent description is description + separator + credit line + separator + hashtag line; `upload` docstring step 2 updated.
- `pipeline/script/batch.py`: `Hashtags: ...` last line of the fenced published block; `pr_body` docstring updated.

## Decisions made
Followed the plan and task YAML as written. Line is built at publish time; the script is not modified.

## Tried and abandoned
none

## Known risks
As in the plan: writer hashtags in the description come first; scripts already in `queue/approved/` get the line at upload without re-approval.

## Next step
Gate 2 plus security review, then close-out docs.

## Docs
Outside my paths, apply at close-out:
- PRD.md R15.2: description plus credit line (O3) plus hashtag line.
- PRD.md R13.1 and spec.md PR body section: fenced block also shows the hashtag line.
- spec.md published-fields row: sent description adds the derived hashtag line after the credit line.
- docs/threat-model.md P1-3: derived hashtag line (letters, marks, numbers, `#` only).
- CLAUDE.md Status: p5-hashtags done.

## Evidence
- `ruff check` on the three files: clean (after wrapping one docstring line).
- `mypy --strict pipeline/`: no issues in 35 files.
- The three new test files: 28 passed.
- `LOOM_TASK=p5-hashtags pytest tests/script tests/publish`: 1392 passed.
- `python tests/docs_check.py`: passed.
