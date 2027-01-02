# p3i-land-layout

## Goal

No object's slot sits above the slot of a date, count or place of its beat (antikythera beat 3 stacked the shipwreck 17 px over the 60 BC calendar). Also fix the stale `_after_places` docstring.

## Status

done (full `test_layout.py` result under Evidence).

## What changed (and why)

- `pipeline/visuals/board/layout.py`, `_slots`: the loop walks the things with objects last (stable sort on `isinstance(t, BoardObject)`), so objects take the lowest slots. Boxes are written back by the thing's index, so the returned list keeps the order of `things` and cues keep the plan's order. Figure slots do not use `y`, so they are unchanged. The docstring says so.
- `_after_places` docstring: the globe's zoom is inside the reveal now, so BOARD_PLACE_ZOOM_S after the reveal is a hold.

## Decisions made

- Reorder inside `_slots` only, the one place that hands out slots, so every caller gets it.
- A placeholder box list filled by index, rather than a second pass, keeps the change to one loop.

## Tried and abandoned

none

## Known risks

- A beat with an object and a place that relied on plan order (object first) now shows the place above the object. The locked name, place, empty and set tests pass (see Evidence).
- The real voice's timings differ from dry timings; the next render's critic frames are the check.

## Next step

p3i-land-checks, then re-render antikythera and send beats 2, 3 and 12 to visual QA.

## Docs

none. The `layout()` docstring already states the stack order (written by the Architect). Close-out items from p3i-look-land stay as listed in its handoff.

## Evidence

- `pytest tests/visuals/board/test_layout.py -k "grown_in_its_critic_frame or stands_above_a_date"`: 2 passed (both were red before).
- Full `pytest tests/visuals/board/test_layout.py`: 39 passed in 839 s (name, place, empty, set and camera tests included).
- `ruff check` and `mypy --strict` on layout.py: clean.
