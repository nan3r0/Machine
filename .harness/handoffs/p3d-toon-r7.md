# Handoff: p3d-toon-r7 (Architect)

## Goal
Toon spike round 7, after the owner's review of run 47713565767. Four fixes, each a shared-renderer rule for both specs, never a per-spec patch (lessons.md, 2026-12-06):
1. Headline collisions: in sample-65s scenes 1, 4 and 5 the ship sat under the headline.
2. Oversized hero: the hydrophone dominated scenes 1 and 4, stacked under the ship.
3. Scene 6's ice shard (the crack piece) fell onto the caption "No".
4. Wind and ground lines cut through the counter label and the theory headline in paint-demo.

## Status
Done locally, awaiting the owner's push. Branch `spike/p3d-toon-r7`, made from `spike/p3d-toon-r6` (91c8674).
- Code commits: 368b3ee (items 1 to 4), then 89f4d78 (ice edges as cut lines, found in a check after the first commit).
- 0168a9f recorded `freeze.sha` = 368b3ee. A final commit records `freeze.sha` = 89f4d78 with this handoff. The dry run after it exits 0, freeze ok.

Push command (a fast-forward of `spike/p3d-toon`): `git push origin spike/p3d-toon-r7:spike/p3d-toon`

Flux cost: none. No cast prompt changed, so every sprite comes from the cache.

## What changed (and why)
All changes are in `spike/toon/` (render.py, sprites.py, test_overlays.py).

- **Root cause of items 1 and 2.** The bad frames were zoomed shots, not the home layout. At home the ship sat at y 542 to 749. The z 1.92 detail on the hydrophone moved it to y 40 to 469, under the headline, and grew the hydrophone to 856 x 679 px. `Scene.clear` checked only the captions and the counter zone, so `pull_back` let the zoom through.
- **Headline (item 1):**
  - Each scene keeps its headline events (`statement`) and their boxes (`text_rects`, real line count and font size).
  - With no counter, the subject zone starts `HEAD_GAP` 30 px under the headline box. This replaces the fixed `HERO_TOP` 490. A one-line headline starts the zone at about 456, a two-line one at about 497.
  - `clear` now rejects any frame where a subject's silhouette (body plus crack piece) meets a headline box, or where the waterline runs through a box the lines stop at. `pull_back` limits the zoom.
  - `check_overlays` takes the headline lines from `over.ass` and checks every subject's full silhouette against them at every frame.
- **Cap and side by side (item 2):**
  - `SUBJECT_MAX_H` = 0.3 x (FIT_BOTTOM - HEADLINE_BOTTOM), about 210 px. `SUBJECT_MAX_W` = 0.6 x the layout width, 540 px.
  - In a scene of two or more cast ids, `layout` caps every instance at these values. `framed` also caps a detail or follow zoom, so its target never grows past them on screen.
  - New `spans`: a scene of exactly two members puts them side by side. Each gets a share of the width by count x aspect, and a slider takes the right.
  - B scenes 1, 4 and 5: ship about 524 x 210 on the left, hydrophone 264 x 210 on the right, under the surface. Before: ship 518 x 207 over a 444 x 353 hydrophone, and 856 x 679 when zoomed.
- **Ice shard (item 3):**
  - Cause: `body_rect` leaves the crack piece out, so the caption check never saw it. With the keyed iceberg (400 px tall), a drop of 1.1 x height put the piece at y 1469.
  - New `piece_rect` and `silhouette`. `Scene._limit_drops` sets `Member.drop_max` so that the fully tilted piece ends at `FIT_BOTTOM` at the home camera.
  - `crack_moving` now keys on tilt progress, so a shorter drop does not shake the camera forever.
  - The caption check: in a wide shot, a subject that can move during its beat (`can_move`: any motion but still, or a slider) is checked with its whole silhouette, not only the centre box. Other shots keep the centre-box rule.
  - New `Scene.shot_at(k)` maps a frame to its shot with `frame_spans`' rounding.
- **Lines through labels (item 4):**
  - `cut_band` became `cut(pts, rects)`, a Liang-Barsky cut against a list of boxes.
  - Each scene's `cuts` holds the caption band (full width, as in round 6) plus the headline boxes and the counter label box, each padded by `LINE_CLEAR`.
  - Every ground line, wind streak and outlined ring goes through it. The boxes are static for the whole scene, so no gap flashes when the label appears.
  - `check_lines` now takes named boxes and checks captions, headlines and labels.
  - Ice (89f4d78): the sheet's border redrew the horizon through PA scene 6's label ("TRAVELED AS FAR AS"), and cracks and glints crossed the headline in PA scene 4's zooms. `check_lines` never read those layers, so the first commit's checks missed it.
    - The ice fills now have no border.
    - Their edges, the cracks and the glints are stroked lines on a new layer `U_ICE_LINE` (5; `U_TRAIL` moves to 6), cut at the same boxes.
    - `check_lines` reads that layer. This also ends round 6's known risk of panel edges running through the captions.
- **Tests** (`test_overlays.py`, 49 cases):
  - A fourth case, `REAL_ASPECT`, gives the iceberg, hydrophone and ship blobs with the keyed sprites' width per unit of height. The glyph iceberg is 7:1, so the shard bug could not show with glyphs.
  - New tests (the ice one came with 89f4d78):
    - no subject meets the headline in any frame, and the zone starts at least 20 px under it;
    - the check catches a headline over a subject;
    - lines stay out of the headline and label boxes;
    - ice fills have no border, and the ice lines sit on `U_ICE_LINE`;
    - the check catches a line through a headline;
    - subjects in two-id scenes stay within the cap, zoom included, and stand side by side;
    - moving subjects keep their whole silhouette off the captions in wide shots;
    - the check catches a caption on a moving subject's edge.

## Decisions made
- **Side by side only for exactly two members.** B scene 3 (submarine, whale, squid, creature) stays stacked. Four columns in 900 px would make every member 50 to 165 px tall, against 88 to 216 now. Its members are still capped (the submarine drops from 856 to 540 px wide). The owner wrote "2 or more", so this is a deviation to confirm.
- **The cap applies to scenes of two or more ids only.** A lone hero (PA scene 2's rock, the CI-case ship alone in B scene 2) keeps round 6's fill. A uniform cap would break the owner's round 6 fill rule, which needs about 0.7 of a 389 px counter zone.
- **The zoom cap holds only the shot's target.** Another member may grow past the cap when it is partly off frame during a zoom on a smaller one. A cap on every visible member would rule out zoom in any scene with a member at the cap.
- **A falling subject still enters through the headline.** `shown_subjects` exempts subjects entering from off frame. No spec uses "fall", but `coverage()` does.
- **Fill test.** `test_subjects_fill_...` runs on the three glyph cases, not on `REAL_ASPECT`. A lone keyed-aspect iceberg stops at `FIT_SIZE_MAX`: 0.53 of the height and 640 px wide, the same as in round 6's render, which the owner saw. Raising it would leave the shard almost no room to drop.
- Commit trailer: Sonnet 5.5, as the task asked. The work was done by Opus 5.5.

## Tried and abandoned
- Columns weighted by count x aspect for all multi-member scenes: B scene 3 collapsed to about 77 px subjects. Kept for two members only.
- A region-relative cap (a share of each scene's own zone): it shrank counter-scene subjects to about 97 px and broke the fill rule. Switched to a fixed px cap.

## Known risks
- **Not verified locally** (no FFmpeg or libass): the real cut ends at the headline and label, and the final look. Previews (`spike.toon.preview` with the r6 keyed sprites) draw text as boxes.
- **Dry timings are not CI timings.** Shots differ in CI, but every rule is enforced by construction (`layout`, `framed`, `clear`/`pull_back`, `_limit_drops`), and `build` plus `check_overlays` passed with the r6 keyed sprites for both specs.
- **Less camera life in two-id scenes.** A subject at the cap gets no zoom: B scenes 1, 4 and 5 detail shots now stay near z 1.0. The knob is a lower layout cap than the zoom cap.
- **Smaller subjects in PA scenes 1 and 4.** The ridge or camera sits beside the rocks: PA 1's ridge is now 336 x 117 (was 596 x 207), and PA 4's rocks are 111 px (was 135). The owner asked for larger subjects in round 6. Watch this in review.
- **Calendar (reported, not changed):** the page spans y 475 to 725 under the headline. With a one-line headline the zone now starts at about 456, so subjects can sit higher behind the page. B scene 1's ship (616 to 826) is partly behind the 1997 page, as in round 6. The page draws over the subjects.
- **Globe:** no change seen.

## Next step
1. The owner pushes (see Status).
2. In the CI artifact, check:
   - B scenes 1, 4 and 5: the ship is clear of the headline, and the hydrophone sits beside it at a sensor's size;
   - B scene 6: the shard stays above the captions;
   - PA scenes 3 and 5: lines stop at "STRONG WINDS?" and at the label;
   - PA scenes 1 and 4: the sizes.
3. The owner decides on stacking in B scene 3 and on the static detail shots.

## Docs
- Owed at close-out:
  - CLAUDE.md Status and `orchestrator.md` (round 7 built, push pending);
  - the backlog row for the toon look;
  - lessons.md: the glyph fixture hid a real-sprite bug (iceberg aspect 7 vs 1.6). Test layout rules with sprites of the real aspect.
- None else.

## Evidence
- `pytest spike/toon/test_overlays.py`: 50 passed.
  - Before the code change, 20 failed. Most of those failures were `AttributeError` on the new names, so each fix was also mutated back out on the final code, one at a time:
    - headline clause removed from `clear`: 3 headline cases fail;
    - drop limit removed: the `REAL_ASPECT` moving-silhouette case fails;
    - cuts reduced to the caption band: 2 line cases fail;
    - layout cap removed: 3 cap cases fail.
- Ice lines against the headline and label boxes (paint-demo, check tolerance): 0 crossings. Before 89f4d78, the border and crack strokes crossed them (308 hits on the fill layers).
- Round 6's fill rule with the keyed sprites: every non-grid scene passes, except B scene 6 (the lone iceberg, 0.53 high and 638 wide, as in round 6).
  - PA 1: 0.65 high, 951 wide. PA 4: 0.71, 956. B 1, 4 and 5: about 0.6 high and 844 wide.
- `ruff check` and `ruff format --check` on render.py, sprites.py and test_overlays.py: clean.
- `build` plus `check_overlays` with the r6 keyed sprites (`keyed/` from run 47713565767): both specs pass.
- Dry run `python -m spike.toon.render out/dry-r7 --dry`:
  - PA and B pass every check; coverage: 13 scenes;
  - before each freeze commit only the freeze diff failed. After the final one it exits 0 with freeze ok.
- Previews viewed with keyed sprites:
  - B at 3, 5.5, 16, 24, 32, 37 and 50 s;
  - PA at 3, 6, 18, 27, 36, 50 and 58 s.
- No FFmpeg or torch was installed, and Flux was not called.
