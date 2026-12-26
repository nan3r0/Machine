# Handoff: p3h-director-fix

## Goal
Hook sentences as their own beats, truthful counts and dates in shot plans, a tighter director request with
all problems sent back, and a critic that fails a frame contradicting its beat.

## Status
Built. Locked tests and the full suite pass locally; heavy tests are skipped here, so CI is still to run.
Gate 2 and security review are due.

## What changed (and why)
- `pipeline/script/validate.py`: `beats` splits the hook and the scenes apart. `shot_problems` checks a many
  count against its figure, and a date against the whole date in the beat. Length and text checks run before
  `timeline_years`, so its errors only quote short clean text. `timeline_years` and its helpers are unchanged.
- `pipeline/script/director.py`: the schema enums cast ids and bounds `count`; the prompt lists the places and
  the many, timeline and xray/crack rules; `DirectorError.problems` carries every bad beat and the retry lists
  the latest ones.
- `pipeline/visuals/critic.py`: new `contradicts` question; true fails the beat.

## Decisions made
- The beat is read twice: as written, and with the "and" of "two hundred and five" removed. So "205 BC" and
  "two hundred and five BC" both pass against that wording.
- "point" between two number words counts as a number word, so "three" is not found in "3.5".
- "year" is treated like "years" (a duration), so "two-thousand-year-old" is refused.
- The whole-number test applies only at an edge of the phrase that is a number word, so "July 1976" passes in
  "24 July 1976".
- "B.C." and "B.C.E." in a beat read as BC and BCE.

## Tried and abandoned
none

## Known risks
- The YAML says "and" ends a number, and that is what is built. So a British compound can still be cut:
  "two hundred BC" passes against "two hundred and five BC", and count 35 with number "thirty-five" passes
  against "one hundred and thirty-five gears". Closing it means reading only the "and"-removed form, so that
  "and" after a scale word and before a number under 100 stops ending a number. That changes the rule, so the
  Architect decides.
- "Followed by years" means the very next word: "two thousand long years" is not caught.
- A timeline shot reports only its first bad date, so one retry may fix only one of two.
- Ordinals ("thirty" in "thirty-first") are not treated as part of the number.
- The Interactions API may ignore `minimum` and `maximum`; `parse` still refuses.

## Next step
Gate 2 and security review, push, CI, then direct the four cast scripts again (the old plan has one beat too
few for antikythera-mechanism).

## Docs
- At close-out: task row in workflow.md, id in status.yaml, CLAUDE.md Status.
- Regression tests owed (locked folder, not in my paths): "205 BC" against "two hundred and five BC"; an
  unhashable `kind` (`[]`) is a DirectorError; "July 1976" against "24 July 1976"; "1450" against
  "fourteen fifty BC" is refused; "three" against "3.5" is refused.

## Evidence
- `LOOM_TASK=p3h-director-fix pytest` on test_director_fixes, test_director, test_beats, test_timeline_years
  and test_critic: 153 passed.
- Full suite with `LOOM_TASK` set: 3522 passed, 387 skipped (a later edit to the critic's instruction text
  was checked with test_critic and test_director_fixes: 76 passed).
- `ruff check` on the three files (a worktree `ruff check .` lints nothing) and `mypy --strict pipeline/`
  clean; `tests/docs_check.py` passed.
- Venv of the p3h-look worktree, `PYTHONPATH=.`.
