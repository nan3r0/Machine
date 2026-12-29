# Handoff: p3i-layout (Phase 3i, wave 6)

## Goal
`layout` in `pipeline/visuals/board/layout.py`: a board plan, its word timings and the traced drawings become
a built `Scene` (stations, sets, things with cues, camera keys, `shows`).

## Status
done, awaiting Gate 2. `tests/visuals/board/test_layout.py`: 29 passed. `checks.problems` (merged from
p3i-checks) reports nothing on the five scenes of `test_layout.py` (antikythera, tiny, sky, lone_place, fifty), on
all 8 figure actions in sea and sky, on a lettered "two million" and "1,200" count, and on three lone-place
scratch cases (see Evidence). All Open work from the first session is closed except as noted under Known risks.

## What changed
Session 1: `layout.py` and this handoff. A private `_Layout` class builds the scene in four steps:
1. Grid: stations in two rows (first ceil(n / 2) beats left to right, the rest right to left), sets of
   neighbouring beats with the same scenery (at most BOARD_SET_STATIONS_MAX columns; with an odd count the
   first lower set takes the empty corner column and counts it), and the paper.
2. Things: one `_Spec` a plan thing, placed in a slot of its station's free box.
3. Timeline (`_run`): per beat the least zoom at which its targets fit and the paper holds, as a range of view
   points; the camera arrives at the point nearest the previous range and drifts (zoom x 1.03) to the point
   nearest the next. Spoken things are cued on their word, the others from the camera's arrival.
4. Name: for each printable set `_run` is tried with the name added and kept when it holds.

Session 2 (the review's Open work, in order):
- **Departure** (`_travel`): the camera leaves at `max(its earliest time, next start - glide)`, so it arrives
  as the next beat starts (antikythera: arrivals now at 1.26, 3.36, 8.4, 12.37 to 13.2 ... instead of 0.2 to
  1.2 s early). A glide longer than the gap still arrives late, as before.
- **Lone place** (`_arrive`, `_zoom_in`): the camera arrives at the largest zoom up to `_place_zoom` at which
  it still arrives by the place's word (backs off by 5%), then `_zoom_in` zooms to the 40 px zoom between
  the reveal and the critic's frame (keys at `begin` and at the critic's time; the leaving key then keeps the
  drifted zoom, so no two keys are equal). The zoom is limited so the camera can still reach the next beat's
  frame by its start (`_onward`; for the last beat the first view by `duration`). The earlier version zoomed
  a place to 31 times and its way back to beat 0 broke the camera step rule.
- **Name** (`_run`): a name is dropped from a set when a spoken thing's word comes before the camera arrives
  (`_late`) or when a thing's target box of that set meets a lettering box (`_covers`).
- **Counts**: `_count_value` reads digits (commas allowed) or words ("two million") directly; the 20,000 table
  and its cache are gone.
- **Figure**: the camera target is the union of `figure.figure(...).box` swept every 0.25 s over the beat
  (at most 40 steps), grown 3% of the height, replacing the by-eye reach. Measured over the 8 actions the old
  reach was too small for react (top 1.17 height) and walk (right 1.02).

## Decisions made
- Drawing numbers are module-level in `layout.py` because `paths_allowed` excludes `constants.py`.
- A beat no frame can hold is framed on the middle of its boxes and left for the checks to name; a name that
  cannot be framed is dropped instead.
- Things in a beat are stacked vertically in the free box (454 x 826 px).
- The loop's return glide starts when the last beat's critic frame is done and takes the rest of the video
  (its time is fixed by `duration`). Not changed.
- A name's hold is checked with the conservative leaving time (before any extra wait for the next beat), so a
  set can carry the name only if it would without the wait.

## Tried and abandoned
- Writing scratch scripts to `.harness/reviews` and the scratchpad: both blocked by the lock hook for this
  task, so scratch checks ran as `python -c` one-liners.

## Known risks
- A lone place that is far smaller than 40 px at a reachable zoom (a small state such as Delhi) reaches less
  than 40 px at the critic's frame when the way out is short: in a dry-timing scratch run Delhi spoken early in
  an 8 s last beat reached 11 px, because the return to beat 0 by `duration` limits the zoom. The contract's
  "where the step limits allow" is read as including the way to the next beat. Countries (Greece) reach 44 to
  45 px. If the Architect wants 40 px always, the next beat's arrival must be allowed to slip, which the last
  beat cannot do.
- A figure's pose may depend on `length` (beat end minus cue); the sweep uses the whole beat, so a late cue
  shortens `length` and the box can differ slightly. The 3% growth covers what was measured.
- Not rendered. Run the checks again with a real Gemini voice timing once p3i-voice lands. The jittered
  timings run (Evidence) is the nearest stand-in.
- The gap `checks.problems` leaves, when it passes: whether a name's hold is the 1 s the contract wants is
  checked by `checks` (it passes), but the name is only dropped where the conservative bound fails.

## Next step
Gate 2, then p3i-render.

## Docs
- spec.md, architecture.md, docs/DESIGN.md, lessons.md: none (nothing in them is made false by this diff).
- `layout.py`'s docstring (the contract) is unchanged and still true: travel takes the end of the beat before,
  the lone place is at least BOARD_PLACE_MIN_PX "where the step limits allow", and the name is on at most two
  sets.
- No check contradicts the contract; no CONTRACT_CHANGE.md.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_layout.py tests/visuals/board/test_checks.py -q`:
  29 passed, 28 skipped (the skipped ones are heavy).
- `checks.problems` on the five scenes of `test_layout.py`: 0 problems each (antikythera 31 keys).
- Scratch (one-liners, not kept): 8 figure actions x sea and sky, "two million", "1,200": 0 problems. Lone place
  Greece spoken early in an 8 s beat: arrives at zoom 1.12 by the word, zooms to 1.82 by the critic's frame,
  44 px, 0 problems; Greece in beat 0: 45 px, 0 problems.
- Scratch: the five scenes with jittered word timings (words 0.18 to 0.55 s, random pauses, 3 seeds each):
  0 problems. With the dry timings the name is on the sets of beats 2 and 3 of antikythera, as before.
- `pytest -q -m "not heavy"`: 2767 passed, 431 skipped, 25 deselected. `ruff check pipeline tests`: clean.
  `mypy --strict pipeline/`: clean. `python tests/docs_check.py`: passed.
