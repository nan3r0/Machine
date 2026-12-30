# Handoff: p3i-look-layout (Phase 3i, wave 8)

## Goal
The camera holds for a late word, rests inside one set and gives every place time to grow
(`pipeline/visuals/board/layout.py`; three locked tests in `tests/visuals/board/test_layout.py`).

## Status
done, awaiting Gate 2. `tests/visuals/board/test_layout.py`: 37 passed (35 in the run without `-k empty`, 2 in
it), the three target tests included. `checks.problems` is empty on antikythera, tiny, sky, lone_place and
fifty. No CONTRACT_CHANGE.md. Committed on the branch, not pushed.

## What changed (and why)
All in `layout.py`:
- Resting views clamp to the beat's set box, not the whole paper (`_paper`; a revisit uses the set that drew the
  thing). `self.paper` is gone. A set is one row high, so an upper station now rests at the lower row's zoom
  (1.27 to 1.55, was about 1.0) and glides take longer; the step limit scales with the seen width.
- Where things start follows from where they reach (`_beat_specs`): `top = bottom - span`, `span` the tallest
  height a resting camera frames down to `bottom` (`FRAMED`; replaces `TOP_UPPER` and `TOP_LOWER`, which were set
  by row). A sole on the ground gives about 847, anything else about 648; a sky figure standing on the free box
  bottom needs about 700, which the old pair could not give.
- The last beat, when it has no figure, ends its things at 1,300 px down its station (`OPEN_BOTTOM`) instead of
  1,428. The camera then rests at a zoom near 1.0 (was 1.27), so its trips are about a fifth faster. Needed
  twice: the 0.1 s a word case (the camera arrives at 1.27 s, not 1.47 s) and the way home from a last-beat
  place (below). Only the last beat, so every other beat keeps the things down near the ground.
- A place's slot is at least `PLACE_SLOT` high (r 120 px, from the globe's 1.05 x BOARD_PLACE_MIN_PX / 1.4) when
  the other things keep `PLACE_REST`, and a figure beside a place is 0.3 of the room (`FIG_WITH_PLACE`), not 0.4.
  Antikythera's beat 2: globe r 120 (was 89), date 191 x 185 px (was 174 x 165), swimmer 238 px (was 316).
- A swimmer is placed by its lowest point (`_figure`, `_swept`): its ground is the free box bottom and it is
  lifted until the swept box ends a pad above it. Antikythera beat 2: lowest point 1,421.7 against the free box
  bottom 1,440. tiny's diver is a `look` action, so the evidence is antikythera's.
- A beat whose first thing is spoken is due at its earliest spoken word (`_due`); `_travel` leaves so that the
  camera arrives by then and stays on the station before until it must leave.
- A trip across rows with more than a station sideways turns at a corner key (`_corner`, `_Trip.via`): along the
  upper row, whose stations are drawn, then up or down at the lower station's column. A straight diagonal from
  beat 7's revisit to beat 8 swept 1.87 s of empty paper.
- Places: unspoken things cued after a place move to its done + BOARD_PLACE_ZOOM_S (`_after_places`), and the
  camera stays until then (`_cue` returns the time). The last beat stays only as long as the way home still
  reaches beat 0 by the loop beat's critic frame (`_latest`, exactly at it).
- The loop (`_return`, `_back`): the camera reaches beat 0's first view (zoomed in by the drift) as soon as the
  step limits allow, then eases out to exactly the first view at `duration`, so the loop beat rests inside beat
  0's set. It used to glide until `duration`.
- The lone-place camera zoom is deleted (`_place_zoom`, `_zoom_in`, `_onward`, `PLACE_BACKOFF`, `_arrive`'s loop).

## Decisions made
- Raising the last beat's things (1,300) rather than a CONTRACT_CHANGE.md: a first pass left two tests red
  (the 0.1 s a word case and tiny's and lone_place's place size), because the whole stack ended at 1,428 and a
  1,900 px trip took 1.0 s. The Architect's reviewer pointed out the stack can end higher; it did, and both pass.
- The place hold applies in every beat, capped in the last one by `_latest`.
- Globe r 120 is built when the other things allow it, though the camera zoom (1.27 and up) would meet 160 px
  with r 89 to 100: the docstring says 120 and it does not depend on the zoom.

## Tried and abandoned
- A hold in the last beat with no cap: tiny's place passes, its loop beat rests mid-glide.
- Raising every figure-less beat's things to 1,300 (not run in full; it makes objects float 200 px above the
  ground in every beat). Only the last beat is raised.
- A fixed pair of tops by row (`TOP_UPPER`, `TOP_LOWER`): the sky figure beat was unframeable.

## Known risks
- A beat with a place, a date and a standing figure (ground 1,498 px down the set) has about 330 px for the date
  and place together; the slot rule then falls back to an equal split (smaller globe; the camera zoom of about
  1.5 still sizes it). No fixture has it; the director has no rule against it.
- A spoken thing at most BOARD_PLACE_ZOOM_S after a place cannot move; no check says so yet.
- Glides take 20 to 30 percent longer than before in beats that rest high in a set, so a beat shorter than about
  1.2 s with a spoken first thing arrives late; the existing in-view cue rule covers it.
- The last beat's raised things float about 130 px higher than the others'; visual QA should look at it.
- The camera stops for a frame at a corner key; not rendered. Visual QA of a glide across a set seam and of the
  corner is still owed.
- The place test for tiny and lone_place relies on `_latest` arriving exactly at the loop beat's critic frame
  (171 and 182 px with the dry timings); a longer loop line only helps.
- test_layout.py takes about 11 minutes locally (two processes: `-k empty` and `-k "not empty"`).

## Next step
Gate 2, then p3i-look-checks.

## Docs
- `layout.layout`'s docstring: still true, except that "a place's globe has a radius of at least 120 px" holds
  when the other things keep `PLACE_REST` (not for date + place + a standing figure), and the last beat's hold is
  capped by the way home. Say so at close-out.
- architecture.md section 7 and CLAUDE.md Status: close-out as the p3i-look-contracts handoff lists.
- lessons.md (outside the paths), at close-out: "A rule about where the camera rests changes how fast it can
  travel, because the step limit scales with the seen width: check the locked tests with short timings (0.1 s a
  word, a one-second loop tail) against it before writing them. (p3i-look-layout: the set clamp raised the
  resting zoom from 1.0 to 1.5 and the first pass left two locked tests red.)"
- docs/DESIGN.md: none.

## Evidence
- `.venv/Scripts/python.exe -m pytest -q tests/visuals/board/test_layout.py -k "not empty"`: 35 passed.
  `-k empty`: 2 passed (the empty-set test and `test_an_odd_count_covers_the_empty_corner_with_the_first_lower_set`).
- Longest empty run: antikythera 0.93 s, tiny 0.33 s (limit 1.2 s). Place sizes (px, needs 160): antikythera
  beat 2 219.7, tiny 171.1, lone_place 181.8.
- `checks.problems` on antikythera, tiny, sky, lone_place, fifty: none each (run after the last change).
- `pytest -q -m "not heavy" tests/visuals/board --ignore=tests/visuals/board/test_layout.py`: 220 passed,
  245 skipped (tasks not done, as under the conftest), 3 deselected.
- `ruff check .`, `mypy --strict pipeline/`, `python tests/docs_check.py`: clean.
