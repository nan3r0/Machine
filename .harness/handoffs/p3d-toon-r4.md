# Handoff: p3d-toon-r4 (Architect)

## Goal
Toon spike round 4, caption placement. This round follows the owner's feedback on run 47680699238:
1. Palette A for both videos. B and C stay in the code but are not rendered.
2. Word captions without the pill, in a band at the bottom that holds no art.
3. A check that no caption ever meets art, in every beat of every video, with the regression test written first.
4. If cheap: a bigger headline, and no overlap between the counter number and its "UP TO" label.

## Status
Done locally, awaiting the owner's push. Branch `spike/p3d-toon-r4`, made from `spike/p3d-toon-r3` (b05eb58).
- Code commit: 5d706d2.
- Then a second commit records `freeze.sha` = 5d706d2. The owner lifted the freeze for this round.

Push command (a fast-forward of `spike/p3d-toon`): `git push origin spike/p3d-toon-r4:spike/p3d-toon`

Flux: one paint serves both videos (paint-demo 4, sample-65s 8). The same day rules as round 3 apply: no Wednesday or Saturday, and no other Flux spend that UTC day.

## What changed (and why)
- **Caption band** (`spike/toon/render.py`):
  - The art zone is now `ART_TOP` 470 to `ART_BOTTOM` = `constants.CAPTION_BAND_TOP_PX` (1048).
  - Captions keep the production position (y 1240). The rule in `constants.py` already puts that as low as the platform safe zone allows, so the art moves up rather than the captions moving down.
  - These are all bounded to `ART_BOTTOM`, with one `LAYER_H` used by the numpy layer, the FFmpeg `-s` and the scale string:
    - the sprite layer;
    - every ASS drawing's `\clip`;
    - the camera clamp;
    - the ground lines and water lines;
    - the particles;
    - the ice sheet and its glints;
    - the globe background.
  - The layout was redrawn to fit:
    - `FOCUS` is the zone's middle;
    - horizon at 700, water at 740;
    - `GROUND_BAND` 800 to 970;
    - `SKY_Y` 690;
    - `BOX` 490 to 1030;
    - `PLACE_HEIGHT` about 0.85 of round 3's.
  - The globe's `R0` went from 360 to 270, so the disc fits the zone.
- **Captions**: `pill_captions` became `band_captions`. It keeps the restyle (PAL text, accent highlight) and drops the pill, the shadow pill and `pill_path`. There is no outline or shadow, since the band is bare background. The `pill` key is gone from `sprites.PALETTES`.
- **The checks**, which run in every render (dry and real) before FFmpeg:
  - `check_band`. Every caption box (measured width, two lines when wider than the safe zone, centred on the event's own `\pos`) must stay inside the safe zone. It must not meet any of these:
    - an under or over event's box (a drawing's clip, or a text's measured box: headline, counter, label, THEORY);
    - any shown sprite at any frame, through the real camera, with its shadow and crack piece, cut to the sprite layer.
  - `check_layout` runs in `build()` and in `coverage()`. At every frame, each instance as laid out (wide camera, with its shadow) must end above `ART_BOTTOM`, so no subject is cut by the band. A fall, a rise and a crack piece's drop count where the subject stands, since they enter or leave through the frame edge by design.
  - `statement()` asserts that the headline is never cut ("...") and stays above `ART_TOP`.
- **Regression test** `spike/toon/test_band.py`, run with `pytest spike/toon/test_band.py`:
  - both specs pass `check_band`;
  - a caption moved up to y 900 is caught, both by the ASS art and by the sprites alone;
  - the captions hold no drawing.
- **Palette and videos**:
  - `sample-65s.spec.json` has `"palette": "A"`.
  - `VIDEOS` is PA and B only.
  - `COMPARE_TAGS`, `side_by_side` and the compare block in `main` are deleted: with one palette, P_palettes.* has nothing to compare.
- **Headline**: `HEADLINE_SIZE` 76, one step up from production's 64. It goes through `diagram._statement` with the production minimum of 44 and two lines. `ART_TOP` moved from 450 to 470 to make room for a two-line headline at 76.
- **Counter**:
  - number at (540, 560), 170 px;
  - label at (540, 692), 44 px.
  - The number's baseline (about 621) now sits about 55 px above the label's cap top (about 677). In round 3 the gap was about 25 px, before the halo.
- `fill_box` measures only the art zone, so captions do not count. The `spans_500_1400` key is dropped: it can no longer be true.
- `preview.py` uses the band layout and no longer paints pills.

## Decisions made
- I used `CAPTION_BAND_TOP_PX` as the art bottom instead of a new number. Production already defines it as the line nothing of a card may cross.
- A zoomed shot (detail, follow) can still crop a sprite at the band edge. This is a camera frame edge and the check allows it. In the wide layout nothing reaches the band.
- Captions have no outline or shadow. Every palette's text colour contrasts with its background (A: 1A1A1A on F4F1EA).
- Commit trailer: I used `Co-Authored-By: Claude Opus 5.5`, the model that actually did the work, not the Sonnet trailer the task gave.

## Tried and abandoned
- First check run against the round 3 layout (the regression evidence): it failed on both specs with "caption meets art (0, 450, 1080, 1920)", because ground drawings were clipped to the frame bottom.
- `GROUND_BAND` 820 to 1010: the hero rock's shadow in paint-demo scene 2 reached y 1070. Changed to 800 to 970.
- The check applied to crack pieces: coverage scene 8's piece dropped through the band edge. A drop leaves through the frame edge by design, so the layout check now measures the subject where it stands.

## Known risks
- **Not verified locally** (no FFmpeg or libass):
  - how the band and plain captions look;
  - the `\clip` at y 1048 on ripples, rings and the globe during its zoom: a hard cut line over empty background;
  - the 76 px headline;
  - the counter gap;
  - the FFmpeg layer size (`LAYER_H` x 1080).

  The preview ignores `\clip`, so its ground lines and globe run below the band. libass clips them.
- **Art behind the counter in counter scenes** (not fixed, not cheap):
  - In paint-demo scenes 2 and 6, the rock on a detail or follow shot rises behind the "UP TO" label (seen in the local preview at 16.5 s and 22.7 s).
  - The ship's mast in sample-65s scene 2 is still not kept below `COUNTER_CLEAR_Y`.
  - A fix needs either a camera limit in counter scenes or a top cap on every member. That is the next look round, not this one.
- **Smaller art**: the art zone is 578 px tall (it was about 1,470 with ground to the bottom). Counter scenes leave 318 px for art, so the droplet grid (sample-65s scene 7) gets small.
- **Rise**: an in-water rise now enters through the band edge, not the frame bottom.
- **Sprites**: still unknown until the push. The local check used the round 3 CI-keyed sprites (hydrophone and submarine dropped) and passed.

## Hydrophone (not in scope; findings only)
`logs/B.log` in the run 47680699238 artifact is empty, so the facts below come from `results.json`.

Hydrophone (`4689330314264a8b9a389397.jpg`, painted this run, no paint flags) failed the key check:
- `border_opaque_px` 200: the subject touches the image border, probably a cable running off the edge;
- `opaque_share` 0.035;
- `residue_share` 0.018;
- `rim_ink` 0.86.

It was dropped from scenes 1, 2, 4 and 5.

The submarine also failed:
- `rim_ink` 0.386, with `border_opaque_px` 0 and `opaque_share` 0.066;
- dropped from scene 3.

## Next step
1. The owner pushes (see Status) and checks:
   - `PA.mp4`, `PA_shots.png`, `B.mp4`, `B_shots.png` and the strips: captions as plain text below all art, the empty band, the headline size and the counter gap;
   - `results.json`: `freeze.ok`, per-video `sync_ok`, `budget_share` and `dropped`.
2. A later task: the counter-scene art overlap, the hydrophone and submarine key failures, and the 8 synthetic fallbacks.

## Docs
- Owed at close-out: the CLAUDE.md Status and `orchestrator.md` (round 4 built, push pending), and the backlog row for the toon look.
- lessons.md: a caption-safe band has to be enforced by a check in the build, not by constants alone. Round 3's art ran to the frame bottom under the captions with every dry check green.
- None else.

## Evidence
- `pytest spike/toon/test_band.py`: 4 passed. Before the layout change, the two spec cases failed (see Tried and abandoned).
- `python -m spike.toon.render out/dry-r4 --dry`: every check passes.
  - PA, palette A: 4,714 under and 3,517 over events, dry layer 43.1 ms a frame, longest shot 3.4 s.
  - B, palette A: 376 under and 1,934 over events, dry layer 52.2 ms a frame.
  - Coverage: 13 scenes and 8,772 events, with `check_layout` on every scene.
- `check_band` with the round 3 CI-keyed real sprites (a local script, artifact path passed as an argument): both specs pass.
- Previews viewed: `out/pv4_PA.png` and `out/pv4_B.png`, with the keyed sprites.
- `freeze_report()` after writing `freeze.sha`: ok, with an empty diff.
- `ruff format` and `ruff check` on the five changed spike files: clean.
- No FFmpeg, no torch, no Flux calls locally.
