# Handoff: p3i-scenery (Phase 3i, wave 4)

## Goal
`scenery` in `pipeline/visuals/board/scenery/`: the seven sets (sea, seabed, land, ice, street, room, sky) as
marks, to the detail bar of the spike's seabed, each with a free box per station and a surface for the
channel's name.

## Status
done. `tests/visuals/board/test_scenery.py`: 81 passed. All seven sets are built, none is partial. No frame was
rendered by the implementer; the orchestrator later rendered all 7 sets at 1 and 3 stations, at the reveal and finished, and judged them fine.

## What changed
Only files under `pipeline/visuals/board/scenery/` (plus this handoff):
- `__init__.py`: `scenery()` validates, plans, runs the set's builder and assembles `Scenery`. `box` is the
  given box. Nothing is drawn at t <= 0 (depths are empty tuples); `ground` is the water line for `sea`, the
  box bottom for `sky`, else the line figures stand on.
- `kit.py`: the layout (`plan`), `Sketch` (collects steps, draws them on with `ink.draw_on` one after the
  other, depth by depth, fills shown once their outline is whole as in `props`), `Spot` (a place on the
  ground with local units, scale and mirror), `earth` (ground), `slab` (the surface that carries the name),
  `decorate` (one decor per margin, picked and mirrored by station, side and seed).
- `seabed.py` (the spike's seabed, weed, amphorae, coral, fish, without its ropes), `sea.py`, `land.py`,
  `ice.py`, `street.py`, `room.py`, `air.py` (sun, clouds, birds, ridges, and the sky set).

Layout, the same for every set and scaled from the box (for a 1080 x 1500 station: free box 454 x 645, from
32% to 75% of the box height; ground at 78%):
- the free box of each station is 42% of its width and 43% of the box height, 3% of the height above the
  ground line;
- outlined things go only in the margin beside each free box, in the band above the free boxes and below the
  ground line. Behind a free box there are plain fills only (sky, water, wall, far hills and skylines whose
  crest stays in the band);
- every moving thing keeps to a lane by construction: fish, clouds, birds, the car and the fin swing between
  two x values (`kit.swing`, the way it faces eases through zero at the turn); bubbles, smoke and snow loop in
  a fixed range; weed, curtains, pendulums, windmill blades and tails sway. No mark appears or vanishes after
  `done`.
- the name stands on a `slab` in the right margin of station 0 (a rock for seabed and land, a ship's hull for
  sea, an ice cliff, a brick wall, a wall section). It is always drawn, so the set is the same with or
  without `print_name`. The letters come straight after the slab's marks; `Lettering.frame` is the clear
  face of the slab (about 255 x 240 px), nothing else is drawn on it. The hull bobs, and the frame and
  letters move with it.

## Decisions made
- Drawing numbers are module-level (`kit.py` and the set files) because `paths_allowed` excludes
  `constants.py`, as for `figure.py`, `props.py` and `globe.py`. The Architect may move them.
- The name stands in one margin, not across a gap: it fits a one-station set. The lettering is therefore
  about 30 px high in a 1080 station (the frame is 255 wide and EXPLAINED needs about 7.8 sizes). At
  `BOARD_NAME_MIN_PX` 24 on screen the camera must be at zoom 0.8 or closer when the name is to count as
  legible. p3i-layout should plan for that or ask for a wider surface.
- Shapes are drawn in local units and scaled by the margin's width (`k`), so a decor always fits its margin;
  heights are not scaled by the box height. A box much shorter than 1500 per 1080 would crowd the decor.
- Moving shapes take no wobble (`amp` 0) so they do not shimmer; static ones are shaken with a seed
  `seed x 100003 + n` (n counts the shaken shapes), never `hash()`.
- A `body` mark is used for stems and limbs (ink under colour), a `line` mark for outlines.

## Tried and abandoned
- The name in a band under the ground line (letters about 3 times larger): the caption covers that band.
- Fish that swim off in one direction, as in the spike: they must stay in a lane at every `t`.

## Known risks
- (Update: rendered and judged fine at Gate 2.) Nothing was rendered by the task. How the sets look, and whether the margins read as scenery rather than as props
  stood in a row, is judged by the tests and reading only. A visual QA sheet of each set over one and three
  stations, at the reveal and finished, is advised. The parts I am least sure of: the sea's hull and mast, the
  ice cliff's snow caps, the street skyline's windows.
- Only the right margin of station 0 carries the name; a video that wants it on a later station must ask for
  a call with that set at station 0.
- Throwaway sweep (deleted, not committed): all 7 sets, seeds 0, 1, 2, 3, 7, stations 1 to 4, a second box
  (900 x 1300 per station), 10 times including mid-reveal, lengths 1 and 8, with and without the name:
  points inside the box, at most 12,000 points (worst 2,922 for three stations), only palette and ink
  colours, free boxes clear, name surface covered by nothing and clear of lines. 287 passed.
- No shop sign, clock face, book or picture carries lettering, so the channel's name is the only text in a set.

## Next step
Gate 2, then p3i-layout and p3i-render call `scenery`. The camera needs a zoom of about 0.8 or more where the
name must be legible.

## Docs
- workflow.md: mark p3i-scenery done in the status table (the p3i-globe row says what to copy).
- spec.md, architecture.md: none (nothing in them is made false by this diff).
- docs/DESIGN.md: none.
- lessons.md: none.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_scenery.py -q`: 81 passed.
- `pytest tests/visuals -q`: 566 passed, 35 skipped (other library modules' tests wait on their tasks).
- `ruff check pipeline tests`: clean. `mypy --strict pipeline/`: clean.
- Full suite and `.harness/tests` not run (only `pipeline/visuals/board/scenery/` changed; no other module
  imports it yet).
