# Handoff: p3d-toon-r5 (Architect)

## Goal
Toon spike round 5. This round follows the owner's review of run 47687390950. Seven fixes:
1. Art fills the whole frame, and captions are plain text over it.
2. Water subjects sit in the water.
3. A spoken year shows a calendar.
4. The globe is large and visibly zooms.
5. The droplet grid is large and centred.
6. Counter labels stay readable.
7. The black strip at the left edge.

## Status
Done locally, awaiting the owner's push. Branch `spike/p3d-toon-r5`, made from `spike/p3d-toon-r4` (0843f43).
- Code commit: bc2d9bf.
- A second commit records `freeze.sha` = bc2d9bf, as rounds 3 and 4 did. The owner lifted the freeze for this round.

Push command (a fast-forward of `spike/p3d-toon`): `git push origin spike/p3d-toon-r5:spike/p3d-toon`

The Flux day rules from round 3 still apply.

## What changed (and why)
All changes are in `spike/toon/`.

- **Full frame** (render.py):
  - `ART_TOP`, `ART_BOTTOM`, `LAYER_H` and `CLIP` are gone.
  - The sprite layer, the FFmpeg `-s` and the overlay (now `0:0`) cover 1080x1920.
  - Drawings have no `\clip`.
  - Waves and ice run to `WORLD_BOTTOM` (HEIGHT + 400). Ground marks and particles run to the frame bottom.
  - The globe background covers the whole frame.
  - Placement is back to round 3's: horizon 740, water 780, ground 880 to 1150, round 3 heights.
  - New y budget:
    - headline above `HEADLINE_BOTTOM` 470;
    - counter number and label above `COUNTER_CLEAR_Y` 740;
    - subjects above `SUBJECT_BOTTOM` 1200;
    - captions at `CAP_Y` 1324.
- **Captions**: `plain_captions` replaces `band_captions`.
  - It moves `\pos` from 1240 to 1324. That is as low as a two-line caption fits inside `SAFE_BOTTOM_PX` 1440; 48 of 167 captions wrap.
  - The text has a 4 px outline in `PAL["bg"]`, with no box.
  - The headline (5 px) and the counter label (3 px) get the same kind of outline.
- **Camera**:
  - `framed()` caps a detail or follow zoom so the subject fits the frame width and the subject region, with its centre on the region's middle. A hero rock is no longer cropped more than it must be.
  - `Scene.fit` picks each scene's home camera. It shrinks the layout if it is taller than the region, then shifts it into the region. For example, it moves the water down in counter scenes so the ship sits under the label.
  - `Scene.pull_back` eases any camera back toward home until `Scene.clear` holds. `clear` means no subject's centre box is in the caption zone and, in a counter scene, no subject is behind the number or the label.
  - Grid scenes always use the home camera.
- **Check** (`check_overlays` replaces `check_band` and `check_layout`). It runs in `render_video`, dry and real, and per scene in `coverage()`:
  - no `\clip`;
  - captions inside the safe zone;
  - at every caption frame, no caption box covers a shown subject's centre box, through the real camera;
  - in counter scenes, the number (both `\move` ends) never meets its label, and no subject is behind either.
  - A subject in its fall or rise entry is exempt.
- **Water** (item 2):
  - Root cause 1: `in_water` had its bottom at the surface + 0.42 h, so 58% of the body sat above the waterline.
  - Root cause 2: the whale was `on_water` in the spec.
  - Root cause 3: in round 4 the band clip cut the waves, and the surface too in zoomed shots. Wide shots had only two wave lines.
  - Root cause 4: a separate bug. A wide shot right after the globe shared the globe's camera run and drew no ground. Runs now split at the globe.
  - Now `in_water` sits fully under the surface (top at surface + 40), and the whale is `in_water`. Ship and submarine stay `on_water`.
- **Calendar** (item 3), with no spec field:
  - `cue_times` finds spoken years (a four-digit word from 1000 to 2099, so not "3,219"), plus a month named in the three words before.
  - A page under the headline (CAL_POS 540,600) flips 3 blank pages up over 0.45 s. The year shows on the year's word and holds for 2.2 s.
  - The page is cut short when a counter appears. If the counter is already showing, no page is drawn.
  - Spoken years: sample-65s 1997 and 2005; paint-demo "December 2013" (scene 5, before its counter).
- **Globe** (item 4): `R0` 270 to 360, `VIEW_HALF_PX` 380, and a new `MIN_ZOOM` 1.5.
  - The South Pacific is too big to frame, so the old zoom was clamped to 1 and the disc never grew.
  - The globe did appear in round 4. CI frames from 7.8 to 11.6 s show it.
- **Grid** (item 5):
  - Round 4 cut and off-centred the grid through auto detail, pull-out and follow beats on the first cell. That camera is now fixed.
  - The pitch comes from 740 to 1200 (45 px, so the grid is about 445 px wide; it was about 257).
  - Cells and icons are exactly centred.
- **Counter** (item 6): the label moves from 692 to 702, which clears the number's box with its halo. Subjects stay under it through fit, framed and pull_back, all checked.
- **Spec**: `sample-65s.spec.json` puts the whale `in_water`. `spec.schema.json` is unchanged.
- **Tests**: `test_band.py` is replaced by `test_overlays.py` (13 cases). The cases include the CI case where the hydrophone and submarine are dropped.
- **Other updates**:
  - `fill_box` measures between the headline and the caption zone.
  - The `bg_step` seam check is removed, because there is no layer seam now.
  - `preview.py` composites a full-frame layer.

## Decisions made
- No spec field for dates. Years are found in the narration, so the writer needs no change. Only the year is shown, plus the month if spoken. An ordinal day ("twentieth") is not parsed.
- Subject centres, not whole bodies, must stay clear of captions. That is the owner's "captions over the video". Ground, water and particles under captions are fine.
- Captions are not lowered past 1324. Lower, a two-line caption leaves the platform safe zone. This is a product limit; the owner's "plenty of space" is the 1440 to 1920 strip that platform UI covers.
- Commit trailer: Sonnet 5.5, as the task asked. The work was done by Opus 5.5.

## Tried and abandoned
- Test assertion "no calendar text equals 60 or 224": wrong. The counters show those numbers legitimately. It now asserts that the set of calendar pages equals the spoken years.
- The headline text alone matched the label "APART" in check_overlays. Labels are now taken only from the counter's start.

## Known risks
- **Not verified locally** (no FFmpeg or libass):
  - how the outlines look;
  - the real layer cost;
  - every visual detail. The preview ignores outline and blur.
- **Render cost**: the layer is 3.3 times taller than round 4's. The dry layer is 74.6 ms per frame (round 4: 43 and 52); coverage is 41.8 ms. Expect `budget_share` near 0.5 to 0.7 of `RENDER_BUDGET_S` 300 (round 4: 0.27 and 0.22). The fallback is `LAYER_DIV` 2.
- **Size**: in counter water scenes, fit makes the ship smaller and lower. The grid is still under half the frame width, because the counter above it and the captions below it bound it.
- **Calendar**: it overlays a subject's top briefly (the iceberg at 2005). Theory subjects stay faint grey by design (`PAL["ghost"]`); the owner called them "faint ghosts".
- **Left strip (item 7), not reproduced in pixels**:
  - A scan of every third frame of both round 4 mp4s, columns 0 to 39, found no column with more than 150 dark px (below 90).
  - The outer ice edges never enter the frame (dry check).
  - Likely sources:
    - the ship's stern, cut at the left edge in round 4's zoomed band shots, now capped by `framed`;
    - the designed gap that opens left of a shoved ice panel (seen at 56 s).
  - Owner: if it is still there in round 5, please send a timestamp.
- **Out of scope**: the hydrophone and submarine sprites still fail the key check (round 4 findings). The dry run and the tests cover the scenes without them.

## Next step
1. The owner pushes (see Status).
2. In the CI artifact, check:
   - in B: the waves under the ship, the whale and squid under the surface, the calendar at 1997 and 2005, the globe zoom on the South Pacific, the grid, and the ship under "APART";
   - in PA: the rocks under "UP TO" and "TRAVELED AS FAR AS", and the December 2013 page;
   - captions low and legible;
   - `budget_share`.

## Docs
- Owed at close-out:
  - CLAUDE.md Status and `orchestrator.md` (round 5 built, push pending);
  - the backlog row for the toon look;
  - lessons.md: a check written for one layout (band) has to be replaced when the layout changes, not loosened. Round 4's camera clamp and clip also hid the waves, which no check measured.
- None else.

## Evidence
- `pytest spike/toon/test_overlays.py`: 13 passed.
  - Run against round 4 code first (with the two renamed names aliased), 8 behaviour cases failed: the clip, the outline colour, the hydrophone and squid above the surface, waves stopping at y 947, globe radius 270, no 1997 page, and grid width 257.
- `python -m spike.toon.render out/dry-r5 --dry`: PA and B pass every check.
  - Freeze ok with an empty diff.
  - Coverage: 13 scenes, 8,609 events.
- Previews viewed at dry cue times, with the round 4 keyed sprites, hydrophone and submarine dropped:
  - B at 2 to 11.2, 14 to 31 and 36 to 62 s;
  - PA at 3 to 63.5 s.
- Item 7 scan: cv2 (already installed) read the round 4 mp4s. No FFmpeg or torch was installed, and no Flux was called.
- `ruff format` and `ruff check` on the four changed .py files: clean.
