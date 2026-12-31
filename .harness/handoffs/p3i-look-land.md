# p3i-look-land (Architect)

## Goal

Find why beat 12 of render run 52853568404 (antikythera, land set) was flat green above the ground while the locked sky test passed, rule on beat 3 (shipwreck on the 60 BC calendar) and beat 2 (Greece a tiny dot in the critic frame), and turn all three into contracts, locked tests and implementer tasks.

## Status

partial (paused by the owner). Contracts, locked tests and three implementer tasks (49 to 51) are written and committed. Order, in sequence: p3i-land-art (49), p3i-land-layout (50), p3i-land-checks (51). p3i-voice-wire now depends on p3i-land-checks.

Advisor review after the first commit found two gaps. Done in the second commit:
- Sky contract extended: the free box's middle column is sky down to its bottom, and the resting-view test also checks EDGE px left and right of the figure, from the top down to its middle (an upper-half-only rule let a valley floor at the free box's middle pass while the whole figure stood on green). Red today for land and ice only (10 failed, 15 passed with `-k "sky_behind or sky_at_its_top"`); green with the throwaway valley patch (test_scenery and test_globe 198 passed).

Done in the third session (paused again by the owner): items 3 and 4 (stale docstrings in test_layout and test_checks, task 49's notes, free box middle 1027).

Still open for the next Architect session, before task 50 launches:
1. Prove the stack order fits: apply a throwaway `_slots` reorder plus the throwaway globe patch, and run all of `LOOM_TASK=p3i-land-layout pytest tests/visuals/board/test_layout.py` on its own (started twice, stopped twice for pauses). Patches used in session 3, reverted before the commit:
   - layout.py `_slots`: build `slots` as a dict keyed by index, iterate `sorted(range(len(things)), key=lambda k: isinstance(things[k], BoardObject))`, return `[slots[k] for k in range(len(things))]`.
   - globe.py: `zs = 1 - c.BOARD_PLACE_ZOOM_S / c.BOARD_REVEAL_S`; `turn = ease(min((s - RIM_SHARE) / (zs - RIM_SHARE), 1.0))`; fill and zoom when `s >= zs`, zoom `u = (s - zs) / (1 - zs)`.
   If the name, camera or place tests break, rule now instead of leaving it to CONTRACT_CHANGE.md.
2. On the clean committed tree, run `test_a_place_is_grown_in_its_critic_frame` and `test_no_object_stands_above_a_date_count_or_place` with `LOOM_TASK=p3i-land-layout`: both must be red for the expected reasons (they were edited for line length after their only run).
3. Then set Status to done.
4. Owner confirmation of the three DESIGN.md lines: pending.

## Causes (measured, not guessed)

Probes `.harness/reviews/probe_land.py`, `probe_stack.py` and `probe_place2.py` (git-ignored, this worktree only) build the antikythera fixture through layout with `toon.dry_timings`, as test_layout does. Run with `.venv/Scripts/python.exe .harness/reviews/<probe>.py antikythera`. Dry timings match the render here: the figure's head top is predicted at about 749 screen px and the critic frame shows about 750.

1. **Beat 12, flat green.** At judged_at (54.98 s) the view's zoom is 1.55 and the top of screen(view) is 666 px below the station's top. The free box's top is at 614 and `kit.valley_top` dips each far ridge (`air.ridge`, used by land and ice) only to free top + 2 x EDGE = 642, at the free box's middle, in a sine across the free box's width. So the whole top edge of the frame lies under the leaf ridge's fill: flat green. The locked sky test samples one point, free top + EDGE (628), which is above the frame. The reviewer's guess was right in effect: the ridges cover everything in view. It is a scenery fault, not layout: a close view of a lone figure is wanted, and the screen's top (666) is still well above the free box's vertical middle (1027). Sea (horizon under the free boxes), street (no building in a free box's width) and sky (hills under the ground) pass the new rule today; land and ice fail it. Beats 6, 8, 11, 13 and 14 rest at about the same zoom, but in the room set, which has no sky rule.
2. **Beat 2, Greece a dot.** judged_at is 7.90 s, exactly the globe's done, and the map's zoom ran from done to done + 0.4 s. At 7.90 Greece is 19 px across; it passes 160 px only at 8.17 and the camera leaves the globe at 8.47, so the viewer sees a grown Greece for about 0.3 s, after the sentence has named it. The critic frame showed the moment before the zoom.
3. **Beat 3, shipwreck on the calendar.** `_slots` stacks a beat's things in plan order (object, then date) and `_object` stands a drawing on its slot's bottom. The shipwreck's box ends 17 screen px over the calendar's top, so it reads as standing on it.

## Rulings

1. Scenery: in an outdoor set the sky is topmost over the whole upper half of each free box (EDGE inside its sides and top). Land and ice ridges must part around the free box: a valley that starts in the margins and goes down to about the ground. Layout gains only a docstring line (a resting view's top stays above the free box's middle, true today).
2. Globe (owner ruling (a) kept, timing moved): the map's zoom takes the last BOARD_PLACE_ZOOM_S of the reveal, on the reveal clock; the turn ends and the place is coloured where the zoom starts. At done the place is grown, so the critic frame shows it and the layout gap from done to the next cue (BOARD_PLACE_ZOOM_S) becomes a hold. This reopens the session 4 choice ("zoom after done keeps done's meaning"): the visual QA result shows the cost. `done_at(length)` is unchanged, so every globe and layout test at done keeps its meaning; only tests that need the unzoomed globe now look at the zoom's start.
3. Layout: no object's slot is above the slot of a date, count or place of its beat; only slots are reordered, cues keep the plan's order. An object above a figure is allowed. A larger gap was rejected: a ship floating higher over a calendar still reads as standing or hovering on it.
4. Checks: new rule `stack` (machine-judged, at judged_at, from boxes). No checks rule for the sky: a scenery Thing carries no set name, so checks cannot tell an outdoor set, and adding one means changing the locked types. The scenery unit rule plus the resting-view test hold it. No new checks rule for beat 2 either: with the zoom inside the reveal, the existing `reveal` rule (focus in view at judged_at), the 120 px globe radius and the zoom of at least 1 already give 160 px in the critic frame; test_layout locks it on the fixtures.

## What changed

- `pipeline/visuals/board/scenery/__init__.py`: `scenery()` docstring, the upper-half sky rule.
- `pipeline/visuals/board/globe.py`: `globe()` docstring, the zoom inside the reveal (and focus from the zoom's start).
- `pipeline/visuals/board/layout.py`: `layout()` docstring: stack order, place grown at judged_at, the hold, a resting view's top above the free box's middle in outdoor sets.
- `pipeline/visuals/board/checks.py`: RULES gains `stack` with its text.
- `pipeline/constants.py`: the BOARD_PLACE_ZOOM_S comment.
- `docs/DESIGN.md`: outdoor sky at every resting zoom; an object never stands on a calendar, globe or number; a place's zoom is part of its drawing.
- `tests/visuals/board/test_scenery.py`: the sky test now samples the whole upper half (renamed `test_an_outdoor_subject_has_sky_behind_it`); new `test_a_resting_view_of_an_outdoor_set_has_sky_at_its_top` (antikythera beat 12 through layout, its set swapped for each outdoor set; imports DRAWINGS from test_layout).
- `tests/visuals/board/test_globe.py`: `_zoom_start`; the ring test's unzoomed case at the zoom's start; `test_the_map_zooms_in_on_the_place_by_done` (was `..._after_its_reveal`).
- `tests/visuals/board/test_layout.py`: `test_a_place_is_grown_in_its_critic_frame`, `test_no_object_stands_above_a_date_count_or_place`.
- `tests/visuals/board/test_checks.py`: `_greece` held just after the zoom's start; `stack` in the rule list; `test_an_object_stacked_above_a_date_is_caught`.
- Tasks `.harness/tasks/phase3i/49_land_art.yaml`, `50_land_layout.yaml`, `51_land_checks.yaml` (no overlapping paths); `29_voice_wire.yaml` depends on p3i-land-checks.

## Decisions made

- Fix the scenery, not the camera: framing the free box's top would leave a 43 px blue notch over a green frame at zoom 1.55, which is not sky behind the subject.
- Zoom inside the reveal rather than moving judged_at to done + BOARD_PLACE_ZOOM_S: moving the critic frame would fix the critic's picture, not the viewer's 0.3 s, and could push judged_at past a short beat's end.
- Order, not gap, for the stack.
- Owner ruling kept: a hard colour edge between two different sets is accepted (no blend strip).
- DESIGN.md gained three lines; they codify the visual QA findings, but "a change to the look changes this file first, with the owner's yes" applies: the owner should confirm them.

## Tried and abandoned

- Keeping the camera's resting top at or above the free box's top: leaves a thin notch of sky in a green frame (see Decisions).
- A gap rule (an object at least N px over a date): beat 2's date over its globe is 48 px apart and reads fine, while a ship 40 px over a calendar still hovers on it; order is the real fault.
- A checks rule for sky: needs the set's name on the scenery Thing (locked types).
- A second checks test with the shell beside the calendar: every free spot in station 0 overlaps the copies or nears the printed name; the clean scene (shell under the calendar) already proves an object below a date is no stack.

## Known risks

- The wider, deeper valley changes how land and ice look; visual QA of both is required (task 49 asks for frames at zoom 1 and about 1.55).
- The sky rule is checked on the fixtures and in the unit test, not by checks.py at render time: a later layout zooming so far that the screen's top falls under the free box's middle would pass the checks. The layout docstring forbids it; test_scenery's resting-view test covers antikythera beat 12 only.
- The zoom now takes a third of the globe's reveal, so the turn is faster (it ends at 2/3 of the reveal). A short beat compresses both.
- Reordering slots in beat 3 moves the calendar up; the name hold and the camera limits must stay green (task 50 says to raise CONTRACT_CHANGE.md otherwise).
- The real voice's timings differ from dry timings; the next render's critic frames are the check.

## Next step

The orchestrator: run p3i-land-art, p3i-land-layout, p3i-land-checks in order, then re-render antikythera (render.yml) and send `out/render/critic/` and the golden frames to visual QA (beats 2, 3 and 12 named), then the voice wiring. Update `.harness/status.yaml` and CLAUDE.md Status.

## Docs

- docs/DESIGN.md: done here (three lines; owner to confirm, see Decisions).
- architecture.md section 7 (weak points), at close-out: the sky rule is not a render-time check (Known risks).
- CLAUDE.md Status, at close-out: p3i-look-land done; next p3i-land-art, p3i-land-layout, p3i-land-checks, then a re-render.
- lessons.md (outside this task's paths), at close-out: "Test what the resting view shows, not one fixed point of the set: the land set's sky test sampled free top + EDGE, a point above the frame at zoom 1.55, and passed while the frame was flat green. (p3i-look-land)"
- lessons.md, at close-out: "A critic frame at a thing's done misses anything the thing does after done; finish a drawing's motion that the beat is about (a place's zoom) inside its reveal. (p3i-look-land)"

## Evidence

- Render artifacts of run 52853568404 read from a scratch folder: critic frames beat-02, beat-03, beat-12 and beat-01 (an object alone floats a little over the sand and reads fine).
- Probes (numbers under Causes): beat 12 at judged_at 54.98, zoom 1.55, screen top 666, free top 614, valley low 642, free middle 1027; beat 3 shipwreck 16.6 screen px over the calendar; Greece 19 px at 7.90, at least 160 px from 8.17, globe out of view from 8.47.
- Red today, each run with its owner as LOOM_TASK (the conftest skips a file whose owning task is not done):
  - `LOOM_TASK=p3i-land-art pytest tests/visuals/board/test_scenery.py tests/visuals/board/test_globe.py`: 17 failed, 181 passed. Failures: the upper-half sky test for land and ice only (8), the resting-view test for land and ice (2; sea, sky and street pass), the globe ring test's unzoomed case (3, mid-turn at the zoom's start) and the map-zoom test (4, no focus at the zoom's start).
  - Greece in the critic frame: 19 px at judged_at (probe), so `test_a_place_is_grown_in_its_critic_frame` is red today.
- Green with throwaway patches (reverted; `git diff` of kit.py is empty and globe.py's diff is docstring only): `valley_top` from 200 px outside each free box side down to `ground`, and the globe's turn ending and zoom running over the last BOARD_PLACE_ZOOM_S / BOARD_REVEAL_S of the share:
  - test_scenery and test_globe: 198 passed.
  - `LOOM_TASK=p3i-land-layout pytest tests/visuals/board/test_layout.py`: 1 failed, 38 passed; the one failure is the stack test (antikythera beat 3), so the place-at-judged_at test and every other layout test (place, empty, set, name) pass with the zoom inside the reveal and no layout change.
  - `LOOM_TASK=p3i-land-checks pytest tests/visuals/board/test_checks.py`: 34 passed plus the stack test, which after moving the shell inside the view fails only on the missing rule (`set() == {'stack'}`).
  - Reference stack rule (`.harness/reviews/probe_stack_rule.py`): the clean scene gives no problem, the broken one `beat 0: stack: object over date`.
- `ruff check tests pipeline .harness`: clean. `mypy --strict pipeline/`: clean. `tests/docs_check.py`: passed. `pytest .harness/tests`: 90 passed. The four board test files without LOOM_TASK: 272 skipped (owners not done), no import error.
- Local test_layout and test_checks take 20 to 25 minutes each when run side by side.
