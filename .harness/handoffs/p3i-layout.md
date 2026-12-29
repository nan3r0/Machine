# Handoff: p3i-layout (Phase 3i, wave 6)

## Goal
`layout` in `pipeline/visuals/board/layout.py`: a board plan, its word timings and the traced drawings become
a built `Scene` (stations, sets, things with cues, camera keys, `shows`).

## Status
done, awaiting Gate 2. `tests/visuals/board/test_layout.py`: 29 passed (2.3 s). `checks.problems` is still a
stub (p3i-checks runs beside this task), so no scene was run through the checks.

## What changed
- `layout.py` only (plus this handoff). A private `_Layout` class builds the scene in four steps:
  1. Grid: stations in two rows (first ceil(n / 2) beats left to right, the rest right to left), sets of
     neighbouring beats with the same scenery (at most BOARD_SET_STATIONS_MAX columns; with an odd count the
     first lower set takes the empty corner column and counts it), and the paper (the rectangle of all sets,
     the one rule the camera keeps its screen inside).
  2. Things: one `_Spec` a plan thing, placed in a slot of its station's free box (things stacked from y 650,
     or 860 in the lower row, a figure standing on the set's ground and sized from the room above it). A
     count with a subject is `props.copies` of a cell whose rings are thinned with `trace.thin` at a rising
     tolerance; a count over SHOT_MANY_MAX or with no subject is `props.numeral`. The count's number is read
     back from its words (`validate.number_words` of every n up to 20,000, cached).
  3. Timeline (`_run`): for each beat the camera frame is the least zoom (never under 1) at which the beat's
     targets fit seen(view) and screen(view) stays on the paper, as a range of view points. The camera
     arrives at the point of that range nearest to the previous beat's range and drifts (zoom x 1.03) to
     the point nearest to the next one, so travel is short. Travel time is the least smoothstep that keeps
     both step limits (checked frame by frame at 97% of them). A beat whose things equal ones already
     drawn in one earlier station is a revisit when the camera can get there before the critic's frame.
     Spoken things are cued on their word; the others from the camera's arrival, in order.
  4. Name: for each printable set in order, `_run` is tried with the name added (its surface's boxes join the
     leading beat's targets, zoom at least BOARD_NAME_MIN_PX / letter size) and kept when the hold is at least
     BOARD_NAME_HOLD_S + 0.15 s; at most BOARD_NAME_MAX_SURFACES.
- A lone place zooms on its focus after its reveal as far as the step limits allow before the critic's frame
  (`_zoom_in`); before that the globe is framed whole at the largest zoom that keeps it in view.
- antikythera: 31 camera keys, built in 0.4 s; the name is on the sets of beats 2 and 3; beats 4 and 7 revisit
  beat 1's rock lump; the largest zoom is 1.6.

## Decisions made
- Drawing numbers (slot padding, drift, step margin, figure share) are module-level in `layout.py` because
  `paths_allowed` excludes `constants.py`, as in `figure.py` and `kit.py`. The Architect may move them.
- A beat no frame can hold (targets larger than the picture area at zoom 1) is framed on the middle of its
  boxes and left for the checks to name; a name that cannot be framed is dropped instead.
- The figure's camera target is a generous box (its height times a reach per action), not its drawn box,
  because its pose changes every frame.
- Things in a beat are stacked vertically in the free box (it is 454 x 826 px, too narrow for a row).

## Tried and abandoned
none. The nearest-point travel between view ranges was the design from the start, chosen after working out
that a fixed view per beat leaves tiny's beat 0 to 1 glide about 0.1 s too long for the count's cue.

## Known risks
- Not run through `checks.problems` (stub) or rendered. The paper, stays, stray, count, figure, name and
  reveal rules are held only as far as `test_layout.py` pins them. Run the checks on antikythera and tiny once
  p3i-checks merges, and on a real-voice timing (Gemini, not the dry 0.42 s a word).
- A spoken thing whose word comes before the camera can arrive (a glide longer than the time left in the
  beat before) is cued on its word anyway and drawn partly off screen; the checks would report it. The
  tightest in antikythera are beats 1 and 3, whose first thing is cued 0.09 and 0.07 s after the camera
  arrives; tiny has 0.76 s.
- The zoom-after-reveal of a lone place has no locked test (the test's Greece is the beat's last word, so
  there is no window). I ran a scratch script with the place spoken first: focus 45 px at judged_at, step
  0.143 and zoom step 1.026 against the limits 0.15 and 1.08. The Architect may add a test like it.
- The figure's reach box was set by eye (1.0 height for walk and carry, 0.9 swim, 0.6 otherwise). The tests
  pass for antikythera and tiny; a sit with a stool or a wide react may need more.
- Lower-row beats with a figure need zoom about 1.5 because the paper ends under row 1; a beat with a figure
  and two more things in the lower row has little room (slots shrink).

## Next step
Gate 2, then p3i-checks (if not merged) and p3i-render, which builds the scene in each worker and draws it.

## Docs
- spec.md, architecture.md, docs/DESIGN.md, lessons.md: none (nothing in them is made false by this diff).
- `layout.py`'s docstring is the contract and is unchanged. It says "a longer run starts a new set" and the
  corner column counts toward the 3-column limit; the code does both.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_layout.py -q`: 29 passed.
- `pytest tests/visuals/board -q`: 361 passed, 47 skipped. `pytest -q -m "not heavy"`: 2767 passed, 431
  skipped, 25 deselected.
- `ruff check pipeline tests`: clean. `mypy --strict pipeline/`: clean. `python tests/docs_check.py`: passed.
