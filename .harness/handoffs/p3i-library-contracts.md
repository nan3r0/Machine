# Handoff: p3i-library-contracts (Architect, Phase 3i wave 2)

## Goal
Contracts, constants and locked tests of the drawing library (figure, props, globe, scenery), so
p3i-figure, p3i-props, p3i-globe and p3i-scenery can be built in parallel.

## Status
done. The contracts, constants and four locked test files are committed. A throwaway port, never
committed, passes every library test file. Without it the library tests fail on NotImplementedError
only. ruff, `mypy --strict`, the full suite and the harness tests are green. Gate 2 asked for changes
(`.harness/reviews/library-gate2.json`); both blocking findings and five of the non-blocking ones are
fixed (third session, below), ready for a second Gate 2.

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
- After the port (second session):
  - `kit.overlap` lets boxes touch within 1e-6. Copies packed edge to edge met with float error, and
    the strict test read that as an overlap.
  - `test_globe.py` measures the wobble's reach radially: SHAKE is 3 x sqrt(2) sigmas, because the
    wobble clips per axis.
  - `test_globe.py` adds `test_any_radius_keeps_the_point_budget` at r 60 and 1500, on Pskov, and
    `test_the_smallest_place_is_still_coloured` on Delhi.
  - `globe.py`: the docstring says to draw only front rings and to thin coasts to a point about every
    r / 110 px. The place's own rings are thinned to r / 330 px at most, and a ring that thinning would
    leave under 3 points stays whole. `12_globe.yaml` records the port's numbers.
  - `10_figure.yaml` notes the port's figure findings.
- After Gate 2 (third session):
  - Blocking, scenery: `test_the_name_stands_on_a_surface_of_the_set` (was `..._on_a_big_surface`)
    finds the fill under the name in the same set drawn without `print_name`, unchanged, and checks
    that nothing in that set is filled over it or has a line entering the lettering's box. A sign
    added only to carry the name now fails: the old port's name panel did, and a port with the
    surface always drawn passes. The scenery docstring says the surface is part of the set.
  - Blocking, globe: `test_every_mark_is_the_sea_the_land_the_place_or_the_rim`. From `done` the
    globe faces the place's lon and lat, so the test projects world.json itself: the sea fill lies on
    the rim, every accent point within r / 330 + 1 px of the place's rings, and every other point off
    the rim within r / 110 + 1 px of a land or place ring, along segments too (`kit.dense`,
    `kit.near`). The globe docstring now says coasts and fills are never wobbled. An ink cross and a
    red pin at the centre each fail on all three places; at the wobble tolerance the cross passed on
    Greece's dense coast, hence the thinning-step tolerances.
  - Non-blocking, taken: the upper arm stays `head_r` off the head's centre (figure docstring and
    test); the calendar's strokes from the first date's top down lie in the dates' boxes (the rings
    may hang over the page above); copies are at least half the scale of the tightest grid; globe and
    copies are tested for the same marks from the same arguments; the `ik` docstring says
    "clockwise" for bend +1.
  - `kit.enters` uses the new `kit.dense`.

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
- The port in `out/` (the first session's plan): the lock hook allows only `paths_allowed`, so it went
  in `.harness/port/`, which is untracked. It holds `port_figure.py`, `port_props.py`, `port_globe.py`,
  `port_scenery.py` and `test_sweep.py`. Delete the folder by hand; nothing there is to be committed.
- Coasts thinned to 2 px at r 330: Greece came to 13,163 points, over BOARD_POINTS_MAX. At 3 px the worst
  of 491 places was Pskov with 10,819. At r 600 with a fixed 3 px step it was 14,306, which is why the
  step now scales with r.
- Third session: the globe test at the wobble tolerance (about 9.3 px) let an ink cross through on
  Greece, whose islands put a coast near every point. Coasts and fills are unwobbled, so the tolerance
  is now the thinning step plus 1 px. The calendar stroke check over the whole page under the band
  failed on the port's rings, which hang 0.04 of the page below the band; it now starts at the first
  date's top.

## Known risks
- What the port proves, and what it leaves open:
  - Figure: the hand and face rule and a move in every second hold for all eight actions with the
    spike's arm lengths. The back arm bends away from the head (`ik` bend -1) when it reaches up or back.
    A sway of 40 figure units with a period of 1.6 s is enough. The react hop needs about 70 units: 40
    was too small.
  - Calendar: the widest BC, AD and plain labels fit BOARD_CAL_TEXT_MIN with a 0.2 band, 0.06 margins
    and two rows.
  - Scenery: the tests were met by a generic set (backdrop, moving wave line, ground, a rock per
    station beside its free box, and in every printable set a wall the name can go on). The point
    budget of a set drawn to the spike's seabed detail over three stations is not measured. The
    p3i-scenery implementer cannot change BOARD_POINTS_MAX, so a set that cannot fit has to ask by
    CONTRACT_CHANGE.md.
  - Globe: no world.json place loses its accent at r 330. The smallest, Delhi, is about 2 px wide there,
    so the camera (p3i-layout) must zoom far to frame it.
- `BOARD_PALETTE` is closed. A set that needs another colour (ice, street, room, sky) has to ask by
  CONTRACT_CHANGE.md.
- `test_props.py` reads `SHOT_YEAR_RANGE`, `TOON_YEAR_RANGE` and `SHOT_MANY_MAX`. p3i-scene-contracts
  must keep or rename these when it clears the SHOT_* and TOON_* constants.
- Gate 2 notes left open: the scenery point budget at the spike's detail is still unmeasured (above),
  and the library stubs are not in `locks.yaml`, so their contract docstrings can be edited by the
  implementers. Gate 2 of each library task should diff the docstrings against this commit.
- The globe test reads `toon.globe._rings` and `_land`, so a change to toon/globe.py's ring loaders
  must keep them.

## Next step
Close-out by the orchestrator: a second Gate 2 review, PR, merge. Then p3i-figure, p3i-props,
p3i-globe and p3i-scenery can start in parallel. Delete the untracked `.harness/port/` folder (the
wall scenery port and the two globe mutations) and the ignored `out/library-port/` (the first port).

## Docs
For the close-out:
- spec.md and architecture.md: add the board library modules and the new BOARD_* constants.
- docs/DESIGN.md: `BOARD_PALETTE` named under "Canvas and colour" (done in this task).
- workflow.md: criterion map rows for the four test files.
- PRD.md R25.7: reword to the 2026-12-27 channel name rule (already noted in p3i-plan).
- lessons.md: a task session cannot write `out/` or the job scratch folder (the lock hook allows only
  `paths_allowed`). An Architect's throwaway port goes in an untracked folder under `.harness/`, loaded
  with `-o "pythonpath=. <folder>" -p <module>`. Third session: the global Python has a stray
  `site-packages/tests` package that shadows the repo's `tests` namespace, so every test importing
  `tests.*` fails to collect there. Run pytest from the worktree's `.venv`, and load a port with
  `PYTHONPATH="<folder>;<folder>"` (the `-o pythonpath` form did not take two paths).

## Evidence
- `pytest tests/visuals/board/test_types.py`: 10 passed.
- `pytest --noconftest` on the four library test files: 2 passed (the closed-list tests). All other
  failures are NotImplementedError in the stubs.
- `ruff check` on the board package, its tests and constants: clean. `mypy --strict` on the board
  package and constants: clean.
- With the port (`pytest --noconftest -o "pythonpath=. .harness/port" -p port_<module>`): figure 109
  passed, props 28 passed, globe 27 passed, scenery 81 passed. The sweep of every world.json place
  passed: worst Pskov at 10,833 points, none without its accent.
- Without it, after the test changes: only the two closed-list tests pass. Every other failure is
  NotImplementedError.
- `ruff check .` is clean except a long line in the untracked `.harness/port/test_sweep.py`.
  `mypy --strict pipeline/`: clean. `tests/docs_check.py` was not run, because this session may not run
  Python scripts; CI runs it.
- Full suite: 2562 passed, 589 skipped. `pytest .harness/tests`: 90 passed.
- Third session, from `.venv`:
  - With the ports (`PYTHONPATH="out/library-port;.harness/port" pytest --noconftest -p port_figure
    -p port_props -p port_globe -p port_scenery_wall tests/visuals/board/`): 333 passed.
  - The old scenery port (a name panel only with `print_name`): 6 failed, all in the name test.
  - `-p bad_cross` and `-p bad_pin` on the new globe test: 3 of 3 failed each.
  - Without a port: 2 passed (the closed lists), 247 failed on NotImplementedError.
  - `ruff check pipeline tests`: clean. `mypy --strict pipeline/`: clean.
  - Full suite: 2562 passed, 594 skipped. `pytest .harness/tests`: 90 passed. `tests/docs_check.py`
    not run (no Python scripts this session); CI runs it.
