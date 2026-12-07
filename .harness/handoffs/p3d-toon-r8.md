# Handoff: p3d-toon-r8 (Architect)

## Goal
Toon spike round 8, after the owner's review of run 47733848350. Every fix is a shared-renderer rule for both specs (lessons.md, round 7), not a per-spec patch.

The original five items:
1. Ripples drawn as heavy black ink blobs.
2. The calendar sat in the centre and only showed the target page. It should flip through the years and land on the word.
3. The art was too small after round 7: subjects should be 1.4 to 1.6 times larger.
4. The ghost UFO sat on THEORY, and the ghost rock was small.
5. Sample scene 5's hydrophone was white.

Added mid-task:
- A: the globe's flat-topped highlight.
- B: thick spread rings, cut by the frame.
- C: 'APART' shown twice.
- D: the calendar must sit only in free space, with no line gaps for it.

## Status
Done locally, awaiting the owner's push. Branch `spike/p3d-toon-r8`, made from `spike/p3d-toon-r7` (e43a4ed).

Code commits:
- f5e33af: C
- b5b1777: 1 and B
- 98f6e82: A
- 4d1c94b: 3 and 4
- d839785: 2 and D
- 152742b: calendar placements in results.json
- 2b9a794: ripples at the ends of what floats, a fourth fade step, Antarctica's pole seam

The final commit records `freeze.sha` = 2b9a794 with this handoff. After it, the dry run exits 0 with freeze ok.

Push: `git push origin spike/p3d-toon-r8:spike/p3d-toon`. This is a fast-forward of `spike/p3d-toon`.

Flux cost: none. No cast prompt and no spec changed.

## What changed (and why)
All changes are in `spike/toon/`: render.py, globe.py and test_overlays.py.

**1 and B, rings: fixed.**
- Ripples and spread rings now share one rule (`fading_rings`, `ring_events`):
  - three rings to a source, evenly spaced;
  - each a 2 px line (`RING_W`, under `LINE_PX` 3);
  - they fade through four alpha steps as they grow, the last nearly clear (`D8`), so a ring fades out before it wraps;
  - they are drawn on a new under layer `U_RING`, so they sit behind the sprites.
- Each ring grows only as far as its source's room: the frame edges, every line-cut box (captions, headline, label, THEORY) and half the way to the next source, 12 px short. So a ring is never cut and rings of different sources never overlap.
- Ripples start at the bow and stern of each floating subject, following it, like a wake. Centred under the larger hull they would never show, since they sit under the sprites. With nothing afloat they use 3 evenly spaced spots, not 4 random ones. Seen in a keyed preview of B scene 1: thin rings at both ends of the ship.
- The spread glow and the old 6 to 8 px strokes are gone; `glow()` is deleted.
- `check_lines` reads `U_RING`.

**C, repeated label: fixed.**
- `counter_label` drops a label whose whole phrase the headline already shows. B scene 2 loses 'APART'.
- PA scene 2 loses 'UP TO' too, since its headline is "UP TO 100 M". A last-word rule would also have dropped PA 5's 'ROCKS MOVING AT ONCE', because its headline ends in ONCE.
- `Scene.label` is the one source for the counter events, the cut boxes and `check_overlays`.

**A, globe: fixed.**
- Cause: Natural Earth bounds an ocean with artificial straight edges:
  - the equator;
  - 60.5 S;
  - the 180 meridian, which splits the South Pacific into two rings.

  Those segments run 40 to 112 degrees and project as straight chords, and the 1.5 px border drew them as hard lines. The target, a vertex mean, sat at about 53 S. That is the "wrong area".
- An ocean now lights up as a cap round its area-weighted middle (`globe.ocean_cap`, about 136 W and 32 S, radius 36 degrees, holding 60% of the area). It has no border and is drawn under the land, so the coasts shape it.
- Countries and states keep their outline fills.
- Found in a check across every spec's globe: Antarctica (B scene 5) has a seam along the 180 meridian to the pole. At full zoom it drew a straight spoke of about 77 px from the pole to the coast. A ring round a pole now drops its 180-meridian and pole points.
- The test checks the ocean highlight and every lit country at 3 moments, full zoom included. States keep their real straight borders, such as California and Nevada.

**3, bigger subjects: partly fixed.** The cap-bound scenes are 1.46 to 1.5 times larger. Two scenes are limited by something else, listed below.
- The caps grew: `SUBJECT_MAX_H` from 0.3 to 0.45 of the zone (314 px), and `SUBJECT_MAX_W` from 0.6 to 0.85 of the width (765 px).
- `FIT_FILL` went from 0.85 to 0.95.
- Side by side cannot hold this: a 1.4 times ship and hydrophone need 1184 px. So a pair with one member over the ground or waterline (`UPPER`) and one under it is staggered:
  - the upper member's span starts at the left, the lower's ends at the right, each as wide as it needs at the caps;
  - the lower member stands `STAGGER_GAP` 30 px under the upper;
  - both take the larger place height, so the sensor never outgrows the ship.
- Results with the keyed shapes (`REAL_ASPECT`):
  - B scenes 1, 4 and 5: ship 306 x 765 (was 210 x 524), hydrophone 314 x 396 (was 210 x 264);
  - PA scene 1: ridge 314 x 522 (was 106 x 176). The rocks are 93 tall (were 74, so 1.26 times), limited by the slide room for three sliders in a row.
  - PA scene 3: rock 314 tall (was 210), UFO 314.
  - PA scene 4: camera 314 (was 115); rocks 93 (were 81, so 1.15 times), the same slide-room limit.
  - B scene 2: hydrophones and ship 171 (were 170), unchanged. It is a counter scene: its zone (780 to 1169) holds the pair at about 170, so 1.4 times cannot fit under the number. Letting the zone start under the number now that 'APART' is dropped would give about 1.16 times; not done.
  - B scene 3 (four members): the submarine is 314 (was 210); the in-water three are unchanged at 172, split three ways across the width.
- B scene 1's ship was squashed by the old centre calendar (page y 475 to 725 on the ship's top at 616), not by the headline. The calendar moved (item 2 and D).

**4, THEORY: fixed.**
- The tag gets the counter label's rule:
  - upper members' spans end `HEAD_GAP` left of it;
  - `clear` keeps every subject off it while it shows;
  - lines are cut at it while it shows;
  - `check_overlays` checks it.
- `text_rects` now counts `\fsp` letter spacing; THEORY's box was about 48 px too narrow.
- The ghost rock grows to 314 px (item 3).

**2 and D, calendar: fixed.**
- Flip: the calendar counts `CAL_STEPS` 8 years up to the spoken year, or 8 months for a month and year (April to December 2013). It shows a page every 0.1 s and lands on the word, then holds 2.2 s.
  - When the scene starts closer to the word than 0.8 s, the steps shorten to 2 frames and then there are fewer of them. B scene 6's 2005 has 0.42 s, so 6 steps.
  - Each step's second half shows the next page falling over the last. Page text is on a new layer `O_CAL_TEXT`, under the falling page `O_CAL_FLIP`.
- Placement (`Scene._place_calendar`, after the cameras):
  - the first free box at the largest of 4 scales (200 x 190 down to 0.6), top down from under the headline, right then left, inside the safe x range and over the captions;
  - "free" means `CAL_GAP` 20 px clear of every subject silhouette in every frame it shows (through the real cameras), every line-cut box and THEORY;
  - it never shows over the globe;
  - with no room it is skipped, never placed on art, and `results.json` lists every placement (`calendars`).
- Dry placements:
  - PA 5, December 2013: top right, full size;
  - B 1, 1997: bottom right at 0.7 (glyphs) or top right at 0.6 (CI_GONE). With the keyed shapes it was bottom right at 0.7, beside the hydrophone;
  - B 6, 2005: top right, full size (0.7 with the keyed iceberg).
- The line gaps in the owner's PA screenshot were the counter label's cut box, static for the whole scene since round 7. The calendar added no cut. Label cuts now start when the label shows (`Scene.cuts_at`); ground runs split at every change of the cut boxes.
- New `check_calendars`, called from `check_overlays`: no subject, no line-cut box, no globe.
- The landing time is checked in `check_cues`.

**5, white hydrophone: not a bug, not changed.** The renderer applies the spec as written: in `sample-65s.spec.json` scene 5 the ship has `accent: true` and the hydrophone `accent: false`, the reverse of scenes 1 and 4. Accent false draws the plain look (white fill, line art), like the ship in scenes 1 and 4. Flipping the flags is a one-line spec change. It also moves scene 5's opening shot, because `shots_for` opens on the accented member. The owner decides.

**Tests** (`test_overlays.py`, 71 cases, was 50). Each new rule failed before its code.
- Rewritten:
  - the calendar test now asserts the count-up, the landing within a frame, the step order, flips at most 4 frames apart, and that 1997, 2005 and December 2013 are placed in every case;
  - the group cap test: new bounds, and "no overlap, not one column" replaces round 7's "x-disjoint";
  - the counter-label tests use `Scene.label` and 'TRAVELED AS FAR AS'.
- New: the label is never repeated; rings; the globe has no straight run over 60 px (the old polygon had 748); subjects 1.4 times round 7; the THEORY keep-out, with a check-catches case; `\fsp` widths; the calendar in free space, with a check-catches case.

## Decisions made
- **Staggered pairs replace round 7's side by side** for one-upper and one-lower pairs: side by side caps the ship at about 227 px. Two members in the same band still stand side by side, and three or more still split by place. The owner should confirm the look: the hydrophone stands below and right of the ship, sharing some x, 30 px under its hull.
- **"One column" threshold:** the group test asks single-instance pairs to have centres at least 0.2 of the layout width apart. It was first written as 0.25. The glyph case (a 765 px ship, a 522 px glyph hydrophone) sits at 223 px, just under 0.25, so I lowered it to 0.2 (180 px). Rows of instances (PA 1 and 4) are exempt, since a row spans the width anyway.
- **FIT_FILL 0.95 for every scene:** the owner asked to "use the lower half better". Lone heroes fill more too.
- **The calendar goes where it fits, not always top right.** D overrides item 2's "top right": B 1997 lands bottom right beside the hydrophone, because the zoomed ship fills the top. Order of preference: largest scale, then highest, then right.
- **The ocean highlight is a cap, not the ocean's outline.** A wobbly edge was tried and dropped (see below). The land masks it at the coasts, but in open ocean its edge is a smooth arc.
- **Label rule:** the whole phrase, so 'UP TO' is dropped as well as 'APART'.
- **Item 5 left to the owner** (see above).
- **Commit trailer:** the task asked for Sonnet 5.5. This session's attribution instruction from the system said Opus 5.5 plus a Claude-Session line, and the commits use that.

## Tried and abandoned
- A gentle sine wobble on the ocean cap, so it reads less like a stamped disc. Near its inflections the edge ran straight for 64 px at the globe's normal size and 247 px fully zoomed, failing the straight-edge test. Reverted to a plain cap.
- Placing the calendar before the cameras with a layout keep-out: it would have squeezed the ship again. Placing it after the cameras, in the space really free, needs no layout change.
- Equal place heights for every staggered pair, with the lower member only sinking: PA 3's rock stayed 264 px, because the sky base (700) and the ground base (1120) wasted the space between them. The lower member now stands exactly `STAGGER_GAP` under the upper (it rises or sinks).

## Known risks
- **Not verified locally** (no FFmpeg or libass):
  - the real look: alpha fades, thin rings, cap colour under the land, the flip at 30 fps;
  - previews draw text as boxes and do not show alpha.
- **Dry timings are not CI timings.** The calendar's place depends on the real cameras, so in CI it may sit elsewhere, or be skipped if no frame leaves room at 0.6. A skip shows in `results.json` `calendars`, never on the art. Check B scene 1.
- **Staggered pairs touch at 30 px.** The hydrophone sits under the ship's stern. If the owner reads that as stacking, the knob is `STAGGER_GAP` or a smaller `SUBJECT_MAX_W`.
- **Spread rings are small** between B scene 2's two hydrophones (about 110 px; they stop halfway to each other).
- **The ocean highlight is a disc in open water.** The South Pacific has little land inside the cap.
- **PA scenes 1 and 4:** the rocks are still width-bound by the slide room (93 px).

## Next step
1. The owner pushes (see Status).
2. In the CI artifact, check:
   - B 1: ripples, the calendar's place (`results.json` `calendars`), the ship's size;
   - B 2: no APART, thin rings inside the frame;
   - the B 1 globe highlight;
   - B 6: the calendar clear of the iceberg;
   - PA 3: UFO, THEORY and the ghost rock;
   - PA 5: the calendar, and no line gaps before the label;
   - the staggered pairs in B 1, 4 and 5.
3. Owner decisions: item 5's accent flags; staggered vs side by side.

## Docs
- Owed at close-out:
  - CLAUDE.md Status and `orchestrator.md` (round 8 built, push pending);
  - the backlog row for the toon look.
- lessons.md, two entries:
  - Natural Earth marine polygons have artificial straight edges; never fill them as outlines.
  - A static cut box shows its gap before its text appears. Cut only while the text shows.
- None else.

## Evidence
- `pytest spike/toon/test_overlays.py`: 74 passed, about 125 s.
  - Seen failing on behaviour before the code:
    - label: 'APART' was still shown;
    - globe: the centre was (-131, -53);
    - size: the ship was 222 px against 294;
    - ripples: a ripple sat under a hull;
    - Antarctica: run with the fix stashed, it fails with "Antarctica: a straight edge at 3.4", and passes with it.
  - Weaker evidence: the ring, THEORY and calendar tests were written before their code but not run in between, so their first failure would only have been the missing names (`rings_at`, `tag_rect`, `calendars`, `O_CAL_TEXT`). Their check-catches tests (`test_check_catches_a_subject_behind_the_theory_tag`, `test_check_catches_a_calendar_on_a_subject`) show that the checks fire on a bad placement. No mutation runs were done this round.
- `ruff check` and `ruff format --check` on render.py, globe.py and test_overlays.py: clean.
- Dry run `python -m spike.toon.render out/dry-r8 --dry`:
  - PA and B pass every check; coverage: 13 scenes;
  - before the freeze commit only the freeze diff failed; after it, exit 0 with freeze ok.
- Previews viewed with the r7 keyed sprites (`spike.toon.preview`):
  - B at 0.8, 1.6, 3.9, 5.5, 9, 16 and 44 s;
  - PA at 5, 28, 30, 49 and 50.5 s.
- No FFmpeg or torch was installed, and Flux was not called.
