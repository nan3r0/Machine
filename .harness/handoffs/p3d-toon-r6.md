# Handoff: p3d-toon-r6 (Architect)

## Goal
Toon spike round 6, after the owner's review of run 47701762458. Five fixes, each a shared-renderer rule for both specs (paint-demo and sample-65s), never a per-spec patch:
1. Wave and other backdrop lines cross the word captions.
2. The lower part of the frame is empty, and subjects are small.
3. The droplet grid is small.
4. The hydrophone and submarine sprites fail the key check.
5. Captions sit close to subjects.

## Status
Done locally, awaiting the owner's push. Branch `spike/p3d-toon-r6`, made from `spike/p3d-toon-r5` (25df5e9).
- Code commit: 2a93f3f.
- Freeze commit ec9597d recorded `freeze.sha` = 2a93f3f, as rounds 3 to 5 did. The owner lifted the freeze for this round.
- Grid counter row, the owner's decision on item 3: code commit 674b0099.
- A final commit records `freeze.sha` = 674b0099. The dry run after it exits 0, with freeze ok and an empty diff.

Push command (a fast-forward of `spike/p3d-toon`): `git push origin spike/p3d-toon-r6:spike/p3d-toon`

Flux cost: one call. Only the hydrophone prompt changed, so only it repaints; every other sprite, the submarine included, comes from the cache. The Flux day rules from round 3 still apply.

## What changed (and why)
All changes are in `spike/toon/`.

- **Lines out of the captions (item 1)**, render.py:
  - `CAPTION_BAND` is the screen band that holds every caption (two-line captions included), plus `LINE_CLEAR` 10 px either side.
  - `cut_band` cuts any screen polyline exactly at that band. `lines_path` and the new `rings_path` both go through it.
  - Covered: ground lines of every kind (waves, cracks, dashes, the horizon), wind streaks, and outlined ellipses (ripples, bubbles, the spread rings). Ellipses are now drawn as closed 24-point stroked polylines instead of ASS outlines, so they can be cut. Glow rings follow the same path.
  - The water body stays: waves run above the band and on below it to the frame bottom. One static band means the gap does not jump as captions change.
  - Not cut: filled dots (snow, dust, splash drops), the ice sheet and its panel edges, trails, and subjects.
- **Check**: `check_lines`, called at the end of `check_overlays`, so it runs in the dry run, the real run and `coverage()`.
  - Every U_GROUND, O_PART and O_RING line event (no bezier fill, or an outline) is tested against the captions shown at the same time. Each polygon edge is tested with Liang-Barsky, so a long segment with both ends outside a caption is still caught. The allowance is `LINE_ALLOW` 4 px.
  - In water scenes, the sprite layer's surface row is checked too, at every frame.
  - With the cut disabled, the check fails on both specs at 0.00 s (waves through the first caption). This is round 5's behaviour.
- **Fill and centre (items 2 and 5)**:
  - `Scene.fit` now grows the layout as well as shrinking it. It aims at `FIT_FILL` 0.85 of the region's height, with PLACE_HEIGHT x up to `FIT_SIZE_MAX` 2.0, and width caps can stop the growth. It then centres the group in the region through the home camera.
  - The region now ends at `FIT_BOTTOM` = `CAPTION_TOP` - `SUBJECT_GAP` 40, which is 1169. Round 5 used `SUBJECT_BOTTOM` 1200, 9 px over a two-line caption.
  - The size never goes under `FIT_SIZE_MIN` 0.5.
    - Without that floor, a sky-plus-ground group in coverage shrank to 18 px subjects, because the places are fixed and keep the group tall. `check_camera` then failed with "follow on a still subject".
    - Fit also stops once a size step no longer moves the extent.
    - A group still taller than the region keeps its top on the region's top (round 5's rule). Any other group is centred.
  - `COUNTER_ZONE` now starts at the frame top, not at `COUNTER_POS[1]` - 120.
    - The count-up `\move` puts the number's box up to y 426, and a coverage ship sat between 426 and 440. `Scene.clear` called that clear, while `check_overlays` failed it. A pre-existing mismatch, exposed by the new layout.
  - World geometry, `FOCUS`, the globe and the calendar are unchanged. Water and ground move with the subjects through the camera.
- **Grid (item 3)**:
  - Each droplet icon fills `GRID_ICON` 0.88 of its cell (it was 0.78) and is centred in the cell.
  - Owner decision, taken after the first report: in every grid scene the counter label sits beside the number on the number's row, not under it.
    - `Scene._counter_row` places the two `ROW_GAP` 40 px apart, halos counted, as a pair centred in the safe zone (x 54 to 918). The label is fitted to the room left beside the number.
    - The grid's top line becomes `GRID_COUNTER_CLEAR_Y` (the number's box with its halo, plus `GRID_GAP` 10), which is 682 instead of 740.
    - The grid frame grows from 446 to 503 px, wide and high (+13%).
    - Counter scenes without a grid keep the label under the number.
  - `Scene.clear` now keeps counter-scene subjects out of the frame top down to the scene's own top line. This replaces the `COUNTER_ZONE` constant, with the same zone for non-grid scenes.
- **Key (item 4)**:
  - `sprites.key` measures `residue_share` only inside the opaque rim (`erode(opaque, 2)`).
  - The rim is what `rim_ink` already checks. The new cases `edge_fringe` (passes) and `tinted_pocket` (fails) in `key_check.cases()` pin the behaviour.
  - Alpha is unchanged.
  - New hydrophone prompt (spec only): "a short chunky metal underwater sound sensor tube with a ribbed end cap, side view, a third of the image wide, no rope". It does not use the word "microphone".
- **Tests** (`test_overlays.py`, now 29 cases):
  - a line or ring through a caption is caught;
  - subjects are centred between the top line and the captions, end at least 30 px over `CAPTION_TOP`, and fill 0.7 of the height or 0.75 of the frame width (counting a slider's room). Checked for both specs and for the CI case with the hydrophone and submarine dropped;
  - the counter-scene ship alone is at least 1.3 x round 5's 200 px;
  - droplets fill at least 0.85 of their cell, and the grid is at least 490 px wide;
  - in a grid scene the label sits on the number's row, inside the safe zone, clear of the number, with the grid under both; other counter scenes keep the label at `COUNTER_LABEL_POS`;
  - every `key_check` case is now a pytest case.

## Decisions made
- **Item 4, the submarine's real failure.** It was not rim ink: 0.386 is above the 0.2 minimum and passes. It was `residue_share` 0.0138, over `RESIDUE_MAX` 0.01. The hydrophone also had residue 0.0182 besides its 200 border pixels.
  - Cause: a 4:2:0 JPEG decoded with nearest chroma upsampling (as FFmpeg does in CI) smears the key 1 to 2 px into every edge.
  - A Pillow decode with simulated nearest upsampling reproduces CI: hydrophone border 200, submarine residue 0.0176.
  - Erosion shows 98 to 100% of that residue sits on the 2 px rim. A prompt cannot fix that.
  - So the residue check moved inside the rim, which is a justified, tested change to the check:
    - a key-tinted pocket inside a subject still fails (`tinted_pocket`);
    - an unkeyed card still fails (`white_card_on_green`, through rim_ink, border and opaque share, none of which changed);
    - a subject cut by the edge still fails (`blob_touching_edge`).
  - With it, the cached submarine JPEG passes (residue 0.0 on both decodes), so its prompt is unchanged and it costs no Flux call.
  - Every other cached sprite still passes under the simulated decode.
- **The hydrophone does need a repaint.** Its rope runs off the top edge (border pixels), a real cut subject.
  - Its opaque share of 0.035 is just above the 0.03 floor, so the prompt asks for a chunky tube a third of the image wide, not a "small" one.
- **One fixed band, not a knockout per caption.** A gap that moved with each caption would flash every second.
- **Item 3.** The grid is bound vertically. With the label under the number, there were about 470 px between the label (bottom about 731) and the captions (1209) for 10 rows, so the frame stayed about 446 px wide.
  - The owner chose to put the label beside the number in grid scenes. The frame is now 503 px.
  - The pair is centred on the safe zone (x 486), not on the grid (x 540), because the safe zone's right edge is 918. In the preview the row sits about 54 px left of the grid's centre.
- **Counter-scene ship with hydrophones present.** In B scene 2 the hydrophones lead the scene (every beat is theirs), and the ship above them now fits inside the region: 113 px tall. Round 5 drew it 151 px tall, but its group ran to y 1208, on the captions. The ship-only case the owner saw grows from 200 to 315 px.
- Commit trailer: Sonnet 5.5, as the task asked. The work was done by Opus 5.5.

## Tried and abandoned
- A full-width band cut was chosen over cutting only inside `CAPTION_ZONE`'s x range, which would leave short wave stubs at the frame's sides.
- A test that the counter-scene ship grows with the hydrophones present was dropped. Their stack cannot grow inside the region; see Decisions.
- A per-polygon loop in the line check made the suite run in 139 s. Testing all of an event's edges at once brings it to 59 s.

## Known risks
- **Not verified locally** (no FFmpeg or libass):
  - how the cut wave ends and the stroked rings look;
  - the real layer cost;
  - whether Flux draws the new hydrophone without a rope and with a margin. If it still touches the edge, the hydrophone falls back as in round 5, and the CI tests cover that case.
- The ice panel edges in PA scenes 4 and 6 still run through the captions. They are part of the ice body, not loose lines.
- Snow and dust dots still pass behind captions, as filled particles.
- Detail zoom has less room on subjects that now fill the region. `framed` caps the zoom at region height / subject height, so a hero at 0.85 fill zooms about 1.2x at most.
- The submarine is new on screen in B scene 3, an on_water theory ghost. Previewed with a locally keyed copy only.

## Next step
1. The owner pushes (see Status).
2. In the CI artifact, check:
   - `paint.calls` is 1 and the hydrophone is `ok`;
   - the submarine is `ok`;
   - waves stop above and below the captions in B scenes 1, 3, 5 and 6;
   - subjects are larger and lower, with a clear gap over the captions;
   - the grid icons;
   - `budget_share`.

## Docs
- Owed at close-out:
  - CLAUDE.md Status and `orchestrator.md` (round 6 built, push pending);
  - the backlog row for the toon look;
  - lessons.md: a key-check failure reported by the orchestrator named the wrong metric (rim ink, not residue). Read the failing field against the rule before planning a fix.
- None else.

## Evidence
- `pytest spike/toon/test_overlays.py`: 29 passed. The grid-row test and the 490 px grid width failed before the label move.
  - Before the code changes, 9 new or changed cases failed: the line catch, the grid icons, the fill and centre cases, the ship, and both new key cases.
- With `CAPTION_BAND` disabled (round 5's behaviour), `check_overlays` fails on both specs.
- Key, on the r5 cached JPEGs, Pillow decode plus simulated nearest chroma upsampling:
  - hydrophone: border 200, ok False (the rope);
  - submarine: residue 0.0, ok True;
  - all other cast sprites still pass.
- Dry run `python -m spike.toon.render out/dry-r6 --dry`: PA and B pass every check.
  - Coverage: 13 scenes, 8,544 events, layer 52.4 ms per frame (round 5: 74.6 dry).
  - Before the `freeze.sha` commit, only the freeze diff failed, as expected. Rerun after it: see Status.
- Item 5: at the home camera, every non-grid subject now ends at least 40 px over `CAPTION_TOP` 1209 and about 112 px over a one-line caption. In round 5 groups reached 1200 to 1208.
- Previews (`spike.toon.preview`, keyed r5 sprites plus a locally keyed submarine) were viewed:
  - B at 1.5, 16, 25, 31, 38, 47 and 60 s;
  - PA at 6, 18, 27, 40, 50 and 60 s.
- `ruff format` and `ruff check` on the four changed .py files: clean.
- No FFmpeg or torch was installed, and Flux was not called.
