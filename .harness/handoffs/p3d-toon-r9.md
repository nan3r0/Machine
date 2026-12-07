# Handoff: p3d-toon-r9 (Architect)

## Goal
Toon spike round 9, after the orchestrator's frame review of CI run 47745773251. Fix four defects, each as a shared-renderer rule for both specs (sample-65s and paint-demo), tests first:
1. The calendar flip strobes blank pages.
2. The globe zoom draws over the headline.
3. The ocean highlight reads as a flat stamped disc.
4. PA 6: ice lines cross "224 m" and the right edge cuts the second rock. PA 5: the rock rows' trails run off the right edge.

Also owed from round 8: a regression test that a counter's cut box applies only while it shows (`Scene.cuts_at`).

Owner decisions kept: the staggered pair layout and the snow dots as they are.

## Status
Done locally, awaiting the owner's push. Branch `spike/p3d-toon-r9`, made from `origin/spike/p3d-toon` (354595b).

Push (a fast-forward of `spike/p3d-toon`, on a Flux day, never Wednesday or Saturday):

`git push origin spike/p3d-toon-r9:spike/p3d-toon`

Code commits:
- 585d095: the round 9 tests; the calendar fix (1)
- 22f3e6f: the counter number cut (4, lines)
- 074eb53: the globe window (2) and the ocean fade (3)
- 747d79e: the safe frame (4, subjects and trails)

The final commit records `freeze.sha` = 747d79e with this handoff.

Flux cost: none expected. No cast prompt and no spec changed, so the cast cache should hold.

## What changed (and why)
All code changes are in `spike/toon/`: render.py, globe.py and test_overlays.py.

**1, calendar strobe: fixed.**
- Cause: in each step's second half a blank page fell over the text, so for one or two frames of every 3-frame step no date showed.
- Now, in each step's second half, the outgoing page lifts off its hinge with its own date on it (new layer `O_CAL_FLIP_TEXT`). The incoming page's date sits underneath on `O_CAL_TEXT`. The lifting page goes up only as far as still covers the incoming date, then goes, so no date is ever half covered.
- The binding rings moved to their own layer `O_CAL_RINGS`. Over-layer numbers shifted by one from `O_CAL` up, because of `O_GLOBE_MASK`.
- New check, `check_calendars` plus `calendar_texts`. It reads the drawn layers frame by frame, not the step plan. For each frame it fails if:
  - a page on a higher layer half covers a text;
  - the frame does not show exactly one year (and one month, for a month calendar).

**2, globe over the headline: fixed with a window.**
- The globe now zooms inside a round window, `Scene.globe_view`. The window fills the space between the headline and the caption band, `LINE_CLEAR` px clear of each. In a counter scene where the counter shows before the globe ends, it sits under the counter too.
- A background-coloured mask covers the rest of the frame (`O_GLOBE_MASK`). Its edge is drawn as the globe's outline.
- The window radius is 357 px in B 1 and 360 px (R0) in PA 1, so the globe is the same size as before.
- The zoom now happens inside the circle instead of the disc growing past the frame.
- `globe.paths` takes the pre-zoom radius `r0`.
- New check, `check_globe`. In every globe frame it reads the drawn globe and mask boxes and fails if the visible globe meets any text box shown at that time: headline, captions, a counter's label or number, or THEORY.

**3, flat ocean disc: fixed.**
- An ocean's highlight is now three nested caps (`globe.MARINE_FADE`: 1.0, 0.65 and 0.35 of the cap radius, alphas CC, B3 and A6), each blurred by `MARINE_BLUR` (16 px).
- The highlight is strongest in the middle (about 0.64 opacity, the round 8 cap was 0.62) and about 0.2 opacity at the outer ring.
- It still has no border, is drawn under the land, and passes the no-straight-run test on every ring.

**4a, lines through "224 m": fixed.**
- A counter's number now has a cut box, like its label: one box over the count-up's whole path (`Scene.counter_cuts`, was `label_cuts`).
- Lines are cut there only from when the counter shows (`cuts_at`).
- `check_overlays` passes number boxes to `check_lines`.

**4b, rock cut by the edge, trails off the edge: fixed.** The safe frame is `X_RANGE` (90 to 990).
- `set_speed`: a slider now stops `EDGE_PX` inside `X_RANGE[1]`, not inside the frame edge. That was the PA 5 trails.
- `state`: a motion never carries a body, or its crack piece, past `X_RANGE`. A pulse at the edge grows inward. A drift sways only as far as its room (`DRIFT_X`); B 1's ship drifted 14 px out.
- `Scene.clear`: every shown subject and its trail must be inside `X_RANGE`, so `pull_back` eases a zoom back until they are. That was the PA 6 rock, cut in detail and follow shots at zoom 1.6 to 2.4.
- No trail is drawn while its subject enters from off frame. This matches `shown_subjects`. A falling slider in coverage scene 2 drew its ground trail off the frame edge.
- New check in `check_overlays`: every shown subject in every frame and every drawn trail (read from the `U_TRAIL` events) must be inside `X_RANGE`. A box wholly above or below the frame is exempt, since nothing of it shows.

**Tests** (`test_overlays.py`, 98 cases, was 74).
- New tests:
  - `test_calendar_shows_a_readable_date_in_every_frame`
  - `test_check_catches_a_blank_calendar_frame`
  - `test_globe_stays_clear_of_the_headline_and_captions`: also asserts the globe stays at least 680 px across and still zooms 1.3 times.
  - `test_check_catches_a_globe_over_the_headline`
  - `test_ocean_highlight_fades_out_toward_its_edge`
  - `test_lines_stay_out_of_the_counter_number`
  - `test_counter_cuts_apply_only_while_the_counter_shows`: the owed regression test.
  - `test_subjects_and_trails_stay_inside_the_safe_frame`
  - `test_check_catches_a_subject_cut_by_the_frame_edge`
- Rewritten:
  - `test_calendar_counts_up_to_each_spoken_date` now reads the date each frame shows (`calendar_frames`), not the text events' start times.
  - The round 8 ocean straight-run test iterates the caps.
- The test-side frame readers (`calendar_frames`, `globe_extent`) are written apart from render's checks, so they act as an independent oracle.

## Decisions made
- **Globe: a window, not a cut.**
  - Cutting the globe's fills at the headline box would leave rectangular holes in the land and ocean.
  - Limiting the zoom alone cannot work: the zone between the headline and the captions is about 720 px tall, and the round 8 globe already fills it at R0.
  - Behind the headline there is no box: the mask is the plain background, outside the globe's outline.
- **Captions get the same rule as the headline:** the window ends at the caption band, so the zoom never reaches a caption. A mask box behind each caption would read as a caption box, which the owner removed in round 5.
- **Safe frame means X_RANGE, strictly.** I also tried "inside X_RANGE or wholly off frame", so a detail shot could crop other subjects out. It gained no zoom in either spec, so I kept the strict rule, which is also monotone for `pull_back`'s search.
- **Calendar flip:** the page lifts only part of the way (it must keep covering the next date). The flip now reads as the page edge lifting, then the next date showing. A full turn would need a squashed or half-covered date in some frames.
- **Commit trailer:** the task asked for `Co-Authored-By: Claude Sonnet 5.5`, and the commits use it. This session's system instruction named Opus 5.5.

## Tried and abandoned
- "Wholly off frame is fine" for subjects in zoomed shots: no zoom gained in these specs, and it makes `clear` non-monotone, so cameras could pop. Reverted.
- Checking the globe window before each scene's frame loop: it fired first in two older check-catches tests (caption and headline moved onto a subject in a globe scene). It now runs after the loop, so those keep their own messages.

## Known risks
- **Zoom is much smaller (owner decision).** The safe-frame rule trades zoom for whole subjects. Max zoom per shot, dry, round 8 then round 9:
  - PA 1 detail: 1.43, now 1.04
  - PA 2 detail: 1.39, now 1.05 (follow keeps 1.39)
  - PA 4 detail: 1.43, now 1.03
  - PA 5 follow: 1.33, now 1.22
  - PA 6 follow: 1.6, now 1.15; detail: 2.4, now 1.05
  - B 3 detail: 1.83, now 1.03
  - B 2 detail: 1.19, now 1.14
  - every other shot: unchanged, about 1.0 to 1.1

  The camera now moves less. That matters given the M1 "too static" note. If the owner wants the zooms back, a detail shot could frame a member's whole group, or the rule could allow cropping a subject wholly out with a pan that pushes it out. Neither is built.
- **Not verified locally** (no FFmpeg or libass):
  - the mask's hole relies on the opposite winding of its two subpaths (the frame clockwise, the window counter-clockwise), which works under both fill rules, but it is unseen;
  - `\blur` on large drawings (the zoomed caps) may cost render time;
  - the lift is one or two frames per step.
- **Dry timings are not CI timings.** Calendar placements in the dry run: B 1 1997 at scale 0.7, B 6 2005 at 1.0, PA 5 December 2013 at 1.0. CI may differ; a skip shows in `results.json` `calendars`.
- **Trails are shorter:** PA trail_px is 245 to 256 (sliders stop 30 px inside 990, not 1050).
- The globe window in a counter scene whose counter shows during the globe is small (coverage scene 0: about 226 px). No real spec has this yet.

## Next step
1. The owner pushes (see Status) on a Flux day.
2. In the CI mp4s, at 30 fps, check frame by frame:
   - **1, calendar:**
     - B scene 1, 2.4 to 2.8 s, every frame (round 8 strobed 1995, blank, 1996, blank, 1997). Expect a date in every frame, the page edge lifting.
     - B scene 6: the 2005 flip in the half second before the word.
     - PA scene 5, 45.8 to 46.7 s, every frame (JUNE to DECEMBER).
   - **2, globe:**
     - B scene 1, the whole globe (about 8.5 to 12 s), especially 10.2 to 10.6 s;
     - PA scene 1, about 7.5 to 11 s, especially 9.8 to 10.4 s.

     Expect the headline untouched, a round outline and the land zooming inside it.
   - **3, ocean:** B scene 1 at the highlight (about 9.9 s) and at full zoom (about 11.5 s). Expect a soft glow fading out from the middle, no hard disc edge.
   - **4:**
     - PA scene 6, 52 to 70 s: no ice line through "224 m", and both rocks whole inside the frame.
     - PA scene 5, about 50.6 s: the trails end inside the frame.
     - The PA 1, 2, 4 and 6 detail shots: judge whether the smaller zoom is acceptable (owner decision, see Known risks).
3. Owner decisions: the zoom trade-off. Round 8's open items are still open: sample scene 5's accent flags.

## Docs
- Owed at close-out:
  - CLAUDE.md Status and `orchestrator.md` (round 9 built, push pending);
  - lessons.md: the 2026-12-07 calendar strobe entry's "Fix" and "Test added" lines now read: round 9 lifts the outgoing page with its date over the incoming one; `test_calendar_shows_a_readable_date_in_every_frame` and the frame-level `check_calendars`. The 2026-12-07 cut-box timing entry's "Test added" is now `test_counter_cuts_apply_only_while_the_counter_shows`.
  - lessons.md, one new entry: a rule checked only at the home camera (sliders stopping at the frame edge) broke under zoom. Every placement rule is checked through every camera, and a slider's room is the safe range, not the frame.
- None else.

## Evidence
- Tests written first. The first run before any code: 25 failed, 8 passed. Failures on behaviour:
  - calendar: "1997: 1989 half covered at 3.03s" and "shows ()";
  - globe: "the globe (178, 448, 902, 1172) meets text (348, 366, 623, 467) at 6.73s" (B) and "(128, 398, 952, 1222) meets (159, 324, 812, 425) at 9.73s" (PA);
  - ocean: "no soft highlight at frame 262";
  - number: "paint-demo: a line crosses number (395, 454, 684, 666) at 18.28s";
  - safe frame: "paint-demo scene 1: ridge (27, ...) at 4.63s" and "sample-65s scene 1: ship (88.1, ...) at 1.67s";
  - check-catches for the calendar and the globe: AttributeError at first (the new layer constants did not exist yet), then "DID NOT RAISE";
  - frame edge check-catches: "DID NOT RAISE".
- Owed `cuts_at` regression test: it passes on the label rule, which already existed. Shown to bite by mutation: with `cuts_at` returning the counter cuts at every time, all 4 cases fail ("a counter cut at 13.44s", "at 11.76s"); reverted.
- `pytest -q spike/toon/test_overlays.py`: 98 passed, about 202 s.
- `ruff check` and `ruff format --check` on render.py, globe.py and test_overlays.py: clean.
- Dry run `python -m spike.toon.render out/dry-r9 --dry`:
  - before the freeze commit, PA and B pass every check (coverage included) and only the freeze diff fails;
  - after the freeze commit: exit 0 with freeze ok.
- Zoom table from a diagnostic over the built scenes, round 8 (354595b) against round 9.
- No FFmpeg or torch was installed, and Flux was not called.
