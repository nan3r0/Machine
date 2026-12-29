# p3i-look-contracts (Architect)

## Goal

Turn the six blocking findings of the first whiteboard render (`.harness/handoffs/p3i-render-visual-qa.md`) into contracts, locked tests and implementer tasks, so a later video fails before it renders.

## Status

partial. Contracts are written. Session 2 wrote the locked checks tests (committed). The layout and scenery tests and the task YAMLs are not written yet. Session 2 stopped on a usage limit.

Session 2 (checks tests): the clean scene in `tests/visuals/board/test_checks.py` broke all three new rules (an empty run of 1.27 s, drift keys panning 20 px across a set edge, Greece's focus at 24 px). Fixed: the drift is now a zoom to 1.03, the camera arrives at station 1 at 7.1 s, Greece (radius 300) is cued at 7.2 s, the camera zooms in on its focus from 8.4 s to 9.5 s at 1.1 x BOARD_PLACE_MIN_PX, the number is cued at 9.6 s and the object at 9.9 s. The name detour starts at `ARRIVE - 2 glide - hold`. New failing scenes: a late calendar (empty), Greece cued late (empty), a 20 px pan (set), no zoom (place), the number cued before the zoom (place). The bare-paper test now expects `{"paper", "set"}`. The place contract in checks.py now says which cue ends its window.

## Causes and fixes (decided)

Judged from the 8 golden frames in `.harness/reviews/frames/` and the fixture plan `tests/fixtures/board/antikythera-mechanism.json`.

1. Empty room (20, 40, 50 s). Cause: layout. The camera arrives at a station at the beat start, then waits for a spoken thing cued on a late word (beat 5 has only a date, said at the end of its sentence). Fix: when a beat's first thing is spoken, the camera stays on the station before until it can arrive by that word (layout.py docstring, Camera). Check: new rule `empty`, no run longer than `BOARD_EMPTY_MAX_S` (1.2 s, new) with no started non-scenery thing meeting seen(view).
2. Neighbouring sets, a room under the ground, a gap in the floor line. Cause: layout. The view's range is clamped to the whole paper, not to the beat's set, so a resting view at zoom near 1 shows the next station or the row below. Fix: while the camera rests in a beat, screen(view) lies inside that beat's set box; only a glide may show two sets. Check: new rule `set`, at judged_at screen(view) is inside one scenery box.
3. Greece a black smudge, no red. Two causes. Globe: the accent fill of a country is painted before the coasts, so Greece's island coasts cover it (globe.py docstring changed: a country or state over the coasts). Layout: only a lone place was zoomed, and `BOARD_PLACE_MIN_PX` was 40. A "place alone" director rule was tried and dropped: beat 2 says both 1901 and the place in one sentence, and a stated year must show a date, so the plan cannot split them. Fix: every place is zoomed after its reveal to at least `BOARD_PLACE_MIN_PX` (now 160) before the next thing's cue; the camera may stay on it into the next beat. Check: new rule `place`.
4. Flat green at 60 s, sliver under the feet. Cause: scenery/land.py. The far ridges fill from their crest high in the band down behind the free boxes, so a close view sees only ridge; the ridge fill stops above the earth's rolling top, so sky shows under the ground line. Fix: scenery contract (scenery/__init__.py): in outdoor sets the topmost fill over each free box's top middle is the sky; in every set but sky no sky fill is topmost just under the ground line.
5. Diver above the water. Cause: fixture plan plus a missing rule. The sea set's subject floats above its water line by design. Fix: `validate.board_problems` refuses a swim action or diver outfit outside seabed; fixture beat 2 is now seabed.
6. Captions across sentence ends. Cause: `build_board_ass` used `build_ass` grouping. Fix: lines are cut after a word ending in ".", "?" or "!" (closing quotes dropped) and after `words_per_line` words since the last cut. The existing locked comparison with build_ass still holds for its words (none end a sentence).

Late cue ruling (backlog 2026-12-29): the contract stays "cued on the word's start"; fix 1 removes the reason to cue late. Not yet written into a test.

## What changed

- `pipeline/constants.py`: `BOARD_PLACE_MIN_PX` 40 to 160, new `BOARD_EMPTY_MAX_S` 1.2, comments.
- `pipeline/visuals/board/checks.py`: RULES gains `empty`, `set`, `place`, with their contract text.
- `pipeline/visuals/board/layout.py`: docstring (swim seabed only, every place zoomed, camera holds for a late word, resting view inside the beat's set).
- `pipeline/visuals/board/globe.py`, `pipeline/visuals/board/scenery/__init__.py`, `pipeline/render/captions_ass.py`, `pipeline/script/validate.py`: docstrings as above.
- Tests: `tests/visuals/board/test_render.py` (sentence-end captions), `tests/visuals/board/test_globe.py` (accent over coasts), `tests/script/test_director_board.py` (two swim breakages), fixture beat 2 sea to seabed.

## Next step (for the continuing Architect session)

1. Locked tests still to write (test_checks.py is done): `tests/visuals/board/test_layout.py`. Compute the rules directly from seen, screen and judged_at, not through checks.problems, because p3i-look-checks lands after layout. Replace `test_a_lone_place_is_large_enough_in_the_critic_frame` (it asserts 160 px at judged_at, which the new contract drops) with the place rule for every place in antikythera, tiny and lone_place. Then `tests/visuals/board/test_layout.py` (antikythera: no empty run over the limit, set rule at every judged_at, Greece's focus at least 160 px before the next cue, the round 1 regression test from `.harness/handoffs/p3i-layout.md`), scenery tests for the sky rules on land and sea.
2. Check the fixture change against `test_sets_are_shared_by_neighbours_up_to_three_stations_in_one_row` and the name test: beats 0 to 4 are now all seabed (5 stations, split at 3).
3. Task YAMLs in `.harness/tasks/phase3i/`, no overlapping paths, at most two in parallel:
   - 44 p3i-look-layout: `pipeline/visuals/board/layout.py`, `pipeline/script/validate.py` only if p3i-director has merged (else the two swim rules go into p3i-director's notes).
   - 45 p3i-look-art: `pipeline/visuals/board/globe.py`, `pipeline/visuals/board/scenery/**`.
   - 46 p3i-look-checks (after 44 and 45): `pipeline/visuals/board/checks.py`.
   - 47 p3i-look-captions (with 46): `pipeline/render/captions_ass.py`, and writing critic frames: `pipeline/render_one.py` or the board `__main__` saves `board.critic_frames(scene, captions)` as `out/render/critic/beat-NN.jpg`; render.yml already uploads `out/render/`, so the re-review gets one frame per beat at judged_at with no workflow change.
4. Notes to backlog: weak hook (gears packed left), ship and name rock read badly, caption touches the cat, the 60 s plan shows nothing of the heavens, `qa.json` longest_silence_s is 0.0.
5. Update `.harness/status.yaml` and CLAUDE.md Status at close-out.

## Decisions made

- Place zoom for every place, not "a place alone" (see 3).
- Swim only on the seabed rather than drawing a figure under the sea set's water line (the sea free box is above it).
- `BOARD_PLACE_MIN_PX` 160 and `BOARD_EMPTY_MAX_S` 1.2 are proposals until gate G2.

## Tried and abandoned

- A board_problems rule "a place is its beat's only thing": impossible for a sentence that states a year and a place.

## Known risks

- A place said at the very end of a short beat followed by a spoken first word may not leave time for the zoom; the check then stops the render, which is the intent, but the director has no rule to prevent it yet.
- The fixture change may move the name surfaces and set tests.

## Docs

- docs/DESIGN.md: none needed so far (the fixes follow existing rules).
- architecture.md section 7 (weak points): add the empty, set and place checks at close-out.
- CLAUDE.md Status and `.harness/backlog.md` notes at close-out.

## Evidence

- Session 2: `python -m pytest -q tests/visuals/board/test_checks.py` gives 27 passed and 6 failed, and the 6 failures are exactly the new-rule tests. checks.py does not implement empty, set or place yet, so p3i-look-checks makes them pass. A `python -c` reference measure of the three rules matched each scene as designed: clean has an empty run of 0.5 s, both resting views inside a set and a 176 px place zoom; no zoom gives 37 px; the late calendar gives an empty run of 1.5 s.
- The ENV issue below hits only files that import from `tests` (test_render, test_layout). Workaround for later sessions: run `python -c "import sys,types; m=types.ModuleType('tests'); m.__path__=['tests']; sys.modules['tests']=m; import pytest; sys.exit(pytest.main([...]))"`. This is untried; ENV_ISSUE.md still needs this correction.
- Session 1: local tests could not run: `tests` resolves to a stray `tests` package in the global site-packages (`ImportError: cannot import name 'media' from 'tests'`); the repo has no `tests/__init__.py`. Three tries, see ENV_ISSUE.md. The new tests are unverified until CI.
- Frames read: golden 10, 20 and 60 s.
