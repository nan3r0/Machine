# Handoff: p3i-look-layout (Phase 3i, wave 8)

## Goal
The camera holds for a late word, rests inside one set and gives every place time to grow
(`pipeline/visuals/board/layout.py`; three locked tests in `tests/visuals/board/test_layout.py`).

## Status
partial. `CONTRACT_CHANGE.md` written: two locked tests cannot pass with the set clamp, for geometry (see it for
the numbers). The rest is done and committed on the branch, not pushed.
- `test_the_camera_never_waits_long_on_an_empty_set`: passes (antikythera 0.93 s, tiny 0.33 s).
- `test_a_resting_view_shows_one_set`: passes (antikythera and tiny, the loop beat included).
- `test_every_place_is_zoomed_to_size_before_the_next_cue`: antikythera passes (219.7 px), tiny fails (90.7 px) and
  lone_place would (148.9 px): the last beat's place against the return home (CONTRACT_CHANGE.md 2).
- `test_a_spoken_thing_is_in_view_from_its_first_frame_when_the_camera_is_late[0.1]`: fails, it passed before
  (CONTRACT_CHANGE.md 1). 0.15 to 0.4 pass.
- Every other test of the file passes (33 passed, 2 failed in the non-empty run, 1 passed in the empty run).

## What changed (and why)
All in `layout.py`:
- Resting views clamp to the beat's set box, not the whole paper (`_paper`; a revisit uses the set that drew the
  thing). `self.paper` and `_grid`'s paper are gone. A set is one row high, so an upper station now rests at the
  lower row's zoom (1.27 to 1.55, was about 1.0).
- Where things start follows from where they reach (`_beat_specs`): `top = bottom - span`, `span` the tallest
  height a resting camera frames down to `bottom` (`FRAMED`, replaces `TOP_UPPER`/`TOP_LOWER`, which were set by
  row). A sole on the ground gives about 847, anything else about 648. A beat with a sky figure standing on the
  free box bottom was 800 px tall and unframeable at 650, so the formula, not a flag.
- A place's slot is at least `PLACE_SLOT` high (r 120 px, from the globe's 1.05 x BOARD_PLACE_MIN_PX / 1.4) when
  the other things keep `PLACE_REST`, and a figure beside a place is 0.3 of the room (`FIG_WITH_PLACE`), not
  0.4. Antikythera's beat 2: globe r 120 (was 89), date 191 x 185 px (was 174 x 165), swimmer 238 px (was 316).
- A swimmer is placed by its lowest point (`_figure`, `_swept`): its ground is the free box bottom and it is
  lifted until the swept box ends a pad above it. Antikythera beat 2: lowest point 1,421.7 against the free box
  bottom 1,440. (tiny's diver is a `look` action, so the evidence is antikythera's.)
- A beat whose first thing is spoken is due at its earliest spoken word (`_due`); `_travel` leaves so that the
  camera arrives by then and stays on the station before until it must leave.
- A trip across rows with more than a station sideways turns at a corner key (`_corner`, `_Trip.via`): along the
  upper row, whose stations are drawn, then up or down at the lower station's column. A straight diagonal from
  beat 7's revisit to beat 8 swept 1.87 s of empty paper.
- Places: unspoken things cued after a place move to its done + BOARD_PLACE_ZOOM_S (`_after_places`), and the
  camera stays until then (`_cue` returns the time). The last beat stays only as long as the way home still
  reaches beat 0 before the loop beat's critic frame (`_latest`).
- The loop (`_return`, `_back`): the camera reaches beat 0's first view (zoomed in by the drift) as soon as the
  step limits allow, then eases out to exactly the first view at `duration`, so the loop beat rests inside beat
  0's set. It used to glide until `duration`.
- The lone-place camera zoom is deleted (`_place_zoom`, `_zoom_in`, `_onward`, `PLACE_BACKOFF`, `_arrive`'s loop).

## Decisions made
- Two locked tests are left red and the reason is in `CONTRACT_CHANGE.md`, not worked around: bending cues or
  zoom to satisfy them would break the contract or the set rule.
- The camera's resting zoom, not the globe's radius alone, meets the place size when the globe is r 89 to 100,
  but r 120 is built anyway because the docstring says it and it removes the dependence on the zoom.
- The place hold applies in every beat but the last (see `_latest`), because a real loop line is seconds long.

## Tried and abandoned
- Holding the camera for the place in the last beat too: tiny's place test then passes and its loop beat
  rests mid-glide (screen across two sets at 5.98 s).
- A mid-glide zoom-out key to speed up the 0.1 case: a key is a rest, so the gain is about 13 percent against
  the 27 percent needed.
- A fixed `TOP_STANDING`/`TOP_OPEN` pair: fails the sky figure beat.

## Known risks
- A beat with a place, a date and a standing figure (ground 1,498 px down the set) has about 330 px for the date
  and place together; the slot rule then falls back to an equal split (smaller globe, which the camera zoom of
  about 1.5 still sizes). The director has no rule against it; `board_problems` could refuse the combination.
- A spoken thing at most BOARD_PLACE_ZOOM_S after a place cannot move; no layout check says so (the check task owns
  it).
- Glides take 20 to 30 percent longer than before, so a beat shorter than about 1.2 s with a spoken first thing
  arrives late; the existing in-view cue rule covers it.
- Not rendered. Visual QA of a glide across a set seam and of the corner stops is still owed (the camera stops
  for a frame at a corner).
- test_layout.py takes about 9 minutes locally (two processes: `-k empty` and `-k "not empty"`).

## Next step
The Architect rules on CONTRACT_CHANGE.md (recommended: option (b), a longer dry tail, and dropping 0.1). Then
p3i-look-checks.

## Docs
- `CONTRACT_CHANGE.md` (this task): the two tests and the options.
- `layout.layout`'s docstring: still correct, except "A place's globe has a radius of at least 120 px" holds
  only when the other things keep PLACE_REST, and the last beat's hold is capped by the way home. Say so at
  close-out or in the Architect's ruling.
- architecture.md section 7 and CLAUDE.md Status: close-out as the p3i-look-contracts handoff lists; nothing new
  from this task except the corner key.
- lessons.md (outside the paths), at close-out: "A rule about where the camera rests changes how fast it can
  travel (the step limit scales with the seen width); size locked tests that use short timings against the new
  zoom before writing them. (p3i-look-contracts: the set clamp made 0.1 s a word and tiny's one-second loop
  tail unreachable.)"

## Evidence
- `pytest -q tests/visuals/board/test_layout.py -k "not empty"`: 33 passed, 2 failed (place for tiny at 90.7 px;
  late camera at 0.1). `-k empty`: 2 passed (the empty-set test and the name test).
- `pytest -q -m "not heavy" tests/visuals/board --ignore=tests/visuals/board/test_layout.py`: 220 passed, 245
  skipped (tasks not done, as under the conftest), 3 deselected.
- `checks.problems` on the five scenes (antikythera, tiny, sky, lone_place, fifty): none each.
- Place sizes: antikythera beat 2 219.7 px; sky 90.2; fifty 90.7; tiny 90.7; lone_place 148.9.
- `ruff check .`, `mypy --strict pipeline/`, `python tests/docs_check.py`: clean.
