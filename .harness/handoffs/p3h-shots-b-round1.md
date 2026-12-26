# Handoff: p3h-shots-b, review round 1 (Architect)

## Goal
Rule on the five Gate 2 findings for `pipeline/visuals/shots/moving.py` and lock a regression test for each.

## Status
Done. The implementer applies the rulings on `task/p3h-shots-b` next.

## What changed (and why)
- `tests/visuals/shots/test_moving.py`: 8 new tests (24 cases) on visible behaviour, blob sprites only.
- `.harness/tasks/phase3h/11_shots_b.yaml`: the rulings, under "Gate 2 round 1", with docstring wording.
- `pipeline/constants.py`: comment of `SHOT_XRAY_INNER_SHARE` only (width and height, xray and crack). No value
  changed.
- The branch starts at `architect/p3h-shots-b-test` (PR #409) and merges `origin/main`, for PR #408's
  constants and to avoid a conflict in the task YAML.

## Decisions made
1. xray inner: fits `SHOT_XRAY_INNER_SHARE` of the shell's width and of its height.
2. Crack inner: centred on the opened gap's midpoint.
3. Crack size: the whole opened crack fits `SHOT_SUBJECT_BOX` before the push.
4. Crack inner size as in 1; until the crack opens only the whole sprite is drawn, with no inner.
5. Timeline: the page turns about the date's line; a date is one line, shrunk to fit the page.

## Tried and abandoned
- Capping the inner at the full outer height: a round shell narrows toward its ends, and the crack sits off
  centre, so a tall inner still pokes out.
- Moving the date with `\move` while the page turns about its middle: `ass_kit.text_event` writes `\pos` first,
  so the `\move` would be ignored. Turning about the date's line needs neither.
- Wrapping long dates: a 24 character date without spaces cannot wrap.

## Known risks
- The share rule hides the inner behind convex outer shapes. A real sprite with holes or a deep notch in its
  middle can still show it early: check in visual QA.
- A very flat shell with a tall inner gives a small inner (share of the flat height).
- A 24 character date shrinks a lot (all capitals to about 35 px). Typical dates stay large.
- A strongly slanted crack makes the subject smaller, since the opened width has to fit the box.

## Next step
Merge this branch, rebase `task/p3h-shots-b` onto main, apply the rulings, then Gate 2 round 2 with visual QA.

## Docs
- none (`SHOT_XRAY_INNER_SHARE` is not described in spec.md or architecture.md).

## Evidence
- `LOOM_TASK=p3h-shots-b pytest tests/visuals/shots/test_moving.py` on the task branch's `moving.py`: 21 failed,
  15 passed, every failure on its assertion. The 15 are the 12 older cases and 3 guards: xray with a tall
  shell and a wide inner, the date "1998", and the full size of a short date.
- The same command with an uncommitted scratch fix of the rulings: 36 passed. The scratch was removed, and
  `moving.py` on this branch is still main's stub, so these tests skip here until the task runs.
