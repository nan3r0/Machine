# p3i-look-contracts (Architect)

## Goal

Turn the six blocking findings of the first whiteboard render (`.harness/handoffs/p3i-render-visual-qa.md`) into contracts, locked tests and implementer tasks, so a later video fails before it renders.

## Status

done. Contracts, locked tests and four implementer tasks (44 to 47) are written and committed, and the place rule is settled (session 4, below). Order, in sequence: p3i-look-art (45), p3i-look-layout (44), p3i-look-checks (46), p3i-look-captions (47).

Review fix round 1 (`.harness/reviews/p3i-look-contracts-round1.md`, orchestrator ruling):
- Blocking 1, seams (option b, DESIGN.md unchanged): new scenery contract, neighbouring sets meet without a seam. Every point 0.5 px inside each edge of a set's box is under a fill (no paper between sets in a row or between rows), and in every set but sky one ground line has an end within 1 px of each side edge, inside the box, within 1 px of `ground`, so two neighbours' floor lines join. `scenery.scenery` docstring, layout docstring (a glide may cross a seamless set edge, a resting view may not), new `test_scenery.py::test_neighbouring_sets_meet_without_a_seam` (28 cases), task 45's notes and title. DESIGN.md:46 holds as written: with fills to every box edge, ground and sky run past the screen edge at every zoom, glides included. A hard colour change where two different sets meet stays (see Decisions: the Architect's reading, pending the orchestrator's OK).
- Blocking 2: task 47 now depends on p3i-look-checks (wave 10), so the session that owns test_render.py runs `test_build_of_tiny_passes_the_real_layout_and_checks` after the new rules exist; on a rule failure it writes CONTRACT_CHANGE.md. Task 46's notes say the test skips there.
- Notes: task 44 now explains the Greece timing (the unspoken shipwreck cue moves later; no CONTRACT_CHANGE.md) and names the swim rule (no locked test; place a swimmer by its lowest point; check tiny's diver in evidence). The place contract no longer says layout ends the reveal early: in the layout docstring, task 44 and Known risks, the next cue comes at or after done + BOARD_PLACE_ZOOM_S and an unspoken one moves later. `build_board_ass` docstring names the abbreviation limit. The missing director rule for a late first thing and the visual QA notes are in `.harness/backlog.md` now. The `empty` sliver is deferred to the backlog too: tightening it means changing the rule text, the test_layout helper and the checks clean scene together, and re-measuring the clean scene's empty run (0.5 s today), which is more than a cheap note. The stale "parallel" line under What changed is fixed.

Session 4, owner ruling on the place rule: option (a). The globe's own map zooms in on the place after its reveal, so BOARD_PLACE_MIN_PX is met at camera zoom 1. Changed:
- `pipeline/constants.py`: new `BOARD_PLACE_ZOOM_S` 0.4 (proposal until G2; antikythera has 0.5 s from Greece's done to the next cue, tiny 1.45 s).
- `globe.globe` docstring: from done over BOARD_PLACE_ZOOM_S, eased, the map is the projection at radius k x r, moved in step with k so the place's box ends centred on the disc, clipped to the disc, k rising to the factor that makes the focus's larger side min(1.05 x BOARD_PLACE_MIN_PX, 1.4 x r), never under 1. A 1.4 x r box centred in the disc keeps its corners inside, so clipping never cuts the place. Coasts keep r / 110 px spacing on screen.
- `layout.layout` docstring: the globe does the zoom, not the camera. A place's globe has r of at least 1.05 x BOARD_PLACE_MIN_PX / 1.4 (120 px), its reveal ends so that done + BOARD_PLACE_ZOOM_S comes before the next cue, and the camera keeps the whole globe in view until then.
- Radius fit (probe, extended to print r and what shares the beat): antikythera beat 2 r 89 (slot 183 px high, date above, figure below), tiny beat 1 r 129 (count above), lone_place r 201. A first draft asked for r of at least 176 (focus capped at r), which antikythera's free box cannot hold beside a date and a figure; the 1.4 x r cap brings it to 120, so only antikythera's slot must grow, to about 248 px high. Task 44 says so and says to write CONTRACT_CHANGE.md if it cannot fit.
- `test_globe.py`: new `test_the_map_zooms_in_on_the_place_after_its_reveal` (Greece, Delhi, Texas, Gulf of Mexico: at done + BOARD_PLACE_ZOOM_S and later the focus is at least BOARD_PLACE_MIN_PX, never smaller than at done, centred in the disc, inside it, within the point budget). The marks-on-rings test is now parametrized over `zoomed`: at 9 s it sees the rings at k x R, moved so the place's box sits on the focus (k from the focus over the unthinned place's box), with 0.03 x R more tolerance and the clipped rim band left out. It passes on today's globe (k near 1), so it is a guard: scaling only the red fill, or adding a pin after the zoom, fails it.
- `test_layout.py`: the place test's docstring (the test itself, focus size x view zoom, is unchanged).
- `test_checks.py`: the clean scene's Greece is held at its done frame (`_greece` wraps `_real_greece`), so the camera-zoom place tests keep their meaning after the globe grows; new `test_a_globe_that_zooms_in_on_its_place_needs_no_camera_zoom` (the real globe, no camera zoom, no problems).
- Tasks: 44 now depends on 45 (its place test needs the growing globe) and drops the lone-place camera zoom; 45 builds the map zoom; 46 notes the seventh test; 46 moves to wave 9 (47 to wave 10 after review round 1). 47 is otherwise unchanged.
- Also owed and done: the `scenery()` docstring says the ground samples run every 20 px from EDGE inside each side; ENV_ISSUE.md now says the venv resolves it.

Superseded (session 3's blocker, kept for the record): **the place rule did not fit the timing.** Probe `.harness/reviews/probe_place.py` (`.harness/reviews` is git-ignored: the probe and `run_all_owners.py` exist only in this worktree; the probe prints, per place, its done frame, the next later cue and its focus size from `tests/visuals/board/test_layout.py` helpers) (run with `.venv/Scripts/python.exe -m pytest -q -s .harness/reviews/probe_place.py`):

| fixture | cue | done | next cue | focus at zoom 1 | zoom needed for 160 px | min frames one way (BOARD_ZOOM_STEP_MAX 1.08) |
|---|---|---|---|---|---|---|
| antikythera beat 2 | 6.72 | 7.90 | 8.40 | 10.8 px | 14.8 | 35 |
| tiny beat 1 | 4.62 | 4.93 | end 6.38 | 15.6 px | 10.3 | 30 |
| lone_place beat 1 | 4.62 | 4.93 | end 6.38 | 24.2 px | 6.6 | 25 |

Antikythera has 15 frames from done to the next cue, and the camera must then zoom back out (another 35 or more) to frame beat 3's first thing on its word. Tiny must zoom in and back out to the first view by 6.38 s: 60 frames or more needed, 43 after done. Easing makes both worse. At 14.8x the beat's date (1901) cannot be in the critic frame either. Options for the next Architect session, which must pick one before tasks 44 and 46 launch:
- (a) The globe enlarges the place itself: after its reveal, globe.globe turns and zooms its own map in on the place so the focus reaches BOARD_PLACE_MIN_PX at zoom 1. The check stays as written (focus x view zoom); the work moves to p3i-look-art (globe.py) and test_globe gains a size test. Recommended: no camera time is spent.
- (b) Lower BOARD_PLACE_MIN_PX (it is a proposal until G2). Even 80 px needs 7.4x on antikythera, so (b) alone does not fit.
Then rewrite the place notes in 44_look_layout.yaml and the layout docstring to match.

Session 3: `tests/visuals/board/test_layout.py` gains the empty, set and place rules (computed directly from seen, screen and judged_at, not through checks), replaces the lone-place 40 px test with the place rule for every place in antikythera, tiny and lone_place, and keeps the p3i-layout round 1 regression as a parametrized test. `tests/visuals/board/test_scenery.py` gains sky behind each free box's top (outdoor sets) and no sky 3 px under the ground (every set but sky). `board.render` now writes `out_dir/critic/beat-NN.jpg` from `critic_frames` (docstring and a test in test_render.py), so the re-review gets one frame a beat at judged_at; render.yml already uploads `out/render/`. The fixture change (beats 0 to 4 seabed) keeps the set-sharing and name tests green. The late cue ruling is already held by `test_spoken_things_are_cued_on_their_word`; the layout task notes repeat it.

Session 2 (checks tests): the clean scene in `tests/visuals/board/test_checks.py` broke all three new rules (an empty run of 1.27 s, drift keys panning 20 px across a set edge, Greece's focus at 24 px). Fixed: the drift is now a zoom to 1.03, the camera arrives at station 1 at 7.1 s, Greece (radius 300) is cued at 7.2 s, the camera zooms in on its focus from 8.4 s to 9.5 s at 1.1 x BOARD_PLACE_MIN_PX, the number is cued at 9.6 s and the object at 9.9 s. The name detour starts at `ARRIVE - 2 glide - hold`. New failing scenes: a late calendar (empty), Greece cued late (empty), a 20 px pan (set), no zoom (place), the number cued before the zoom (place). The bare-paper test now expects `{"paper", "set"}`. The place contract in checks.py now says which cue ends its window.

## Causes and fixes (decided)

Judged from the 8 golden frames in `.harness/reviews/frames/` and the fixture plan `tests/fixtures/board/antikythera-mechanism.json`.

1. Empty room (20, 40, 50 s). Cause: layout. The camera arrives at a station at the beat start, then waits for a spoken thing cued on a late word (beat 5 has only a date, said at the end of its sentence). Fix: when a beat's first thing is spoken, the camera stays on the station before until it can arrive by that word (layout.py docstring, Camera). Check: new rule `empty`, no run longer than `BOARD_EMPTY_MAX_S` (1.2 s, new) with no started non-scenery thing meeting seen(view).
2. Neighbouring sets, a room under the ground, a gap in the floor line. Cause: layout. The view's range is clamped to the whole paper, not to the beat's set, so a resting view at zoom near 1 shows the next station or the row below. Fix: while the camera rests in a beat, screen(view) lies inside that beat's set box; only a glide may show two sets. Check: new rule `set`, at judged_at screen(view) is inside one scenery box.
3. Greece a black smudge, no red. Two causes. Globe: the accent fill of a country is painted before the coasts, so Greece's island coasts cover it (globe.py docstring changed: a country or state over the coasts). Layout: only a lone place was zoomed, and `BOARD_PLACE_MIN_PX` was 40. A "place alone" director rule was tried and dropped: beat 2 says both 1901 and the place in one sentence, and a stated year must show a date, so the plan cannot split them. Fix: every place is at least `BOARD_PLACE_MIN_PX` (now 160) across on screen before the next thing's cue; the globe's map zooms in on it over `BOARD_PLACE_ZOOM_S` after its reveal (ruling (a), session 4). Check: new rule `place`.
4. Flat green at 60 s, sliver under the feet. Cause: scenery/land.py. The far ridges fill from their crest high in the band down behind the free boxes, so a close view sees only ridge; the ridge fill stops above the earth's rolling top, so sky shows under the ground line. Fix: scenery contract (scenery/__init__.py): in outdoor sets the topmost fill over each free box's top middle is the sky; in every set but sky no sky fill is topmost just under the ground line.
5. Diver above the water. Cause: fixture plan plus a missing rule. The sea set's subject floats above its water line by design. Fix: `validate.board_problems` refuses a swim action or diver outfit outside seabed; fixture beat 2 is now seabed.
6. Captions across sentence ends. Cause: `build_board_ass` used `build_ass` grouping. Fix: lines are cut after a word ending in ".", "?" or "!" (closing quotes dropped) and after `words_per_line` words since the last cut. The existing locked comparison with build_ass still holds for its words (none end a sentence).

Late cue ruling (backlog 2026-12-29): the contract stays "cued on the word's start"; fix 1 removes the reason to cue late. Held by the existing locked `test_spoken_things_are_cued_on_their_word`.

## What changed

- `pipeline/constants.py`: `BOARD_PLACE_MIN_PX` 40 to 160, new `BOARD_EMPTY_MAX_S` 1.2, comments.
- `pipeline/visuals/board/checks.py`: RULES gains `empty`, `set`, `place`, with their contract text.
- `pipeline/visuals/board/layout.py`: docstring (swim seabed only, every place zoomed, camera holds for a late word, resting view inside the beat's set).
- `pipeline/visuals/board/globe.py`, `pipeline/visuals/board/scenery/__init__.py`, `pipeline/render/captions_ass.py`, `pipeline/script/validate.py`: docstrings as above.
- `pipeline/visuals/board/__init__.py`: render's docstring writes the critic frames.
- Tests: `tests/visuals/board/test_render.py` (sentence-end captions, critic frames), `tests/visuals/board/test_globe.py` (accent over coasts), `tests/visuals/board/test_checks.py` (empty, set, place), `tests/visuals/board/test_layout.py` (empty, set, place, round 1 regression), `tests/visuals/board/test_scenery.py` (two sky rules), `tests/script/test_director_board.py` (two swim breakages), fixture beat 2 sea to seabed.
- Tasks, run in this order: `.harness/tasks/phase3i/45_look_art.yaml`, `44_look_layout.yaml`, `46_look_checks.yaml`, `47_look_captions.yaml`. No overlapping paths. `18_director.yaml` notes gain the swim rules, since p3i-director has not merged and owns validate.py.

## Next step

The orchestrator: run p3i-look-art, p3i-look-layout, p3i-look-checks, then p3i-look-captions, then re-render antikythera and send `out/render/critic/` with the golden frames to visual QA (glide frames across a set seam included). The visual QA notes not fixed here are already in `.harness/backlog.md`. Update `.harness/status.yaml` and CLAUDE.md Status.

## Decisions made

- Place zoom for every place, not "a place alone" (see 3).
- Swim only on the seabed rather than drawing a figure under the sea set's water line (the sea free box is above it).
- `BOARD_PLACE_MIN_PX` 160, `BOARD_EMPTY_MAX_S` 1.2 and `BOARD_PLACE_ZOOM_S` 0.4 are proposals until gate G2.
- Seams (review round 1, orchestrator ruling): neighbouring sets meet seamlessly by a scenery contract; DESIGN.md:46 is not changed.
- Seams, the Architect's reading (needs the orchestrator's OK): "seamless" means no paper and one ground line joined at the ground's height, as fix (b) words it, not one set blending into the next. The reviewer's scenario also names "a hard vertical set edge": a colour edge where two different sets meet remains. If that is not acceptable, the next step is a blend strip at each side edge, a larger scenery change.
- Task 47 runs after 46 rather than moving the integration test into test_checks.py, so test ownership stays as conftest has it.
- Place size by the globe's map zoom, not the camera (owner ruling (a), session 4). The map zoom starts at done, so done keeps meaning "turned and coloured" and every existing globe test at done still holds.

## Tried and abandoned

- A board_problems rule "a place is its beat's only thing": impossible for a sentence that states a year and a place.
- Sampling the ground rule from the box's very edge: the point on the box border is ambiguous for even-odd, so samples run from EDGE inside each side.
- Critic frames written from render_one or the board CLI: board.render already holds the scene and the captions, so it writes them.
- A camera zoom on every place (session 3): 15x on Greece needed about 70 frames in and out where the beat had 15 (probe table above).
- Zooming the map during the reveal so done is already large: it would change what done means for every globe test; after done fits the fixtures' gaps.
- A focus capped at r (needs r 176): does not fit antikythera's free box; replaced by the 1.4 x r cap.

## Known risks

- The seam test checks line ends, not that the ground line is visible across the seam at render time; a later set drawn over its neighbour's edge could still hide it. Visual QA of a glide frame is the check.
- Ending the ground contour exactly at the box edge leaves half the 8 px stroke outside the box; neighbours paint over each other there, which is the intent.
- Captions cut after abbreviations ("Dr.", "B.C."); acceptable for today's scripts.

- BOARD_PLACE_ZOOM_S is 0.4 s against antikythera's 0.5 s gap: when the next thing is spoken inside BOARD_PLACE_ZOOM_S of a place's done, the place check fails (an unspoken next thing is cued later instead; the reveal is never shortened, since types.Thing pins its length).
- Antikythera's place slot must grow from 183 to about 248 px high between a date and a figure; if the date's calendar then gets too small, task 44 raises CONTRACT_CHANGE.md (the fallback is a lower BOARD_PLACE_MIN_PX at G2).
- Delhi needs a map zoom in the hundreds; world.json rings are coarse at that scale, so a tiny place may look blocky. The test only pins size, disc and budget.
- In the checks clean scene the real growing globe could trip another rule (cover, stray) once p3i-look-art lands; the new test would show it, and p3i-look-checks should raise CONTRACT_CHANGE.md rather than bend it.
- A place said at the very end of a short beat followed by a spoken first word may not leave time for the zoom; the check then stops the render, which is the intent, but the director has no rule to prevent it yet.
- The sea set's horizon sits about 34 px above its free box's top, so the sky rule asks p3i-look-art to lower it; if the sea then looks wrong, drop "sea" from the sky-behind rule by contract change.
- The layout and checks tests draw every started thing each frame for the empty rule; test_layout.py takes about 2 minutes locally.
- The two-set rule at beat 0 must also hold with the loop's first view, which the camera returns to at the end.

## Docs

- docs/DESIGN.md: none. Line 46 ("ground and sky run past the screen edge at every zoom") holds, glides included, through the new seam contract (review round 1).
- docs/runbook.md or the visual QA steps: the render artifact now holds `critic/beat-NN.jpg`, one frame a beat; mention it where visual QA is described, at close-out.
- architecture.md section 7 (weak points): add the empty, set and place checks at close-out.
- CLAUDE.md Status at close-out (the backlog rows are written).
- lessons.md (outside this task's paths), at close-out: "An integration test that proves a new rule must be owned by the task that adds the rule, or by a task that runs after it; otherwise the conftest skips it in that session and CI. (p3i-look-contracts review round 1: test_render.py belonged to a task running in parallel with the checks task.)"

## Evidence

- Review round 1, `.venv/Scripts/python.exe -m pytest -q -o pythonpath=.harness/reviews -p run_all_owners tests/visuals/board/test_scenery.py`: 97 passed, 56 failed, all unbuilt task-45 work: the two sky rules as before (32) and the new seam test (24: every set but sky has no single ground-line path from edge to edge at `ground` at t 9.0; the rim-fill half passes for all 7 sets, sky's 4 cases pass). The ground-line part runs at t 9.0, 9.5 and 20.0, so a moving water line must meet the edges at every moment. `ruff check` on the changed files: clean.

- Session 4, with `.venv/Scripts/python.exe -m pytest -o pythonpath=.harness/reviews -p run_all_owners`: `tests/visuals/board/test_checks.py` gives 6 failed, the empty, set and place tests (checks.py has no such rules yet; one of them reports only `reveal`, as before); the new checks test passes now only because the place rule is not built. Final `tests/visuals/board/test_globe.py`: 34 passed, 6 failed, all unbuilt work: the two coast tests and four map-zoom tests (Greece 40 px, Delhi 2 px, Texas 65 px, Gulf of Mexico 94 px at done + 0.4 s); the zoomed ring guard passes. Probe rerun with r and beat neighbours printed (numbers under What changed). `.harness/tests`: 90 passed. `ruff check tests pipeline`, `mypy --strict pipeline/` and `tests/docs_check.py`: clean.
- Session 3, all with `.venv/Scripts/python.exe -m pytest` (the venv has no stray `tests` package, so the ENV issue below does not apply there):
  - `tests/visuals/board/test_layout.py`: 34 passed, 3 failed, the three new rules against the current layout (Greece 11 px in antikythera beat 2, a 2.73 s empty run, beat 0's resting view across two sets).
  - `tests/visuals/board/test_scenery.py -k "sky_behind or under_the_ground"`: sky-behind passes for sky only (sea, land, ice and street fail); the ground rule passes for sea and room (seabed, land, ice and street fail: kit.earth's top rolls ±10 px around ground).
  - `tests/visuals/board/test_render.py -m "not heavy"`: 16 passed, 2 failed (sentence-end captions, critic frames), both not built yet. The `Compose` stand-in now also stubs `frames.jpeg`, so the existing render tests stay off FFmpeg once render writes critic frames.
  - Tests owned by tasks not done skip under the conftest, so red runs use `-o pythonpath=.harness/reviews -p run_all_owners` (`.harness/reviews/run_all_owners.py` lifts only the not-done skips). With it: test_layout, test_render and test_schema_board give 74 passed, 5 failed, exactly the new rules; test_globe fails only `test_a_country_is_coloured_over_the_coasts` (Greece, Texas: the accent fill comes before the coast line); test_director_board fails as a whole because p3i-director is not built, so the two swim tests are unverified until then.
  - The `tiny` fixture's beat 0 moved from sea to seabed: it has a diver, and the locked `test_the_fixture_plans_have_no_problems` expects board_problems(tiny) to be empty under the new swim rule.
  - `ruff check tests pipeline`: clean. `mypy --strict pipeline/`: clean. `python tests/docs_check.py`: passed.
  - Full suite `pytest -q -m "not heavy" tests .harness/tests`: 2708 passed, 802 skipped, 28 deselected (the new tests skip there, as above).
- Session 2: `python -m pytest -q tests/visuals/board/test_checks.py` gives 27 passed and 6 failed, and the 6 failures are exactly the new-rule tests. checks.py does not implement empty, set or place yet, so p3i-look-checks makes them pass. A `python -c` reference measure of the three rules matched each scene as designed: clean has an empty run of 0.5 s, both resting views inside a set and a 176 px place zoom; no zoom gives 37 px; the late calendar gives an empty run of 1.5 s.
- The ENV issue below hits only files that import from `tests` (test_render, test_layout). Workaround for later sessions: run `python -c "import sys,types; m=types.ModuleType('tests'); m.__path__=['tests']; sys.modules['tests']=m; import pytest; sys.exit(pytest.main([...]))"`. This is untried; ENV_ISSUE.md still needs this correction.
- Session 1: local tests could not run: `tests` resolves to a stray `tests` package in the global site-packages (`ImportError: cannot import name 'media' from 'tests'`); the repo has no `tests/__init__.py`. Three tries, see ENV_ISSUE.md. The new tests are unverified until CI.
- Frames read: golden 10, 20 and 60 s.
