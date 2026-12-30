# Contract change: p3i-look-layout

Task: p3i-look-layout. `layout.py` now makes the three target tests green on antikythera. Two locked
tests in `tests/visuals/board/test_layout.py` cannot pass with them, for geometry, not for lack of effort.
Measured with the dry timings and the fixtures the tests use.

## Why the geometry changed

A resting view must lie inside its beat's set (`test_a_resting_view_shows_one_set`). A set is one station
(1,080 x 1,920 px), so `screen(view)` fits only if the view's y is at most `set bottom - 1,120 / zoom`.
The picture area then reaches only `set bottom - 608 / zoom`. A figure standing on the ground (1,498 px
down the set) therefore needs a camera zoom of at least 1.44, and a thing at the free box bottom (1,440 px)
a zoom of at least 1.27. Before, the view was clamped to the whole paper, so an upper-row station rested at
a zoom of about 1.0. Every glide now starts and ends at 1.25 to 1.55, and the step limit scales with the
seen width, so a 1,900 px move between rows takes about 1.0 s where it took about 0.75 s.

## 1. `test_a_spoken_thing_is_in_view_from_its_first_frame_when_the_camera_is_late[0.1]`

At 0.1 s a word, tiny's beat 0 is 0.6 s long and beat 1 ends at 1.2 s. The camera cannot leave beat 0 before
its critic frame and reveals are over (0.467 s) and the move down one station takes 1.0 s, so it arrives at
1.47 s. The place is cued on its word at 1.167 s (the latest cue a 0.033 s beat allows) and is not in view at
the first frame after it. At 0.15 s and above the test passes. The needed glide is under 0.73 s for a
1,772 px move, a peak speed of 126 px a frame, which BOARD_STEP_MAX allows only at a zoom under 1.0.

Proposed text: drop 0.1 from the parameter list (a word every 0.1 s is 600 wpm; Kokoro and Gemini voices
run at 2 to 4 words a second).

## 2. `test_every_place_is_zoomed_to_size_before_the_next_cue` against `test_a_resting_view_shows_one_set` (tiny)

tiny's last plan beat ends with the place (cued 4.62 s, done 4.93 s). The globe reaches its full size at
done + BOARD_PLACE_ZOOM_S = 5.33 s, and at 160 px (focus x zoom 1.29) at about 5.2 s. The loop beat is
5.04 to 6.38 s (`toon.dry_timings`: a tail of 1.34 s), so its critic frame is at 5.98 s, and at that time
the screen must lie inside beat 0's set. The way back is a 1,772 px move that takes about 1.0 s, so the
camera must leave by about 4.97 s. A camera that leaves then has moved 180 px by 5.2 s and the place's focus
(in the lower half of the free box) is out of the picture area: the best frame is 90.7 px, not 160
(lone_place, the same plan with the count removed, reaches 148.9 px). Holding until the zoom is over
(5.33 s) passes the place test and fails the resting test at 5.98 s.

Real loop beats are several seconds long (the loop line), so the two do not meet there. `layout` holds the
camera until a place's zoom is over in every beat but the last, and in the last beat until the latest time
that still gets the camera home by the loop beat's critic frame.

Options for the Architect, one of:
- (a) `test_a_resting_view_shows_one_set` iterates the plan beats only (`range(len(s.stations))`), not the
  loop beat, and the loop beat is judged by `test_the_loop_ends_on_the_first_view`;
- (b) `toon.dry_timings` gets a longer tail (`TOON_DRY_TAIL_S`, a constant outside this task's paths) so the
  loop beat's critic frame comes after the return, about 2.4 s;
- (c) `BOARD_PLACE_ZOOM_S` drops to about 0.2 s so the globe is full size before the camera has to leave.

I recommend (b): it matches a real loop line, and neither rule changes.

## State of the three target tests

- `test_the_camera_never_waits_long_on_an_empty_set`: passes (antikythera 0.93 s, tiny 0.33 s).
- `test_a_resting_view_shows_one_set`: passes.
- `test_every_place_is_zoomed_to_size_before_the_next_cue`: antikythera passes (219.7 px); tiny fails
  (90.6 px) for the reason in 2.
