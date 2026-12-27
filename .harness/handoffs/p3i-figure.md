# Handoff: p3i-figure (Phase 3i, wave 3)

## Goal
The cartoon figure of the whiteboard library: `joints` and `figure` in `pipeline/visuals/board/figure.py`,
five outfits, eight actions, the mouth never talks.

## Status
done after Gate 2 and visual QA round 1 (`.harness/reviews/figure-gate2.json`, `figure-vqa.json`).
`tests/visuals/board/test_figure.py`: 109 passed. Only `figure.py` changed (plus this handoff).

## What changed
- `joints`: one `_solve` builds the right-facing pose from a stance vector (hip height, lean, spin, gaze,
  both feet, both hands), then `ik` places elbows and knees. `facing` -1 mirrors every joint about `x`. A
  bad height or length (NaN too) raises ToonError.
- Stances (figure units, the spike's 546 from sole to the top of the head), each moving for ever:
  look turns the face across the head (gaze -36 to +8 units), leans 0.03 +- 0.07 rad and sways the back hand;
  point sways the back hand; wave swings the front hand; react hops 70 units every 1.1 s with both hands up;
  sit eases onto a stool in 0.5 s and the front hand sways; swim kicks and strokes with the spike's
  whole-body spin; walk and carry cross BOARD_WALK_SPAN heights at BOARD_WALK_SPEED, then blend over 0.3 s
  into standing (walk: the look stance; carry: hands bob with the load).
- `figure`: parts in painting order (stool, back arm, legs and shoes, coat, bands and trim, head, face,
  helmet ring, hat, crate for a carry, front arm). `box` is the whole figure's, `done` is `done_at(length)`.
  From BOARD_TINT_SHARE of the reveal the whole painted figure.
- Pen phase (before BOARD_TINT_SHARE), rewritten after QA:
  - It is one pen. Every ink stroke is cut where a later fill hides it (the coat over the legs and the back
    arm, the shoes, hand discs, the hat over the head, the crate), stopping half a stroke width short so the
    stroke touches the covering shape's outline. No hidden outline shows through the coat.
  - `_order` draws the strokes one after the other: the highest first, then always the stroke that can start
    nearest to ink already down, turned (a ring rotated, a line reversed) to start there. A limb is its ink
    bar with a white core on it. `ink.draw_on` is called per stroke with the cut share of the total length.
  - Face strokes (brows, mouth) still start inside the head, a short way from its outline, once the head
    ring is down.
- Gate 2: the sailor's stripes and the belts are bands (`_Look.bands`) whose ends come from the coat's edge
  at their height (`_coat_half`) minus half the band and half the coat outline, so they stay inside. The
  crate is centred between the hands and sized to their distance plus 8 units, so both hands touch its
  sides. `_smooth` is gone (uses `toon.types.ease`), `Vec` is `_Vec`, NaN sizes are refused.

## Decisions made
- Back-arm `ik` bend -1 only in react and swim; every other arm bends +1.
- White (`BOARD_PALETTE["white"]`) for limb cores in the pen phase, since `BOARD_PAPER` is not allowed.
- Pose timings and sizes are module-level drawing data in `figure.py` (`paths_allowed` excludes
  `constants.py`): ease 0.35 s, sit 0.5 s, settle 0.3 s, sway 1.4 s, glance 2.6 s, hop 1.1 s, blink 3.1 s,
  stride 300 units. The Architect may move them to `constants.py` in a follow-up.
- A swim's hands reach 150 + 60 x stroke forward (the spike's 120 crossed the face with the spin).
- No wobble on the figure (joints move every frame; DESIGN.md asks for a fixed shake on still lines).

## Tried and abandoned
- Elastic and back eases (never built); a back-arm bend that flips with hand height (never built).
- First commit: back-arm bend -1 almost everywhere; a pen phase of all ink bars at once (solid black
  limbs, then strokes starting in mid air). Both replaced.
- A throwaway pytest in the scratchpad to measure stroke gaps: the lock hook refuses writes outside
  `paths_allowed` for task sessions, so the pen order is checked by reasoning only.

## Known risks
- No frame was rendered, and the new pen order, hidden-line cutting, the crate size and the look's gaze are
  checked only by the 109 tests and by reading. Please render a visual QA sheet again.
- No test locks the new rules (locked file): stripes inside the coat, both hands touching the crate, each
  pen stroke starting at ink already down, the look turning the face. The Architect should add them.
- Brows of a shock face are hidden under the detective's brim and the sailor's cap band (now also cut from
  the pen phase); not changed.
- The diver's helmet is a plain double ring (VQA note): no faceplate or rivets.
- Point holds one arm still (VQA note): only the back hand sways.
- A sitting figure's back hand is hidden behind the coat; a react's back elbow starts inside the coat edge.
- The pen order is computed per frame (about 60 strokes, small arrays); not timed.

## Next step
Gate 2 and visual QA again, then p3i-props, p3i-globe and p3i-scenery (parallel). p3i-layout and p3i-render
use `joints` for hand and head positions.

## Docs
- spec.md and architecture.md: none (nothing in them is made false by this diff).
- docs/DESIGN.md: none.
- lessons.md: none.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_figure.py -q`: 109 passed.
- `pytest tests/visuals -q`: 457 passed, 144 skipped (the other library modules' tests wait on their tasks).
- `ruff check pipeline tests`: clean. `mypy --strict pipeline/`: clean.
- `.harness/tests` and the full suite were last run before the review fixes (90 passed; 2671 passed, 485
  skipped); only `figure.py` has changed since. `tests/docs_check.py` not run (no scripts); CI runs it.
