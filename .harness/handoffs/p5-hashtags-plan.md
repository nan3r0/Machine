# p5-hashtags plan (Architect, 2026-12-07)

## Goal
Owner decision 2026-12-07: the first live video shows visible hashtags. The uploaded YouTube
description ends with one hashtag line, `#Shorts` plus hashtags made from the first script tags,
and the approval PR body shows the same line per script so the owner can paste it on TikTok later.

## Status
Planned. Contracts and locked tests committed on `plan/p5-hashtags` (not pushed). One implementer
task: `.harness/tasks/phase5/00_hashtags.yaml` (id `p5-hashtags`).

## What changed (and why)
- `pipeline/constants.py`: `HASHTAG_FIXED = "#Shorts"`, `HASHTAGS_FROM_TAGS = 3`.
- New locked tests, failing until the task is done (conftest skips them until then):
  `tests/script/test_hashtags.py` (the builder), `tests/publish/test_youtube_hashtags.py` (exact
  description, acceptance), `tests/script/test_batch_hashtags.py` (PR body line).
- `tests/publish/test_youtube.py` and `test_youtube_placement.py`: the description is now checked by
  prefix (script description, separator, credit line); the full value is pinned once, in
  `test_youtube_hashtags.py`. Both pass before and after the task.
- Capped PR-body tests resized from 7 scripts to `SCRIPTS_PER_BATCH` (4): `tests/script/test_batch.py`,
  `test_batch_hook.py`, `test_batch_visuals.py`, `test_batch_diagram.py`, `test_statement_check.py`.
  See decision 5.
- `workflow.md`: status row for p5-hashtags in the Phase 4 status table.
- `.harness/locks.yaml`: no edit needed; `tests/**` and `pipeline/constants.py` are already locked.

## Decisions made
1. **Publish time, not script time.** The line is built in `youtube.py` when the description is
   sent. The committed script, its validation and the scripts already approved stay unchanged;
   tags are already validated, so nothing new reaches the published-field rules unchecked. The PR
   body shows the derived line read-only, so the owner still approves exactly what goes out.
2. **Shared builder in `pipeline/script/hashtags.py`** (`hashtag_line(tags) -> str`), not in the
   upload code, so a later TikTok publisher reuses it (owner, 2026-12-07). It sits in the script
   layer because both `pipeline/script/batch.py` and `pipeline/publish/youtube.py` use it, and
   publish already imports from script, never the reverse.
3. **Hashtag rule.** A word is a run of Unicode letters, marks and numbers (categories L, M, N);
   everything else (spaces, punctuation, symbols, emoji, underscore) separates words and is dropped.
   Each word's first character is upper-cased, the rest kept: "ocean mysteries" gives
   `#OceanMysteries`, "NASA" stays `#NASA`, "iPhone" gives `#IPhone` (accepted). Marks are kept so
   decomposed accents and scripts such as Devanagari survive.
4. **Count and duplicates.** Tags are walked in order until 3 hashtags are made; a tag that gives
   no word, or a hashtag already in the line under casefold (`#Shorts` included), is skipped and the
   next tag is used. So the line holds 1 to 4 hashtags. Layout: description, `\n\n`, credit line
   (O3), `\n\n`, hashtag line (reusing `YOUTUBE_CREDIT_SEPARATOR`).
5. **Capped PR-body tests sized to SCRIPTS_PER_BATCH.** With the line, 7 capped scripts give a body
   of 60282 to 60625 characters, over `PR_BODY_MAX_CHARS` (60000). A run writes at most
   `SCRIPTS_PER_BATCH` scripts, 4 since p4e-batch-split (2026-12-04), so the 7-script worst case no
   longer exists; PRD R13.1 only asks that the body stay under the cap. This relaxes a guard of done
   tasks, so the owner should see it in the contracts PR. `PR_BODY_MAX_CHARS` is unchanged. If the
   batch size goes back up, these tests catch it.
6. **Limits checked.** Description: 1000 characters at 4 bytes each, credit tail and the longest
   hashtag line (7 + 3 * 122 bytes) stay under `YOUTUBE_DESCRIPTION_MAX_BYTES` (5000); a test pins
   the arithmetic and one uploads the worst case. The line holds only `#`, spaces and letters, marks
   and numbers of tags that passed `validate.problems`, so no URL, `<`, `>` or control character;
   a test runs the sent description back through `validate.problems`.
7. **YouTube's hashtag rules** (Help answer 6390658, read 2026-12-07): all hashtags are ignored
   only above **60** per video, not 15 as briefed; and YouTube shows "up to three hashtags that are
   considered most engaging" by the title, not necessarily the first three. Four is safe either
   way. Spaces are not allowed inside a hashtag, which the rule above handles.

## Tried and abandoned
- Importing `pipeline.script.hashtags` at module top in the test: an ImportError at collection
  breaks the whole suite on main before conftest can skip the file. The test imports per call.
- A scratch implementation (deleted, not committed) confirmed every expected string is reachable
  and found the 7-script PR body overflow behind decision 5.

## Known risks
- The writer may put its own hashtags in the description (the test fixture does). Those come first,
  so YouTube may show them by the title instead of ours. A 1000-character description could in
  theory hold more than 60 hashtags and void all of them; not guarded (no such script seen).
- `#Shorts` is YouTube wording; a TikTok publisher may want to drop it. Not built (YAGNI).
- `tests/test_render_constants_visuals.py::test_seven_scripts_at_every_cap_fit_the_pr_body` is
  still sized for 7 scripts and does not count the hashtag line; it passes and is stricter than
  needed, left alone.
- Scripts already in `queue/approved/` get the line at upload with no re-approval; their tags were
  approved, the line is derived from them.

## Next step
Owner reviews and merges the contracts commit (`plan/p5-hashtags`) right before the
implementation, then the orchestrator launches the implementer with `LOOM_TASK=p5-hashtags`.
Security review runs alongside Gate 2 (youtube.py and batch.py).

## Docs
At close-out (outside the implementer's paths):
- PRD.md R15.2: description plus the credit line (O3) plus the hashtag line (owner, 2026-12-07).
- PRD.md R13.1 and spec.md section on the PR body: the fenced block also shows the hashtag line.
- spec.md published-fields row: the sent description adds the derived hashtag line after the
  credit line.
- docs/threat-model.md P1-3: note the derived hashtag line (letters, marks, numbers, `#` only).
- CLAUDE.md Status: p5-hashtags planned or done.

## Evidence
- `ruff check tests/ pipeline/`: all checks passed.
- No LOOM_TASK: `pytest -q tests .harness/tests` 2411 passed, 167 skipped; `python tests/docs_check.py`
  passed.
- `LOOM_TASK=p5-hashtags pytest -q tests/script tests/publish`: 26 failed, 1366 passed. Failures are
  only the three new files: ImportError for `pipeline.script.hashtags`, a description without the
  hashtag line, a PR body without the `Hashtags:` line.
- `mypy --strict` on the new tests reports the missing module only (CI runs mypy on `pipeline/`).
