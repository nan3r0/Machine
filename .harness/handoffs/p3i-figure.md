# Handoff: p3i-figure (Phase 3i, wave 3)

## Goal
The cartoon figure of the whiteboard library: `joints` and `figure` in `pipeline/visuals/board/figure.py`,
five outfits, eight actions, the mouth never talks.

## Status
done. `tests/visuals/board/test_figure.py`: 109 passed. Full suite 2671 passed, 485 skipped. `ruff check
pipeline tests` and `mypy --strict pipeline/` are clean. Only `figure.py` changed.

## What changed
- `joints`: one `_solve` builds the right-facing pose from a stance vector (hip height, lean, both feet,
  both hands), then `ik` places elbows and knees. `facing` -1 mirrors every joint about `x`. A bad height or
  length raises ToonError.
- Stances (figure units, the spike's 546 from sole to the top of the head), each moving for ever:
  look and point sway the back hand 40 units with a 1.4 s period; wave swings the front hand; react hops
  70 units every 1.1 s with both hands up; sit eases onto a stool in 0.5 s and the front hand sways;
  swim kicks and strokes with hip 160; walk and carry cross BOARD_WALK_SPAN heights at BOARD_WALK_SPEED,
  then blend over 0.3 s into standing (walk: look sway; carry: hands bob with the load).
- `figure`: parts in painting order (back arm, legs and shoes, coat, trim, head, face, hat, helmet ring,
  crate for a carry, front arm). Before BOARD_TINT_SHARE of the reveal only the ink outlines, bars and
  strokes exist, drawn on by `ink.draw_on` (kind "body", grouped by width); after it the whole painted
  figure. `box` is taken from the whole figure, `done` is `done_at(length)`.
- Outfits: detective (lilac coat, navy trousers, fedora, belt), sailor (white coat, blue sleeves and
  trousers, cap), diver (brass suit and helmet ring), doctor (white coat, grey trousers, stethoscope),
  plain (moss coat, slate trousers). No outfit has lettering.
- No wobble on the figure: its joints move every frame, so a seeded wobble would flicker. `seed` only
  offsets the blink.

## Decisions made
- The back arm bends with `ik` bend -1 (elbow away from the head) except in a carry or sit, where the hand
  is forward and low and bend +1 keeps the elbow down (bend -1 put the carry's back elbow 43 px from the
  head, under the 45 px the test wants).
- Pose timings and sizes (ease 0.35 s, sit 0.5 s, settle 0.3 s, sway period 1.4 s, stride 300 units) are
  module-level drawing data in `figure.py`, because `paths_allowed` excludes `constants.py`. Move them
  there if the owner wants every duration in one place.
- A swim hovers: its soles are at or above `ground`, never below, and the body leans by a swinging angle.
- The crate of a carry and the stool of a sit are drawn with the figure and count in `box`.

## Tried and abandoned
- Never built: the old elastic and back eases for react and point (a smoothstep never overshoots, so the
  hands stay inside reach), and a back-arm bend that flips with the hand height (by my arithmetic the elbow
  would jump across the body for one frame while the arm rises in a react).

## Known risks
- No frame was rendered: this session may not run scripts, so the look of the figure (proportions of hats,
  the helmet ring, the crate's size next to the hands, the stool) is untested by eye. Judge it in the
  p3i-render preview; hat and trim coordinates are the spike's, so only the new ones (doctor's
  stethoscope, plain, the sit stool, the crate) are likely to need a tweak.
- A sitting figure's back hand is hidden behind the coat (the spike's forward-low reach, drawn first).
- A react's back-arm elbow swings from outside the coat to inside it as the arm rises (bend -1 from the
  start); the transition is 0.35 s.

## Next step
Gate 2 review, then p3i-props, p3i-globe and p3i-scenery (parallel). p3i-layout and p3i-render use
`joints` for hand and head positions.

## Docs
- spec.md and architecture.md: the figure's actions and outfits are the lists in `figure.py`
  (`Action`, `Outfit`); timings of the poses live there as drawing data.
- lessons.md: none.
- docs/DESIGN.md: none.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_figure.py -q`: 109 passed.
- `pytest tests/visuals/board`: 191 passed, 142 skipped (the other library modules' tests wait on their
  tasks).
- Full suite: 2671 passed, 485 skipped.
- `ruff check pipeline tests`: clean. `mypy --strict pipeline/`: clean.
- `tests/docs_check.py` and `pytest .harness/tests` not run (no scripts this session); CI runs them.
