# Visual QA of the first whiteboard render (antikythera, 2026-12-29)

Run 52567124286 on `task/p3i-render`, Kokoro voice, no tune. Verdict: changes requested. Judged from 8 golden frames; motion, draw-on and caption sync were not judged. These findings need a fix task (Architect) before G2. Next review: one frame per beat at the critic's time.

## Blocking

1. 20 s, 40 s, 50 s: the frame shows an empty room while the story is told. Likely dates and counts are cued on their word after the camera has moved to the new station (`layout.py`). Check the longest stretch with no beat subject in view.
2. 1, 10, 20, 30, 50, 79.5 s: neighbouring sets show in one view with hard edges, a room under the ground, a gap in the floor line. DESIGN.md: ground and sky run past the screen edge at every zoom (`layout.py`, `scenery/kit.py`).
3. 10 s: the globe is about 190 px wide, Greece is a black smudge, no accent colour. `BOARD_PLACE_MIN_PX` only applies to a place that is its beat's only thing; `COAST_PEN` covers the fill.
4. 60 s: one flat green behind the figure, no sky or skyline; a sliver under the feet (`scenery/air.py`, `land.py`).
5. 10 s: the diver swims above the waterline.
6. Captions run over sentence ends ("of Antikythera. The"). DESIGN.md: a line ends at a sentence end. `build_board_ass` keeps `build_ass` wrapping and a locked test compares them, so this is a contract change.

## Notes

- Weak hook: small gears packed in the left half.
- The ship does not read as a ship; the name rock reads as a gravestone.
- The caption touches the cat at 20 and 30 s.
- The 60 s beat's plan shows nothing of "a dial that models the heavens".
- `qa.json` `longest_silence_s` is 0.0 although there are pauses; check the measurement.

## Passed

One-row captions inside the safe zone, correct calendars and 35 gears, closed mouths, channel name whole on two surfaces, 1080x1920, 30 fps, 80.03 s.
