# Handoff: p3i-scene-contracts (Architect, wave 5)

## Goal
Contracts for wave 6 to 8 of Phase 3i: the BoardPlan schema, the built-scene types, stubs and locked tests for
p3i-layout, p3i-checks, p3i-render and p3i-director, fixture plans, and the deletions the retirement left in
locked files (task YAML `.harness/tasks/phase3i/14_scene_contracts.yaml`).

## Status
partial, awaiting CI: all session work complete. Every step is written, proven against throwaway
implementations and committed, and the docs inside paths_allowed are edited, but 25 heavy tests were
deselected locally on a branch that deleted many constants, so it is not done until CI on a (draft)
PR is green. Left for close-out (outside this task's paths): the PRD, workflow.md, lessons.md and
threat-model edits and the file deletions listed under Docs. Session 9: step 4d (`tests/script/test_director_board.py`, 41 tests, and the board
director contract in director.py's docstring), step 6 (all proofs and the full suite) and the docs.
Session 8: `tests/visuals/board/test_render.py` (17 tests, one heavy), render contracts tightened, the
ungated render_one tests re-pointed at the antikythera board fixture, the e2e made in-process. Session 7: a
naive throwaway layout passes all 29 layout tests and the throwaway checks find nothing in its scenes;
three contract fixes found on the way (below). Session 6: the layout contract fixes the session 5 notes asked for and `test_layout.py`
(29 tests, skip until p3i-layout), committed. Session 5: main merged (voice plan,
p3i-shown-rule, R25.7 widened, lessons of 2026-12-28/29); the antikythera fixture test now ignores
`publish_after` (no queue file or fixture carries a `shots` key, so the `shots: null` strip cannot break
it); `test_checks.py` written and committed with checks contract fixes (below). Session 1: the schema, the shared
built-scene types, the layout and checks stubs, new constants, the cue helper and their test, then a
commit fixing contract errors an advisor review found. Session 2: most of step 1 (deletions). Session 3:
step 1's unstarred constants, step 2 except the test_shots_job rewrite, step 3 (fixtures), all
committed. Session 4: step 3's fix (antikythera fixture is a whole Script, test it equals the queue
file plus board) and step 2's test_shots_job rewrite (antikythera board fixture; checked against a
throwaway board shots_job, 24 passed, and the shots version, 12 failed), both committed; then the
contract fixes and render stubs an advisor review asked for before step 4 (below), committed. Steps 1
and 5 are handed to p3i-workflow-tests' YAML. Not done: the locked tests of step 4, step 6, docs.

## What changed (and why)
- `pipeline/schema.py`: `BoardDate`, `BoardPlace`, `BoardCount`, `BoardObject`, `BoardFigure` (union
  `BoardThing`, discriminated on `kind`), `BoardBeat` (scenery set, at least one thing), `BoardPlan`,
  `board_cast_ids`, and `Script.board` (optional, beside `shots`). Closed lists repeated as `BoardSet`,
  `FigureOutfit`, `FigureAction`, `FigureFace` because schema imports nothing from `pipeline`; a test pins
  them to `scenery.SETS` and `figure.Outfit/Action/Face`. `CastMember.kind` gains "animal" and "person";
  "character" and None still parse. Script refuses a board object or count subject that is not in the cast
  or whose kind is not "object" or "animal".
- `pipeline/visuals/board/types.py`: `Kind`, `Thing`, `Scene`, `seen(view)` (world box of the picture area),
  `judged_at(scene, beat)` (critic frame time). Shared by layout, checks and render, so the two parallel
  wave 6 tasks each touch one file.
- `pipeline/visuals/board/layout.py` (stub `layout`), `checks.py` (stub `problems`, `RULES`).
- `pipeline/script/validate.py`: `spoken_at` implemented (layout cannot edit validate.py and needs the
  word index of a date, place or count); `board_problems` stub for p3i-director, not wired into
  `problems()`, so the G2 render does not depend on it.
- `pipeline/constants.py`: `BOARD_NAME_EVERY_S` removed (DESIGN.md asked for it); added
  `BOARD_NAME_MAX_SURFACES` 2, `BOARD_THINGS_MAX` 3, `BOARD_SET_STATIONS_MAX` 3, `BOARD_PLACE_MIN_PX` 40,
  `BOARD_STEP_MAX` 0.15, `BOARD_ZOOM_STEP_MAX` 1.08 (derivations in the comment; proposals until G2).
- `tests/test_schema_board.py` (new, owned by no task so it always runs): 16 tests.
- `tests/test_schema_toon.py::test_cast_kinds_equal_the_constants`: now pins the four kinds and that the
  writer's `TOON_CAST_KINDS` are a subset.
- Session 2 deletions:
  - `schema.py`: `ToonMember`, `ToonBeat`, `ToonLocate`, `ToonScene` gone; `Script` docstring says
    visual.data is read by nothing.
  - `validate.py`: the ToonScene rules (`_toon_problems` and its six helpers), `_value_problem`,
    `_item_text_problems`, `_word_key`, `_COUNTER`, `_VALUE_FORMATS` (the dead `compare`/`timer`
    formats), `_BARE_COUNT` and their imports. `problems` no longer reads visual.data at all.
  - `paint.py`: the scene-painting branch (backlog line 149, security note) and what only it used
    (`_Image.scene`, `_Image.name`, the `_generate` fork, the scene case of `_flag_line`). Every call
    now carries SPRITE_STYLE_PREFIX.
  - Tests: `test_paint.py` cut to `test_acceptance` (regression: a castless script whose scenes hold
    `image` prompts makes no Flux call) and the CLI refusal test; `test_paint_sprites.py` already had
    the cap, quota, failure and report cases, gained the ported "image bytes never reach flags or
    output" test, and its painting cases now assert no call. No code reads `visual.data` any more
    (grepped `pipeline/` for `visual.data`, `.visual` and `visual[`). ToonScene cases left
    `test_schema_toon.py`, `test_batch_toon.py`, `test_beats.py` (old specs are ignored with or without
    shots) and `test_spec_rules.py` (the accent test became "old scene data is never read").
  - `tests/workflow_rules.py`: the `spike_director.yml` secret entry (the workflow is gone).
  - The backlog's "every approved script validates" test already exists:
    `tests/test_queue_scripts.py::test_acceptance` runs `validate.problems` on every file in `queue/`
    and passes. A duplicate `tests/test_approved_queue.py` was added, then emptied to a docstring
    (no delete through the shell); delete it at close-out.
  - `names_scene` left `test_validate_toon.py` (its last user was the accent test).
- Session 3:
  - `constants.py`: every retired-look name nothing reads and no test reads (TOON_* layout, motion,
    camera, effects, scene and checks numbers; SHOT_* and ACT_* but SHOT_TEXT_MAX_CHARS, SHOT_MANY_MAX,
    SHOT_YEAR_RANGE and the starred ACT_SPEED; the unstarred LOOK_*; BACKGROUND_COLOR, SET_DIM_ALPHA,
    COUNTER_STEP*, PAINTED_TEMPLATES, OVERLAY_UNIT_MAX_CHARS, OVERLAY_TIMER_MAX_S, DIAGRAM_TEMPLATES,
    DIAGRAM_BIG_STATEMENT_*, DIAGRAM_DELAY_S, DIAGRAM_STEP_S) and the comments that named them or
    schema.ToonScene. Kept TOON_* names still read: CAST_KINDS, YEAR_RANGE, PLACE_MAX_CHARS, RGB,
    CAP_LINE, CAPTION_Y, CAP_BORD, KNOCK_*, DRY_*, FOCUS, WORLD_BOTTOM.
  - Director split (step 2 above); fixtures (step 3 above).
- Session 4:
  - `tests/fixtures/board/antikythera-mechanism.json` is the queue file plus `board` (a whole Script, so
    render.yml can pass its path); `plans.py` loads it directly, exports `ANTIKYTHERA` and `TINY`, `write`
    is gone; `test_schema_board.py` gained the fixture-equals-queue-file test.
  - `tests/script/test_shots_job.py` uses the antikythera board fixture (`board` in place of `shots`).
  - `types.Scene.shows` (new, required, last field): per plan beat, the indices of the things it names,
    revisits included. judged_at is unchanged.
  - `layout.py` docstring: odd beat counts (row 1 holds ceil(n/2); the first lower set also covers the
    empty corner cell under the last upper station, so the diagonal 7 to 8 move shows no bare paper);
    a beat is revisited only when every thing it names equals one already drawn in one earlier station
    (a figure never does), else all of it is drawn in its own station; uncued things start once the camera
    has arrived; at judged_at every thing of shows[i] is inside seen(view).
  - `checks.py` RULES "reveal": also every thing of shows[beat] inside seen(view) at judged_at.
  - `board/__init__.py`: stubs `build` (traces only drawn ids, layout, refuses on problems), `frame_at`,
    `critic_frames`, plus the `__main__` command line in the module docstring (`--dry`) and render's
    use of build, captions.ass and compose_toon. `captions_ass.build_board_ass` stub (one style at
    BOARD_CAPTION_*, no highlight, pos y the centre of BOARD_CAPTION_TOP..SAFE_BOTTOM_PX).
  - `18_director.yaml`: direct and redo take keyword `unusable` (cast ids left out of the offer).
    `19_workflow_tests.yaml` notes: shots_job supplies `unusable`, paint skips persons, the clever-hans
    horse relabel to "animal", the starred retired-look constants.

- Session 5:
  - `tests/test_schema_board.py`: the fixture-equals-queue-file test drops `publish_after` on both sides
    (the queue moved antikythera to 9999-12-31 when it was posted by hand).
  - `tests/visuals/board/test_checks.py` (27 tests, skip until p3i-checks): a clean two-set scene from
    real library calls (seabed with the printed name, land, calendar, copies of a synthetic Traced, a
    pointing figure, a vanishing object, globe, lettered "1,200", object), camera gliding to the name at
    zoom 1.5 and back; one broken scene a rule with the exact rule set expected (the cut-off count
    expects {count, reveal}, since its box leaves the picture too). Run against the throwaway
    `.harness/reviews/checks_impl.py` with
    `PYTHONPATH=.harness/reviews LOOM_TASK=p3i-checks .venv/Scripts/python.exe -m pytest -p patch_checks
    -p no:cacheprovider tests/visuals/board/test_checks.py`: 27 passed, 166 s (the naive throwaway draws
    scenery every few frames; a real one should cache, but the CI time is the implementer's to watch).
  - `checks.RULES` fixes the clean scene exposed: the done frame is the first frame more than 1 ms after
    cue + done (at float share 0.9999 `draw_object` still shows ink outlines, at 1 one ink fill, which
    looked like shrinking); figure motion is the largest move from the second's first pose within the
    second, as test_figure.py measures (endpoint comparison failed a real pointing figure); the name may
    stand on scenery only (R25.7), all three words in order, "covered" means a later mark's point inside
    a lettering box or a later fill over a lettering centre; a lettered count compares text without
    commas to `count`.

- Session 6:
  - `layout.py` docstring: every scenery Thing is cued at 0 with its first beat's end as length (a set
    is drawn before the camera gets there; `clean()` in test_checks.py already does this); every thing
    but a figure lies in its station's free box; a figure's x is in the free box and it stands on the
    set's ground, in a sky set on the free box's bottom (the sky's ground is its box bottom, which the
    picture area cannot show without bare paper); the place-size rule now holds only when a place is its
    beat's only thing, at judged_at (the globe has states, countries and seas, no cities, and a 20x zoom
    cannot fit beside other things); the name goes only where its hold fits the step limits and the other
    rules (a one-station set at a row's end needs about zoom 3.4), none otherwise; travel may run into
    the next beat when its first thing is unspoken (antikythera beat 0 is 1.26 s with the count done by
    about 0.88 s, so 11 frames are left before beat 1 and one station needs about 13).
  - `constants.py`: the BOARD_PLACE_MIN_PX comment says "a place that is its beat's only thing".
  - `tests/visuals/board/test_layout.py` (new, 29 tests): five scripts (antikythera, tiny, tiny with a
    sky beat 0, tiny whose beat 1 is a lone place, tiny with "Fifty" coins), synthetic Traced drawings
    (bronze-gear about 1,200 points a cell at done, so 35 copies, about 42,000, must be thinned). After
    an advisor review: the lone-place rule says "where the step limits allow that zoom after the reveal,
    else as large as they allow" (a place's focus exists only from `done`, and a place on the beat's
    last word has judged_at at its done frame, so Delhi's 20x could never fit); the in-view test also
    checks the first frame after each cue. Covers beats, two-row
    stations, the odd corner, set sharing (beats 0 and 1 share, 7 and 8 do not), scenery cue, spoken
    cues (place on `said`, word 16), unspoken cues inside the beat, free boxes, figure on ground and in
    the sky, a date range on one calendar, copies count and budget, lettered count with no subject and
    over 40, lone place size, shows, revisits (rock lump of beat 1 in beats 4 and 7, computed reachable),
    figures never revisited, camera steps and zoom, paper (3 x 3 points of screen(view) on a set), loop
    end, no repeated key view, in view at done frame and at judged_at, the name on antikythera (1 or 2
    sets, held), and the three refusals. Imports and the five scripts parse; the tests skip without
    LOOM_TASK. Not yet run against any layout.

- Session 7:
  - Proof: `.harness/reviews/layout_impl.py` (gitignored, about 400 lines: one view per beat, the least
    zoom that frames the beat's boxes, glides sized by simulating both step limits, revisits when both
    legs fit, the name on the first printable set whose leftmost beat can frame it with its things),
    plugin `patch_layout.py`. `test_layout.py`: 29 passed in 3.6 s. `layout_checks.py` runs
    `checks_impl.problems` on its antikythera and tiny scenes: 0 problems each (154 s).
  - `trace.thin` (new, public): closed Douglas-Peucker on the ring's own points. `simplify` now calls it
    on the edge middles. Layout's docstring said to thin copies with `trace.simplify`, which moves every
    point to an edge middle and so cuts the corners of an already traced ring; it now says `trace.thin`.
    Test `test_trace.py::test_thin_keeps_the_corners_of_a_traced_ring` (a 4-point square stays exact).
  - Dates: layout said "two dates in one beat share a calendar, earlier year first", which breaks
    `len(shows[i]) == len(plan things)`, and `timeline_years` already refuses a reversed range. Now: a
    date is one calendar of `timeline_years(start, end)`, start above end, and `board_problems` refuses
    two dates in one beat. The owed reversed-range test is moot; the range test is renamed
    `test_a_date_range_is_one_calendar_start_first`.
  - Loop: `checks.RULES` "camera" said "the last frame's view is the first frame's", but a voice rarely
    ends on a frame, so a layout that meets its own contract (view at `duration` is the first) failed.
    Now checks sample every frame up to `duration`, then `duration`, and compare the view at `duration`.
    New test `test_checks.py::test_the_loop_is_judged_at_the_duration_not_the_last_frame` (still gliding
    at the last whole frame; proven to fail against the old `round(duration x FPS)` sampling and pass
    with the new). `checks_impl.py` updated to match.
  - Thinning, after an advisor review: the layout docstring now says rings left with under 3 points are
    dropped and a tolerance past width / 20 raises ToonError, and names `validate.number_words` (renamed
    from the private `_number_words`) for reading a count's number. `test_layout.py`'s bronze-gear is now
    a 4-point square with a dense ring and 40 small rings; the copies test asserts the first copy's
    silhouette is still a square (proven to fail when the throwaway uses `trace.simplify`).
  - Geometry, corrected: an upper-row view may hang into the row below (every upper column has a set
    under it, the odd corner too, so the sets always form one full rectangle). So upper-row figure
    beats work at zoom 1; only lower-row figure beats need about 1.47 (soles at 1498 under a frame that
    must end at 2 x HEIGHT). The throwaway put lower-row figure beats' things in y 860 to 1440 of the
    station and every other beat's in 628 to 1300. Tiny's beat 0 to 1 glide (about 1,200 px at zoom 1)
    fits before the count's cue at 2.52 s once the figure is cued on arrival (0 s).
  - Throwaway bug that the contract already covered: the first unspoken thing is cued on arrival even
    when a spoken thing comes before it in plan order.

- Session 9:
  - `pipeline/script/director.py` module docstring: the board director contract p3i-director builds
    (schema of beats and things with closed enums and no place enum, prompt contents, `parse(answer,
    script, unusable=())`, `direct` and `redo` with keyword `unusable`, redo's prompt with the plan as
    json.dumps and only failed reasons). The shot plan code stays live until p3i-director.
  - `validate.board_problems` docstring: text rules name the fields (start, end, place, said, number);
    SHOT_TEXT_MAX_CHARS holds only for start, end and number (the antikythera fixture's said "Greek
    island of Antikythera" is 27 characters and two world.json names, "Newfoundland and Labrador" and
    "Australian Capital Territory", are over 24: a place is bounded by being a known name, said by
    being spoken); a palette name check for tints; a missing tint is the schema's (Script refuses it).
  - Bug fix in `validate.spoken_at` (session 1 code): `said` went through `number_words`, which drops
    every "and", so "Newfoundland and Labrador" could never be found. It now drops an "and" only inside
    a number, as for the beat (`_without_and(_beat_words(said))`). Regression test
    `tests/test_schema_board.py::test_spoken_at_keeps_an_and_outside_a_number` (failed before the fix).
  - `layout.py` docstring: board_problems wins for director plans (a subject count over SHOT_MANY_MAX
    is refused); lettering it is layout's fallback for plans that never went through board_problems.
  - `tests/script/test_director_board.py` (new, 41 tests, skip until p3i-director): the schema's closed
    lists (scenery, kinds, outfit, action, face, palette, subject and tint id enums), place with no
    enum, people and `unusable` ids never offered, the prompt (beats, loop line, every closed list, a
    sample of the place names), parse (own fields only, beat order, nine breakages, every broken beat at
    once, the DIRECTOR_PROBLEMS_MAX cap), direct (director model, every problem in the retry, the latest
    reason on giving up, Gemini errors at once), redo (once, plan and failed reasons only, no retry,
    needs a plan); board_problems (both fixtures clean, lettered fifty clean, eight beat breakages on
    antikythera, four number and text breakages on tiny, copies over the limit, wrong length, palette
    tint) and `validate.problems` including board_problems. Cases where a stated figure is not shown use
    figures no earlier beat shows, so p3i-shown-rule's "that beat or an earlier one" keeps them valid.
  - `18_director.yaml` notes: shot_problems and its always-run tests (test_beats.py,
    test_director_fixes.py) stay until p3i-workflow-tests; wire board_problems into problems. The
    critic reads no shot plan (grepped), so it needs no contract change here.

## Decisions made
- The director names words only: a count is `number` as written ("thirty five"), the drawn count comes
  from it, never from a separate int. No `who` on a figure (YAGNI).
- A thing's `length` is the time from its cue to its beat's end. `judged_at` is the later of
  CRITIC_FRAME_AT through the beat and the last reveal end of the beat's things, so a date on the beat's
  last word is still drawn in the critic's frame and the frame stays inside the beat.
- Copies are counted from marks: `props.copies` gives count x len(cell) marks, so `Thing.count` (from the
  plan) and `Thing.cell` (marks a copy) let checks count what is drawn, not what layout claims.
- Checks report "beat <i>: <rule>: ..." with the rule from `checks.RULES`, so each test can assert only its
  rule fired.
- The world is built in each worker (`Thing.draw` and `pose` are closures), as the YAML says.
- Stations are WIDTH x HEIGHT world px (the whole frame at zoom 1) and the zoom never drops under 1, so the
  sets cover every edge (DESIGN.md: no bare paper). New rule "paper" in checks; `types.screen(view)`.
  Risk: `scenery/kit.py` was tuned on 1080 x 1500 columns; judge the taller column at G2.
- Stations run in two rows, the second right to left, so the last beat sits under beat 0 and the loop's
  return fits BOARD_STEP_MAX (a single row would put the last station about 11,000 px away).
- A repeated thing is revisited only when the camera can get there within the step limits; otherwise it
  is drawn again. "Same thing" is equal kind and fields.
- `BoardPlan.tints` (palette names, checked by board_problems) colours every traced object, as
  `ShotPlan.tints` did. `BoardPlace.said` is the beat's own words for a place ("Greek island of
  Antikythera" for Greece), the cue word.
- Copies over BOARD_POINTS_MAX: layout thins the rings with `trace.thin` at a rising tolerance, drops
  rings left with under 3 points, and refuses past a tolerance of width / 20 (session 7). Measured: the
  traced bronze-gear is 730 x 724 px, 1 + 47 rings, 2,408 points; its cell fits 35 copies (342 points)
  at a tolerance of about 24 px (278 points, 1 + 17 rings). rock-lump and shipwreck hold 3,407 and 4,435
  points (`.harness/reviews/measure_gear.py`).
- `stays` covers dates, counts and objects only (a globe turns, a figure blinks, scenery moves), over
  screen(view). `reveal` checks each thing is in view at cue + done and judged_at lies in the beat.

## Remaining work, session 8 notes (done in session 9)
4c is done. Next session: 4d (`tests/script/test_director_board.py`: step 2's rule list under
"Remaining work, in order", `unusable` left out of the cast enum, `board_problems` refusing two dates in a
beat, and settle the count-over-SHOT_MANY_MAX question below), then step 6 and Docs. Session 8 did:
- `pipeline/visuals/board/__init__.py`: every step is called through its module (sprites.load,
  trace.trace, layout.layout, checks.problems, ink.frame, frames.frames, frames.jpeg,
  captions_ass.build_board_ass, compose.compose_toon, compose._wav_seconds), so tests can fake them;
  `build` loads each drawn id once; `render`'s video length is compose._wav_seconds(voice) (the length
  compose_toon counts frames from), `build` runs before anything is written, under.ass and over.ass
  have no events, the frame function is a partial of a module-level function (pickled into workers).
  The stale "G2 run" wording is now "the visual QA render of p3i-render".
- New stub `pipeline/visuals/board/__main__.py` (`main(argv) -> int`; exit 0 or 2 with one stderr
  line; --dry writes a silent voice.wav of the dry length and loads no model).
- `render_one.py` docstring: after validate.problems, ScriptRejected("no whiteboard plan (board)") for a
  script with no board, before any step (p3i-render). Not in validate.py: weekly scripts have no board.
- Ungated tests re-pointed so they pass now and after the refusal: `tests/test_render_one.py` SAMPLE is
  `plans.ANTIKYTHERA` (test_render_one_board imports it; its parametrize over plain, cast and shots is
  now the one board script, name kept); `test_render_one_validate.py`'s good script is the antikythera
  fixture, and the URL-title test asserts its message (it would pass on the missing board otherwise).
- `tests/test_render_one_e2e.py::test_acceptance` runs in-process with the Fakes (subprocess ignored
  monkeypatches); the full-length proof is p3i-render's visual QA render, the caption checks moved to
  test_render.py's build_board_ass tests.
- Proof: throwaway `.harness/reviews/render_impl.py` with plugin `patch_render.py` (gitignored), run
  with `PYTHONPATH=".harness/reviews;." LOOM_TASK=p3i-render .venv/Scripts/python.exe -m pytest -p
  patch_layout -p patch_checks -p patch_render -p no:cacheprovider -q tests/visuals/board/test_render.py
  tests/test_render_one*.py`: 38 passed, 1 skipped (the heavy test). Against the stubs every test_render
  test fails on NotImplementedError except the render_one refusal (AssertionError, render_one unchanged).
  Found on the way: ASS colours compared without case.
- **Unproven:** `test_render.py::test_acceptance` (heavy, CI only; the frame workers would not load the
  plugins anyway). Its assertions are only what the contract states (size, duration, files, one JPEG a
  plan beat); p3i-render's CI run is its proof.
- After an advisor review: the render test now unpickles the frame function and checks it draws
  frame_at of the built scene at two times with one build (a blank or per-frame-building draw would
  have passed); fakes take the real parameter names (a keyword call would have failed); the caption
  test compares every unchanged style field and the override-stripped Dialogue lines with build_ass;
  the "no whiteboard plan (board)" text is pinned for render_one and the CLI (the CLI refuses before
  writing voice.wav). `media.extract_golden_frames` still has a caller (render.yml), nothing orphaned.
- For 4d (advisor): read `18_director.yaml`, the p3i-shown-rule YAML, `board_problems` in validate.py,
  director.py and `git show e3ef99e:tests/script/test_director.py`. director.py stays live until
  p3i-director: do not stub it out; first check the board director's names and signatures are written
  where p3i-director reads them (write that contract if not), and that `18_director.yaml` lists
  `test_director_board.py` under `tests:`. Counts over SHOT_MANY_MAX: board_problems wins for director
  plans, layout's lettering is the fallback for plans that never went through it; say so in one
  sentence in the layout docstring and keep both tests.
- For step 6 (advisor): run `render_impl.build` with the layout and checks patches on antikythera with
  its real images (`queue/images/antikythera-mechanism`); `layout_checks.py` uses synthetic drawings,
  and p3i-render's first real run is exactly this build. A problem there is a contract contradiction.
- Session 7's unconfirmed runs are confirmed: `test_checks.py` with patch_checks 28 passed;
  `layout_checks.py` 0 problems on tiny, sky, lone_place, fifty and antikythera.

## Remaining work, session 7 notes
4b is proven and committed. Next session: 4c, then 4d, step 6 and Docs (session 5 notes and "Remaining
work, in order" below). Also open:
- `board_problems` refuses a count over SHOT_MANY_MAX with a subject, while layout letters it and
  `test_layout.py::test_a_count_over_the_copies_limit_is_lettered` ("fifty") tests that path. Both can
  stand (layout must not crash on a plan board_problems never saw, since the visual QA render does not
  run it), but settle it in 4d and say which one wins in the layout docstring.
- 4d's director tests also owe: `board_problems` refuses two dates in one beat.
- Unconfirmed at rotation (re-run first): the whole `test_checks.py` with patch_checks (log
  `out/logs/checks_all.log`, 23 dots passed, none failed so far) and `.harness/reviews/layout_checks.py`
  on all five scenes (tiny, sky, lone_place, fifty, antikythera; log `out/logs/layout_checks.log`).
  `tests/script tests/factcheck tests/test_docs_check.py tests/test_schema_board.py`: 1199 passed after
  the number_words rename; ruff and mypy clean.
- The throwaway files stay in `.harness/reviews/` for p3i-render's proof (4c): `layout_impl.layout`
  gives real scenes for a throwaway `build`.

## Remaining work, session 6 notes (done in session 7)
4b was written, not proven. Session 7 did:
1. Write a throwaway layout in the gitignored `.harness/reviews/layout_impl.py` with a plugin like
   `patch_checks.py` (`patch_layout.py`: `layout.layout = layout_impl.layout`). Run
   `PYTHONPATH=.harness/reviews LOOM_TASK=p3i-layout .venv/Scripts/python.exe -m pytest -p patch_layout
   -p no:cacheprovider -q --tb=short tests/visuals/board/test_layout.py`. Build each scene once (the tests
   cache); never draw scenery per frame.
2. Then run the throwaway checks (`checks_impl.problems`) on the antikythera and tiny scenes outside the
   locked tests. A problem there is a contract contradiction: fix the contract, not the test.
3. Likely weak spots to settle while doing it: the figure's feet tolerance (1 px; an action may lift a
   foot, so measure at the done frame), `free box` for the corner-cell set (counted as a station, so its
   kit plan has one more column), whether the name fits in antikythera (a candidate: station 3's object
   and the name between stations 3 and 4 framed together at zoom 1, about 719 px wide of 864), and
   whether beat 7's revisit (five stations, about 2.1 s of travel) leaves beat 6's critic frame intact.
   Beat timings at dry speed: `.harness/reviews/layout_beats.py` (pytest -s).
   Hand feasibility at zoom 1 (frames needed by a smoothstep glide at BOARD_STEP_MAX, against the time
   there is): beat 4's revisit about 25 frames, 12.37 to 15.83 s free; beat 7's about 63 frames, 28.73
   to 33.56 s after beat 6's critic frame; tiny's loop climb about 23 frames of about 43; the name fits
   in beat 3 (free box plus name about 719 of 864 px). Tightest: tiny beat 0 to 1, about 22 frames from
   judged_at (1.76 s) to the count's cue (2.52 s) against 22.2 needed for a full row: works only with
   the figure cued at the beat start and the two views closer than a full row. Prove that one first.
   Also owed: a reversed date range case for "earlier year first" (the antikythera range is already in
   order, so that test cannot fail).
   Against the stub with `LOOM_TASK=p3i-layout`: all 29 fail on NotImplementedError only.
4. Then 4c, 4d, step 6 and Docs, per the session 5 notes below.

## Remaining work, session 5 notes
Step 4a is done. Next: 4b, 4c, 4d (order below), then step 6 and Docs. Found in session 5, settle in 4b:
- **Geometry (measured).** At box (0, 0, 1080, 1920) every PRINTABLE set puts its free box at y 614 to
  1440 and its ground at 1498; with 2 stations the printed name sits on the column seam at about x 814 to
  1032, y 1268 to 1385, letters 31 px. To keep screen(view) on a set of bottom Y and see a point at y,
  zoom >= 608 / (Y - y); sideways zoom >= 162 / (right - x). So a figure's soles at 1498 need zoom about
  1.44 (seen height then about 711 px, hat and raised arms included), the name about 1.14 held 1 s, and
  at zoom 1 nothing below y 1312 is in the picture area (the free box's last 128 px sit under the
  caption). Travel frames scale with zoom: N >= 1.5 x distance x zoom / 130, so 13 and 23 frames at
  zoom 1 become about 18 and 32 at 1.44. Recompute tiny's loop and antikythera's early beats before
  pinning anything.
- **Sky (done, session 6).** The sky set's ground is its box bottom, so a figure standing there can never pass
  both reveal and paper. Fix the layout contract (for sky the figure stands on its free box's bottom, or
  board_problems refuses a figure in a sky beat; the first is simpler) and test it.
- (Done, session 6.) Layout docstring must also say things go in free box ∩ the picture area of the view that frames them.
- **4c:** read `25_voice_contracts.yaml` and `29_voice_wire.yaml` for overlap with the render_one tests
  first. G2 now comes after p3i-voice-wire (17_render.yaml), so "the G2 run" wording in
  `board/__init__.py` and the e2e note below is stale: the p3i-render run is a visual QA render.
- **4d:** p3i-shown-rule (lands before p3i-director) will reject a plan that leaves out a spoken place,
  year or count. Check the antikythera and tiny boards against their narration now and keep the
  director tests to plans that pass it.
- Lessons merged 2026-12-28/29 checked against the contracts: missing glyph already raises in
  `ink.letters`; the globe turns to the place with no roll (no ruled border); no spoiler in the first
  frame and the loop join without fade are not checkable from data here (the reveal mark arrives with
  p3i-voice-writer); recorded, no contract change.

## Remaining work, in order (for the next session)
Session 4 state: steps 1, 2, 3 and 5 are done or handed to `19_workflow_tests.yaml` (starred constants,
person skip, animal relabel). Only step 4 and step 6 are left; their notes below still hold, with the
session 4 contract changes (Scene.shows, odd counts, revisit rule, critic frame, render stubs, the
`build_board_ass` caption) on top. Order the advisor gave for step 4, one commit a file:
(a) `test_checks.py` with a throwaway `checks` kept in the gitignored `.harness/reviews/`;
(b) `test_layout.py` with a throwaway `layout`, then run the throwaway checks on its antikythera and tiny
scenes outside the locked test (finds contradictions such as an odd count's corner); synthetic `Traced`
shapes in layout tests, one cell of about 1,000 points; test a 15-beat (odd) case;
(c) `test_render.py` (build refuses problems and loads only drawn ids, `build_board_ass` non-heavy caption
test: one Dialogue a word, no colour override, pos y as specified, style values; render_one refuses a
script with no board before voicing; the one heavy `tiny` render) and the render_one re-pointing: every
always-run test in `tests/test_render_one_board.py` renders SAMPLE, CAST and the shots FIXTURE, none with a
board, so p3i-render could never go green. Move their success paths to `plans.ANTIKYTHERA` (fakes stay),
keep their names (grep workflow.md), and make the e2e non-heavy with faked steps and its caption checks
moved to `build_board_ass`;
(d) `tests/script/test_director_board.py` (step 2's list of rules, plus `unusable` left out of the cast
enum of direct and redo).

1. **(Done, session 4: handed to p3i-workflow-tests.) Deletions, what is left: the starred constants.** `.harness/reviews/scan_unused_constants.py`
   (gitignored; run with `.venv/Scripts/python.exe -m pytest -q -s .harness/reviews/scan_unused_constants.py`)
   prints every name nothing in `pipeline/`, `assets/` or `.github/` uses, `*` marking names a test reads.
   It skips tuple assignments (`A, B = ...`); check those with `git grep`. Session 3 deleted every
   unstarred retired-look name (and the unused tuple lines of TOON_*, SHOT_*, ACT_*); 94 remain, all
   starred except `CARD_ACCENT_RGB`, kept because `OVERLAY_NUM_RGB` and `DIAGRAM_ACCENT_RGB` are defined
   from it (it goes with them). Delete with the Edit tool only:
   - Starred retired-look names (`VISUAL_*`, `OVERLAY_*`, `DIAGRAM_*`, `IRIS_*`, `FOG_*`, `RIPPLE_*`,
     `PARTICLE_*`, `MOTION_LAYERS`, `KB_UPSCALE`, `IMAGE_FIT`, `TRANSITION*`, `CHAIN_*`, `ASS_LAYER_*`, `CAMERA_MOVES`, `DEFAULT_CAMERA`, `DEFAULT_SET`, `SCENE_FADE_S`,
     `SCENE_TAIL_S`, `PAN_PX_PER_S`, `PUSH_IN_SCALE`, `IMAGE_PROMPT_MAX_CHARS`, `IMAGES_PER_VIDEO`,
     `LOOK_SETTINGS`/`RGB`/`LAND`/`VIGNETTE`/`SHADOW_ALPHA`/`GRAIN`, `ACT_SPEED`, `SHOT_MIN_S`,
     `RESPEC_BLOCKED_WEEKDAYS`, `GLOBE_S`): each needs its test lines cut too; grep workflow.md first
     (docs_check fails on a mapped test function that disappears). They block nothing, so do them only
     after steps 2 to 4; if they do not fit, add them to p3i-workflow-tests' YAML notes (it already
     clears ShotPlan and its `SHOT_*`) so they have an owner.
   - Starred names that are not a retired look (tolerances, `CHANNEL_NAME`, `GEMINI_FREE_DAILY_REQUESTS`,
     `CRITIC_ATTEMPTS`, `FACT_*`, `GOLDEN_*`, `YOUTUBE_DESCRIPTION_MAX_BYTES`, `TIKTOK_SYLLABLES`,
     `TARGET_SYLLABLES`, `RENDER_BUDGET_S`, `CAPTION_BAND_TOP_PX`): keep; tests or docs use them as
     limits. Note for p3i-render: `CHANNEL_NAME` is read by no pipeline code.
   - Kept on purpose: `pipeline/visuals/art.py`, its lock line and `tests/visuals/test_sets_art.py`.
     workflow.md's R20.4 row names `test_sets_art.py::test_acceptance`, and docs_check fails when a mapped
     test function is gone; workflow.md is outside this task's paths. Delete all three at close-out
     together with that row (listed under Docs). They read `SET_IDS`, `SET_DEPTHS`, `SET_LAYERS`,
     `SET_SHAPES_MAX`, `SET_LAYER_MARGIN_PX`, `SETS_DIR` and `DRIFT_PX_PER_S`: keep those until then, and
     check at close-out whether `assets/sets/` has any other reader.
2. **(Done, session 4.) Director split: rewrite `tests/script/test_shots_job.py` for board plans.** The
   rules for `test_director_board.py` below are still owed (step 4 d). Done in session 3:
   `test_director.py` and `test_director_counts.py` emptied to a docstring (delete at close-out);
   `test_director_fixes.py` keeps its beats, shot_problems and critic tests (its request and feedback tests
   are gone); `18_director.yaml` now gives p3i-director `pipeline/script/shots_job.py` and lists
   `test_shots_job.py` under its `tests:`, so that file skips until p3i-director is done. Its notes claim
   the file was rewritten for board plans: it still tests ShotPlan (`shots`), so rewrite it (fixture
   `tests/visuals/board/plans.py`; `shots_job` writes `board`; the reused `tests/visuals/shots/kit.py`
   goes). The rules the deleted director tests held must come back in `test_director_board.py`: closed
   lists (cast ids, scenery, outfits, actions, faces, palette, count range) in the response schema, the
   place list in the prompt but not as an enum (491 names), every problem in one retry, the feedback cap
   (DIRECTOR_PROBLEMS_MAX, REASON_MAX_CHARS), the latest reason in a later retry and in the flag, the
   director model is not the writer's, Gemini errors pass through at once, redo has no retry and is told
   the failed reasons. The old file at e3ef99e (`git show e3ef99e:tests/script/test_director.py`) is a
   template (its `Fake` and `install`). `test_critic.py` pins no question text.
3. **(Done, session 4, both fixes.) Fixtures.** `tests/fixtures/board/antikythera-mechanism.json` (15 beats; draws
   shipwreck, rock-lump, bronze-gear only), `tests/fixtures/board/tiny.json` (a full Script, id
   `board-tiny`, no cast, 2 beats plus a two-word loop, about 6.4 s at TOON_DRY_WORD_S),
   `tests/visuals/board/plans.py` (loaders), and two tests at the end of `tests/test_schema_board.py`
   (every date, place and count is found by spoken_at in its beat; only painted objects are drawn).
   **Fix (blocks G2):** the antikythera fixture is a bare BoardPlan, but render.yml passes a path to
   render_one, which parses a whole Script. Make it a full Script (the queue file plus `board`, id
   `antikythera-mechanism` so images load by id), load it directly in `plans.antikythera()`, add a test
   that the fixture minus `board` equals the queue file, and drop `plans.write` if unused.
   **Fix (before test_layout.py):** layout's revisit rule ("equal kind and fields") would send beat 12's
   figure (plain/look, land) back to beat 6 in the room, and beat 13's doctor/point back to beat 8.
   Done in the layout docstring (session 3: "A figure is always drawn in its own beat's set, never
   revisited"); test it in test_layout.py.
4. **Locked tests**: `tests/visuals/board/test_layout.py` (never calls checks), `test_checks.py` (hand-built
   Scenes, never calls layout; one broken scene a rule, one clean; a count whose right column is off the
   frame at its cue), `test_render.py` (at most one heavy test; only drawn images are loaded; render_one
   refuses a script with no board before voicing), `tests/script/test_director_board.py`. Re-point
   `tests/test_render_one_e2e.py` and any other render_one test at a board fixture (backlog line 147).
   Layout points to test: at most 3 stations a set, dates in order, name zoom meets BOARD_NAME_MIN_PX, a
   city at least BOARD_PLACE_MIN_PX, a repeated thing is revisited not redrawn, last view equals first.
   The clean scene in test_checks.py is built from the real library functions (scenery, calendar, globe,
   copies, numeral, figure, a traced object), one of each kind: synthetic marks would hide false failures
   until p3i-render, which refuses any scene with problems.
   - **Heavy tests (task YAML: one, a few seconds).** `test_render_one_e2e.py::test_acceptance` is a full
     length heavy render and cannot use `tiny` (it asserts TIKTOK_SECONDS; validate.problems refuses a
     script that short). Make `tiny` through `board.render` with `toon.dry_timings` the one heavy test in
     `test_render.py`. Turn the e2e into a non-heavy test with voice, align and `board.render` faked
     (keep the function name; grep workflow.md for its mapping first) and record that the G2 run is the
     full-length proof. The e2e docstring still says "SCRIPT_PATH is still the plain sample".
   - **Stubs for p3i-render** in `pipeline/visuals/board/__init__.py` (its notes: build, frame_at,
     critic frames, render through compose.compose_toon with board/frames.py): add their signatures and
     docstrings before writing `test_render.py`.
   - **Check the camera can meet the limits before pinning a layout case** (lessons 2026-12-15). At zoom 1
     BOARD_STEP_MAX allows about 130 px a frame (0.15 x 864 seen width); smoothstep peaks at 1.5x the
     mean, so one station sideways (1080 px) needs about 13 frames and one row down (1920 px) about 23.
     Antikythera beat 0 is three words and its count must stay in view to cue + done: if fewer than about
     13 frames are left before beat 1's first word, an uncued thing cannot start on the beat's start, so
     the contract must let uncued things start when the camera arrives and no test may pin their cue to
     the beat start. Tiny's loop is two words and climbs a full row: it fits at TOON_DRY_WORD_S plus the
     tail, not with compressed timings. Assert a revisit only where you computed it is reachable.
5. (Done, session 4: in `19_workflow_tests.yaml`.) Name the task that relabels clever-hans's horse (and any other animal) from "character" to "animal" in
   `queue/approved/`: G3 needs it, and p3i-workflow-tests' YAML allows only the `shots: null` strip there.
   Widen that YAML's notes or add a step; it does not block this task.
6. Run each task's locked tests and the full suite against a throwaway implementation (uncommitted); real
   stubs fail only on NotImplementedError. ruff on explicit paths, mypy, docs_check, harness tests.

## Tried and abandoned
- A scan script in the scratchpad: the lock hook refuses writes outside the project, so it lives in the
  gitignored `.harness/reviews/` and runs through pytest.
- Session 9: a board_problems test for a drawn cast id with no tint. The Script schema already refuses
  that plan, so the test could not build it; it became a palette name test only.

## Notes for later steps (session 2, from an advisor review)
- Person sprites: `schema.py` says a person is never painted, but `paint._images` paints every cast
  member. Settle before close: skip `kind == "person"` there with a test (check the key check and the
  images PR steps do not expect one jpg a member), or assign it by name in a later task's YAML.
- Step 2: no coverage threshold exists (grepped pyproject, Makefile, .github); `director.py` stays
  live with no tests until p3i-director.
- Old done YAMLs still point their `acceptance:` at the emptied files (`phase3h/08_director.yaml`,
  `26_director_counts.yaml`); the harness tests and docs_check pass with that. Leave them as history.
- Step 6: commit the stubs before trying a throwaway implementation and restore them with Write
  (`git restore` may not be allowlisted).
- Step 4 (locked tests) is the largest; start it in a fresh session.

## Known risks
- Old scripts label animals "character" (clever-hans's horse). The schema refuses them as board objects, so
  the director or p3i-workflow must write "animal"; the writer still offers only object and character.
- `spoken_at` matches spelled numbers on both sides: a plan that writes "nineteen oh one" for a narration
  "1901" may not match if spell_numbers reads 1901 as a cardinal. The same limit as `_year_problem`.
- Camera step constants are estimates, not measured on a render; G2 may move them.

## Next step
Push the branch and open a draft PR so CI runs Gate 1 with the heavy tests (this session did not push,
as told); then Gate 2 review of this branch, then close-out: the Docs items marked close-out below and the file
deletions. Then p3i-layout and p3i-checks (wave 6, in parallel).

## Docs
Done in session 9: spec.md (project layout line, Script cast kinds and no ToonScene, a BoardPlan
paragraph, the built-scene numbers in the whiteboard row), architecture.md (section 1b: the build,
layout, checks, render, render_one refusal and command line flow; section 7: station geometry and
camera step estimates), docs/DESIGN.md ("The channel's name": the name only where the camera can hold
it, the timing constant gone), spec.md section 4 (the shot look row marked retired, the shots row
names only the kept SHOT_MANY_MAX and SHOT_TEXT_MAX_CHARS, the toon script and toon renderer rows
cut to one cast row; the `write_spec` sentence, whose function is gone, removed). architecture.md line 90 still lists `art.py` (it is deleted at close-out with that line).
Owed at close-out (outside paths_allowed): PRD.md R25.7 and the ToonScene mention
(close-out), workflow.md (close-out): criterion map R20.6 (`test_paint.py` now holds the sprite-only
regression), R23.1 (`test_schema_toon.py` now holds cast cases only), R23.2 (the accent rule is gone),
R20.4 (row goes with `test_sets_art.py`), plus rows for the new tests. docs/threat-model.md line 235 cites `art.py:120` (CSO at close-out).
lessons.md (close-out, outside this task's paths): "2026-12-28: a backlog item asked for a test that
already existed (`test_queue_scripts.py`); a duplicate was written. Rule: grep the tests for the
behaviour before writing a test a backlog line asks for."
spec.md section 4 (constants) also loses the deleted TOON_*, SHOT_*, LOOK_*, ACT_*, DIAGRAM_*, overlay,
counter and set names if it lists them (grep it). workflow.md status rows for p3h-director and
p3h-director-counts may note that their tests were replaced (close-out).
Session 8 adds: workflow.md R6.2 row (close-out): the e2e is no longer a heavy golden render; it is the
in-process wiring test, and the short heavy render is `tests/visuals/board/test_render.py::test_acceptance`
(add a row for it). spec.md and architecture.md: the board command line `__main__.main`, render_one's
refusal of a script with no board, render's length from the voice wav. test_render_one_board's test
`test_every_script_renders_through_the_board` now covers the one board fixture (name kept for the map).
Session 7 adds: spec.md and architecture.md: `trace.thin` (layout thins copies with it), one calendar
a date and board_problems refusing two dates in a beat, checks judging the loop at `scene.duration`.
architecture.md section 7: replace the session 5 note below with "lower-row figure beats need a zoom
of about 1.47; upper-row views hang into the lower row, so the seam between rows can show under the
caption: judge it at the p3i-render visual QA". No doc edited this session (all owed docs are inside
paths_allowed except PRD, workflow, lessons and threat-model; do them in step 6).
Session 6 adds: docs/DESIGN.md "The channel's name": the name stands only where the camera can hold it
within the step limits, so a video may carry none; spec.md: the place-size rule (BOARD_PLACE_MIN_PX)
holds for a lone place in the critic frame, and every set is cued at 0. No doc edited this session.
Session 5 adds: architecture.md section 7 (weak points): the 1920-high station puts a set's ground
under the caption, so every figure beat needs a zoom of about 1.44 (scenery kit tuned for 1500-high
columns); judge at the p3i-render visual QA.
Session 4 adds: spec.md and architecture.md also need `Scene.shows`, `board.build`, `frame_at`,
`critic_frames`, the `python -m pipeline.visuals.board` command line and `captions_ass.build_board_ass`.
Files to delete at close-out: `pipeline/visuals/art.py` (and its `.harness/locks.yaml` line),
`tests/visuals/test_sets_art.py`, `tests/test_approved_queue.py`, `tests/script/test_director.py` and
`tests/script/test_director_counts.py` (all emptied to a docstring).

## Evidence
- Session 9 (throwaways in the gitignored `.harness/reviews/`: `director_impl.py` with plugin
  `patch_director.py`, `real_build.py`):
  - `PYTHONPATH=".harness/reviews;." LOOM_TASK=p3i-director .venv/Scripts/python.exe -m pytest -p
    patch_director -p no:cacheprovider -q tests/script/test_director_board.py`: 41 passed, then 42 after the long place name test. With the
    two-dates rule taken out of the throwaway, both two-dates cases and the problems wiring test fail
    (the first date is now "two hundred five BC", valid alone); rule restored, 42 passed; without
    LOOM_TASK, 42 skipped. Against the
    real code with LOOM_TASK=p3i-director (first 36-test version): 33 failed, 3 passed (place with no
    enum, Gemini errors at once, redo needs a plan: the old director already does these). The failures
    are TypeError, KeyError and IndexError as well as NotImplementedError, because the shot plan
    director stays live: an expected exception to step 6's "stubs fail only on NotImplementedError".
    `test_shots_job.py` against the board throwaway director and the real shots_job: 12 failed, as in
    session 4 (it still writes `shots`).
  - Real build: `render_impl.build` with patch_layout, patch_checks and patch_render on antikythera
    with dry timings and its real images (`queue/images/antikythera-mechanism`): built, 29 things,
    68.12 s, so no check problem (build refuses on any); 224 s.
  - Locked tests against their throwaways: test_layout.py 29 passed (LOOM_TASK=p3i-layout);
    test_checks.py 28 passed, 173 s (p3i-checks); test_render.py plus tests/test_render_one*.py 38
    passed, 1 skipped, the heavy test (p3i-render).
  - Full non-heavy suite plus `.harness/tests`, no LOOM_TASK, no plugins (`-m "not heavy" tests
    .harness/tests`): 2809 passed, 477 skipped, 25 deselected, 0 failed. `ruff check .` clean,
    `mypy --strict pipeline/` clean (63 files), `tests/docs_check.py` passed (also after the docs).
  - After the spoken_at fix: `tests/test_schema_board.py tests/script` 1051 passed, 66 skipped (the new
    test failed before the fix); test_layout.py with patch_layout 29 passed; `-m "not heavy"
    tests/visuals tests/test_render_one*.py tests/test_docs_check.py .harness/tests` 719 passed, 92
    skipped. ruff, mypy (63 files) and docs_check clean again. The full suite was not rerun after it.
  - Unproven: the 25 deselected heavy tests, among them `tests/visuals/board/test_render.py::
    test_acceptance` (p3i-render's): CI only.
- Session 8: proof run above (38 passed, 1 skipped). Without LOOM_TASK: `tests/test_docs_check.py
  .harness/tests tests/visuals/board tests/test_render_one*.py tests/test_schema_board.py` 482 passed,
  95 skipped. `mypy --strict pipeline/` clean (63 files), `ruff check tests pipeline` clean. No full
  suite run (step 6).
- First commit: the group `tests/test_schema.py tests/test_schema_toon.py tests/test_schema_shots.py
  tests/visuals/board tests/script/test_validate.py tests/script/test_spec_rules.py` gave 1 failed, 606
  passed, 2 skipped; the failure was the cast kinds test, which was then updated, and only
  `test_schema_toon.py` and `test_docs_check.py` were rerun (98 passed).
- Second commit: `tests/test_schema_board.py tests/test_schema.py tests/test_schema_toon.py
  tests/test_schema_shots.py tests/script/test_validate.py tests/script/test_timeline_years.py`: 330 passed
  (test_schema_board has 19).
- `mypy --strict pipeline/`: clean. ruff on the changed files by name: clean. `tests/docs_check.py`: passed
  after the first commit.
- Session 1 ran neither the full suite nor the harness tests.
- Session 2: baseline full non-heavy suite before the edits: 2830 passed, 320 skipped. After the
  deletions it had 2 failures (`test_spec_rules.py`'s accent tests, then rewritten); the rerun of
  `test_spec_rules.py test_validate_toon.py` gave 16 passed. `ruff check pipeline tests` clean, `mypy
  --strict pipeline/` clean, `tests/test_docs_check.py` plus `.harness/tests`: 106 passed, 18 skipped.
  Follow-up commit (bytes test ported, duplicate queue test emptied, `names_scene` removed): full
  non-heavy suite plus `.harness/tests`: 2854 passed, 338 skipped, 0 failed.
- Session 3: after the constants deletions, the scan reports 94 unused (from 236); `mypy --strict
  pipeline/` clean (62 files); `ruff check pipeline tests` clean; full non-heavy suite plus
  `.harness/tests`: 2854 passed, 338 skipped, 0 failed. After the director split: `tests/script
  tests/visuals/test_critic.py .harness/tests tests/test_docs_check.py` 1154 passed, 42 skipped
  (test_shots_job now skips). After the fixtures: `tests/test_docs_check.py tests/test_schema_board.py
  .harness/tests` 128 passed, 18 skipped (test_schema_board 22). ruff on the changed test files clean.
- Session 7: `PYTHONPATH=.harness/reviews LOOM_TASK=p3i-layout .venv/Scripts/python.exe -m pytest -p
  patch_layout -p no:cacheprovider -q tests/visuals/board/test_layout.py`: 29 passed. Throwaway checks on
  the throwaway layout's scenes (`.harness/reviews/layout_checks.py`): tiny 0, antikythera 0 problems.
  `test_checks.py` with patch_checks, `-k "last_view or jumps or clean or loop_is_judged"`: 5 passed.
  `test_trace.py` 14 passed. `tests/test_docs_check.py .harness/tests tests/visuals/board
  tests/test_schema_board.py`: 461 passed, 77 skipped. ruff on the changed files clean, `mypy --strict
  pipeline/` clean (62 files). No full suite run (contract docstrings, one new function, tests).
- Session 6: `test_layout.py` 29 skipped without LOOM_TASK (imports clean); the five scripts it builds
  all parse; ruff on test_layout.py, layout.py and constants.py clean. Not run against a layout; no full
  suite run (one docstring, one comment and one new skipped test file changed).
- Session 5: `tests/test_schema_board.py` 23 passed after the publish_after change. test_checks.py: 27
  passed against the throwaway checks (166 s), 27 skipped without LOOM_TASK; with
  `tests/test_docs_check.py` 34 passed. ruff on test_checks.py and checks.py clean. No full suite run
  this session (only test files and a docstring changed).
- Session 4: `tests/test_schema_board.py` 23 passed after the fixture fix. `test_shots_job.py` with
  `LOOM_TASK=p3i-director`: 24 passed against a throwaway board shots_job (restored from a scratchpad
  copy, `git status` clean after), 12 failed against the real shots version. After the contract
  changes: `mypy --strict pipeline/` clean (62 files); ruff on `pipeline/visuals/board`,
  `captions_ass.py` and the changed tests clean; full non-heavy suite plus `.harness/tests`: 2810 passed,
  387 skipped, 0 failed (fewer passes than session 3 because test_shots_job now skips until p3i-director).
