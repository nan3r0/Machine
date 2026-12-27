# Handoff: p3i-figure (Phase 3i, wave 3)

## Goal
The cartoon figure of the whiteboard library: `joints` and `figure` in `pipeline/visuals/board/figure.py`,
five outfits, eight actions, the mouth never talks.

## Status
done. `tests/visuals/board/test_figure.py`: 109 passed. Only `figure.py` changed (plus this handoff). I read
`docs/DESIGN.md` ("The figure"), `p3i-plan.md` and `lessons.md` after the first commit and checked the code
against them: sailor now has a striped shirt, nothing else contradicted them.

## What changed
- `joints`: one `_solve` builds the right-facing pose from a stance vector (hip height, lean, spin, both
  feet, both hands), then `ik` places elbows and knees. `facing` -1 mirrors every joint about `x`. A bad
  height or length raises ToonError.
- Stances (figure units, the spike's 546 from sole to the top of the head), each moving for ever:
  look and point sway the back hand 40 units with a 1.4 s period; wave swings the front hand; react hops
  70 units every 1.1 s with both hands up; sit eases onto a stool in 0.5 s and the front hand sways;
  swim kicks and strokes with hip 160 and the spike's whole-body spin about the hip (legs and upper body
  turn, shoes too); walk and carry cross BOARD_WALK_SPAN heights at BOARD_WALK_SPEED, then blend over 0.3 s
  into standing (walk: look sway; carry: hands bob with the load).
- `figure`: parts in painting order (stool, back arm, legs and shoes, coat, trim, head, face, helmet ring,
  hat, crate for a carry, front arm). Before BOARD_TINT_SHARE of the reveal the pen draws, in painting
  order, every ink outline and stroke, and for a limb its ink bar with a white core on it, so a limb is an
  outline and not a black tube; no fill and no colour yet. After it the whole painted figure. `box` is the
  whole figure's, `done` is `done_at(length)`.
- Outfits: detective (lilac coat, navy trousers, fedora, belt), sailor (white coat with blue stripes, blue
  sleeves and trousers, cap), diver (brass suit, helmet ring and collar), doctor (white coat, grey
  trousers, stethoscope), plain (moss coat, slate trousers). No outfit has lettering.
- No wobble on the figure: its joints move every frame, so a per-line wobble would shimmer (DESIGN.md asks
  for a fixed shake per still line). `seed` only offsets the blink.

## Decisions made
- Back-arm `ik` bend -1 only in react and swim (it reaches up or back); every other arm bends +1, as in the
  spike. A fixed bend per action avoids an elbow that flips across the body mid-raise.
- The pen phase uses white (`BOARD_PALETTE["white"]`) for the limb cores, because `BOARD_PAPER` is not an
  allowed colour in a mark.
- Pose timings and sizes (ease 0.35 s, sit 0.5 s, settle 0.3 s, sway period 1.4 s, stride 300 units) are
  module-level drawing data in `figure.py`, because `paths_allowed` excludes `constants.py`. Move them
  there if the owner wants every duration in one place.
- A swim's hands reach further forward than the spike's (150 + 60 x stroke, not 120 + 60 x stroke): with
  the spike's spin the forearm crossed the face at t = 1.1 s.
- The crate of a carry and the stool of a sit are drawn with the figure and count in `box`. The crate's
  stripe is inset by its round cap so it stays inside.

## Tried and abandoned
- Never built: the old elastic and back eases for react and point (a smoothstep never overshoots, so the
  hands stay inside reach).
- First commit: back-arm bend -1 everywhere but carry and sit, and a pen phase of all ink bars grouped by
  width (solid black limbs). Both replaced after review.

## Known risks
- No frame was rendered: this session may not run scripts, so the look of the figure is untested by eye.
  Judge it in the p3i-render preview. New and unviewed drawing: the pen phase (white cores over ink bars,
  stick-through outlines because nothing is filled yet), the doctor's stethoscope, the plain outfit, the
  sailor's stripes, the sit stool, the carry crate, the diver's helmet order (ring, then collar and the
  rest).
- A sitting figure's back hand is hidden behind the coat (forward-low reach, drawn first).
- A react's back-arm elbow starts bending away from the head at once (bend -1), so the hanging arm's elbow
  sits inside the coat's edge for the first frames.
- A swim's soles may hang below `ground` once the whole body spins (the contract allows it).

## Next step
Gate 2 review, then p3i-props, p3i-globe and p3i-scenery (parallel). p3i-layout and p3i-render use
`joints` for hand and head positions.

## Docs
- spec.md and architecture.md: the figure's actions and outfits are the lists in `figure.py` (`Action`,
  `Outfit`); the pose timings live there as drawing data.
- docs/DESIGN.md: none (sailor's striped shirt now matches it).
- lessons.md: none.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_figure.py -q`: 109 passed.
- `pytest tests/visuals -q`: 457 passed, 144 skipped (the other library modules' tests wait on their tasks).
- Full suite after the first commit: 2671 passed, 485 skipped; after the review fixes only `tests/visuals`
  and `.harness/tests` were rerun: `pytest .harness/tests`: 90 passed.
- `ruff check pipeline tests`: clean. `mypy --strict pipeline/`: clean.
- `tests/docs_check.py` not run (no scripts this session); CI runs it.
