# Handoff: p3i-library-contracts (Architect, Phase 3i wave 2)

## Goal
Contracts, constants and locked tests of the drawing library (figure, props, globe, scenery), so
p3i-figure, p3i-props, p3i-globe and p3i-scenery can be built in parallel.

## Status
partial. The contracts, constants and four locked test files are written and committed, and ruff and
`mypy --strict` are clean. With `--noconftest`, every library test fails on NotImplementedError only.
Not done yet: proving that the tests can be met by a throwaway port. Context passed the rotation mark
before that could start.

## What changed
- `pipeline/visuals/board/types.py` (locked): `Box`, `Lettering`, `Drawn`, `reveal` (the pen's clock, a
  port of `shot_time`) and `done_at`. The shared parts are real code, not stubs, because each implementer
  may edit only their own module.
- `pipeline/constants.py`: `BOARD_REVEAL_S`, `BOARD_POINTS_MAX`, `BOARD_PALETTE`, `BOARD_MOVE_SHARE`,
  `BOARD_WALK_SPAN`, `BOARD_WALK_SPEED`, `BOARD_CAL_ASPECT`, `BOARD_CAL_TEXT_MIN`, `BOARD_FREE_SHARE`,
  `BOARD_SET_DEPTHS`, `BOARD_SET_COLOURS`. The channel name comment now states the 2026-12-27 rule.
- `board/figure.py`: `ik` and `rot` ported from git 6a1d63d (real code), plus the `Actor` and `Pose`
  types, `JOINTS`, and stubs for `joints` and `figure`.
- `board/props.py`: stubs for `calendar`, `copies` and `numeral`.
- `board/globe.py`: a stub for `globe`.
- `board/scenery/__init__.py`: `SETS`, `PRINTABLE`, the `Scenery` type and a stub for `scenery`.
- `tests/visuals/board/`: `kit.py` (shared helpers), `test_types.py` (no task lists it, so it always runs:
  the clock, `ik`, `rot`), and `test_figure.py`, `test_props.py`, `test_globe.py`, `test_scenery.py`,
  each with `test_acceptance`.
- `11_props.yaml` now covers `numeral`. `12_globe.yaml` now covers the fixed radius, sea fill, approved
  imports and point budget.

## Decisions made
- Every library function takes world position and size, plus `t` from the cue and the beat's `length`.
  It returns marks with their box, `done` and letterings. Placement is not left to `ink.place`, because
  that function cannot mirror a figure.
- `done` is at most min(BOARD_REVEAL_S, CRITIC_FRAME_AT x length). Nothing is drawn at t <= 0. `t` may
  run past `length`, since drawings stay. The reveal clock drives drawing-on only; motion runs on plain `t`.
- A line being drawn only grows: points from an earlier t start the path at a later one (wobble first,
  cut second). Tested on the calendar and the numeral.
- The figure:
  - `joints` takes no outfit, so every outfit has the same proportions; tested by equality.
  - Hands and forearms keep clear of the head's centre by `head_r + hand_r`.
  - Some joint moves at least BOARD_MOVE_SHARE x height in every second, also after the beat.
  - `facing` -1 mirrors about `x`.
  - A walk or carry crosses BOARD_WALK_SPAN heights, then acts on the spot, so its box stays bounded.
  - A sit rests on a stool drawn with the figure.
  - The figure enters drawn on by the pen (`draw_on`, kind "body"), with fills from BOARD_TINT_SHARE.
- Channel name: only scenery prints it, behind a `print_name` flag (layout decides the at most two
  places). It must sit on a filled surface of the set, outside every free box, with no later fill over it.
  The figure, calendar and globe have no letterings for it.
- The calendar takes `timeline_years` labels, one or two, one row each. Tests cover the widest label of
  each form (BC, AD, plain) over the whole year range.
- Copies refuse more than SHOT_MANY_MAX, or more than BOARD_POINTS_MAX points in total. `numeral` letters
  such a count in the accent.
- The globe has a fixed radius (the camera zooms). `focus` is the place's box. A sea is filled by its
  own rings; `ocean_cap` only aims the turn.
- Scenery takes `stations` and `seed`, and returns `depths` from back to front, one `free` box per
  station, and `ground`.
- `BOARD_PALETTE` is the one muted palette. Every mark's colour is in it, BOARD_INK, or BOARD_ACCENT
  where allowed. The figure and scenery never use the accent.

## Tried and abandoned
none

## Known risks
- The tests have not been run against an implementation. The ones most likely to be impossible or too
  tight:
  - hands versus face, and joints moving in every second, for all eight actions
  - the figure's draw-on ratios
  - the calendar's BOARD_CAL_TEXT_MIN for the widest BC label (about 0.13 of the page height
    available on one row, from a hand estimate)
  - the globe's point budget over all front-facing land
- `BOARD_PALETTE` is closed. A set that needs another colour (ice, street, room, sky) has to ask by
  CONTRACT_CHANGE.md.
- `test_props.py` reads `SHOT_YEAR_RANGE`, `TOON_YEAR_RANGE` and `SHOT_MANY_MAX`. p3i-scene-contracts
  must keep or rename these when it clears the SHOT_* and TOON_* constants.

## Next step
A fresh Architect session continues this task:
1. In `out/` (check that git ignores it), write a throwaway port of the spike as pytest plugins that
   patch the four modules. Run each test file with `--noconftest -p <plugin>`.
2. Start with the figure's hand/face and move tests, then the calendar and copies, then the globe point
   budget.
3. Loosen any test that cannot be met, write down why, and set Status to done.

## Docs
For the close-out:
- spec.md and architecture.md: add the board library modules and the new BOARD_* constants.
- docs/DESIGN.md: name `BOARD_PALETTE` under "Canvas and colour".
- workflow.md: criterion map rows for the four test files.
- PRD.md R25.7: reword to the 2026-12-27 channel name rule (already noted in p3i-plan).

## Evidence
- `pytest tests/visuals/board/test_types.py`: 10 passed.
- `pytest --noconftest` on the four library test files: 2 passed (the closed-list tests). All other
  failures are NotImplementedError in the stubs.
- `ruff check` on the board package, its tests and constants: clean. `mypy --strict` on the board
  package and constants: clean.
- Full suite not run.
