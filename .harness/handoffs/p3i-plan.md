# Handoff: p3i-plan (Architect, Phase 3i: the whiteboard look B9)

## Goal
Replace the flat cartoon shot library with the look the owner approved on 2026-12-26: a whiteboard that
draws itself in one take. The look's rules are `docs/DESIGN.md`. Done when a second, different script renders
well with no hand edits (gate G3).

## Status
Done for this step: plan, contracts and locked tests of wave 1, docs. Later waves have task YAMLs; their
contracts are written by p3i-library-contracts, p3i-scene-contracts and p3i-workflow-tests, once the wave
before them has shown what holds.

## What changed
- `pipeline/visuals/board/`: `types.py` (locked), stubs `ink.py`, `camera.py`, `trace.py`.
- `BOARD_*` and `TRACE_*` in `pipeline/constants.py`; `types.py` added to `.harness/locks.yaml`.
- `tests/visuals/board/test_ink.py` and `test_trace.py`. They skip until their task is current or done.
- `.harness/tasks/phase3i/` (21 YAMLs, re-sequenced the same day, see the next section). `p3h-retire-tests` and
  `p3h-retire` deleted.
- `docs/DESIGN.md`, and the docs listed under Docs.

## Re-sequenced: old looks go first (owner, 2026-12-26)
The owner: scrap the old look now, new design and art style only, do not wait for gate G3. `weekly-scripts` is not
paused; it keeps writing and checking scripts, and plans and paints nothing for the old look. Nothing is
published yet, so it is accepted that no video can be rendered until p3i-render.

**1. p3i-weekly-text, before Wed 2026-12-30 06:00 UTC.** Workflow only, about 620 lines out and 20 in.
- A weekly run is generate, validate, open-pr. The five shot jobs and the `shots` and `respec` inputs go. An
  approved script can no longer change in any mode, which is stricter than today.
- `repaint` stays and is the only way to paint. It paints whatever sprite `main` lacks, so scripts written
  from now on lose nothing: their cast still names the objects, and they are painted when a plan asks.
- Until p3i-workflow these scripts wait on `main` without a plan. Do not dispatch `repaint` for them before
  gate G2: it would spend the daily allowance on objects a whiteboard plan may not use.
- If it merges late, that one run goes the old way and opens a PR with old shot plans. Delete `shots`
  from its scripts before merging it.

**2. Old renderers go now**, beside wave 1. p3i-retire-tests, then p3i-retire-flat, then p3i-retire-painted.

| Goes | With |
|---|---|
| `shots/`: act, act_figure, act_stage, look, moving, posed, `__main__`, the drawers and windows of `__init__` | p3i-retire-flat |
| `toon/`: layout, scene, effects, layer, checks, `render`, `windows`; `preflight.dry_flags` | p3i-retire-flat |
| `spike/shots`, `spike/act`, `spike/director`, `spike_director.yml` | p3i-retire-flat |
| `router`, `sets`, `overlays`, `diagram`, `ass_kit.shape_event`; `compose.compose` and its painted graph; `build_ass` if unused | p3i-retire-painted |
| `respec.py`, `write_spec` with its cleaning and `_keep_cues`, `_check_spec`, `_check_overlay`, `_spec_line`; the ToonScene and painting rules in validate | p3i-retire-painted |
| Locked leftovers: the `spike_director.yml` entry in `tests/workflow_rules.py`, `art.py`, `ToonScene` and its parts, `TOON_*`, `LOOK_*`, `ACT_*`, `SHOT_*` and painting constants nothing uses | p3i-scene-contracts |
| `Shot`, `ShotPlan`, `Script.shots`, shot validation, the old director prompt | p3i-director, p3i-workflow-tests |

| Stays | Why |
|---|---|
| `shots/draw.py`, `shots/types.py` | the rasterizer `ink.paint` uses |
| the frame pool and `jpeg` of `shots/__init__.py`, moved to `board/frames.py` | p3i-render; its fixes for hangs and dead workers took long to find |
| `toon/types.py`, `sprites.py`, `globe.py`, `load_sprites`, `dry_timings`, `key_flags`, `--list` | tracing, the globe, repaint, critic frames |
| `paint.py`, `flux_cf.py`, `compose.compose_toon`, `build_toon_ass`, `ass_kit` header and text | the whiteboard path |
| `validate.beats`, `timeline_years`, place and count checks, cast rules, `director`, `critic`, `shots_job` | rewritten in place later |

- `render_one` sends every script to a `board.render` stub, so the wiring tests for voice, alignment and QA live on.
- Pose code the figure needs (`act.ik`, `act_figure.rot`) is read from git: `git show 6a1d63d:<path>`.
- Tests that go, to be confirmed by p3i-retire-tests in a scratch copy: `tests/spike/`, in `tests/visuals/shots/`
  all but the kit (pool tests move), in `tests/visuals/toon/` checks, effects, golden, layer, layout, scene and
  the render parts of wire and preflight, the router, sets, overlays and diagram tests, the `compose()` tests
  in `tests/render/`, respec, spec and statement tests in `tests/script/`, the three `test_render_one_*` files of
  the old paths. The criterion map in workflow.md names many of them.
- The old renders stay reachable: every file is in git at 6a1d63d.

**Locked tests p3i-weekly-text needs cleared.** The permission check refused these edits in the planning session
(it reads removing or skipping locked tests as undermining oversight), so none was made. They need the owner's
yes. Tried on Linux with a throwaway version of the workflow: the new test passes (37), and of the existing
weekly tests exactly these fail, because they demand what the owner scrapped.

**Approved by the owner, 2026-12-26:** these four edits, and deleting the old renderers' tests with their code ("Old renderers go now").

| File | Edit |
|---|---|
| `tests/test_weekly_shots.py` | 114 of 131 fail: they run the five shot jobs. Skip its tests when `direct` is not a job with `pytestmark = pytest.mark.skipif(...)`, never a module-level `pytest.skip`: `test_weekly_text_only.py` imports helpers from this module and would be skipped with it. Reason: p3i-workflow. p3i-workflow-tests rewrites it. The three rules that outlive the jobs (replaced images, id checks, hostile file names) are in the new test |
| `tests/test_weekly_respec.py` | 5 of 22 fail: they run the respec mode. Delete the tests. Move the helpers that three other files import (`SAMPLE`, `PAINTED`, `TOON`, `DEMOS`, `text`, `approved`, `sprites`, `checkout`, `needs_jq`) to `tests/weekly_kit.py` |
| `tests/test_weekly_images.py` | Delete `test_paint_job_paints_only_the_new_scripts`: paint no longer runs for new scripts |
| `tests/test_weekly_modes.py` | In `mode_problems` a schedule must no longer run paint and key-check (`writing` becomes generate and validate, only when there is no `direct` job). In the same edit make two rules stricter: `binding_problems` and `unready_downloads` run only while a `critic` job exists, so removing that job would switch them off in silence. Run them always. The new test already asks both of the new workflow |

Rows R20.6 and R23.5 of the criterion map in workflow.md change with them.

## Objects the library does not have
The hardest part of the plan, so it was tried first, on 49 of the line-art sprites already in `queue/images`.

| Option | For | Against |
|---|---|---|
| A. Draw every object by hand in the library | Best motion and control | Never covers the next script; needs a person or an agent per script, so not unattended |
| **B. Trace the Flux line art into pen strokes (recommended)** | Covers anything Flux can paint; already painted and keyed on the free tier; far more detail than the spike's hand-drawn props; sharp at any zoom; draws on | Moves as a whole only; Flux sometimes paints the wrong thing or fake print |
| C. Gemini writes the strokes as coordinates | Real strokes, parts could move | Crude shapes well under the owner's detail bar; more requests on the tight daily limit; free-form geometry from a model is new untrusted input |
| D. An open icon or sketch set (OpenMoji, Openclipart, Quick Draw) | Offline and predictable | No Antikythera dial or radio dish in it; mixed styles; licence work |

**Recommendation: B, with the library first and last.** In order, for every object a beat needs:
1. a library drawing, if there is one (people are always the figure, never a painting);
2. the painting, traced;
3. if the painting, the key check, the trace or the critic fails: the director's one redo no longer has
   that object in its list and shows the beat with the figure, scenery, calendar, globe or number.
   A second failure leaves the script out and flags it, as today. Nothing waits for a person.

**What was measured (2026-12-26, throwaway code in `out/`, not in git).** Images decoded with Pillow, then
`sprites.key`, `crop` and a trace in numpy.
- 44 of 49 pass the key check; all of those but one match their painting at 0.77 to 0.99. The exception is
  mechanical-turk's journal, 0.52: a page of made-up print with a modern car on it. `TRACE_MATCH_MIN` refuses
  it.
- About 300 to 6,600 points each, under 0.4 s to trace, 0.1 to 0.5 s to paint one at normal size and up to
  0.7 s at 4 x zoom on one core of a busy PC. The render budget is about 3.7 s a frame on each of 4 cores
  for 65 s of video.
- Drawn on beside the figure (horse, cabinet) it reads as one style once the outline is bold.

**Detail to expect:** a detailed ink engraving (planks, rivets, gear teeth, a horse's mane) with one flat
colour. Better than the reference's wreck in drawing, plainer in colour. No moving parts. If one flat colour
looks too plain at G2, the areas enclosed by ink can be coloured separately later; not built now.

**What code cannot see:** the wrong object, a figure cut at the waist, invented numerals on a dial, blinders
that look like a loose strap. The critic is told to look for these. Expect a few weak objects to get through.

## Channel name (owner, 2026-12-27, replaces the 2026-12-26 rule)
`CHANNEL_PRINT` stands only on a large surface in the scene with room for all three words (a hull, a big rock,
a wall), at most two places a video, never on a figure, the calendar or an added sign. docs/DESIGN.md, "The
channel's name", holds the rule. PRD.md R25.7 still states the old rule; reword it at the next close-out.
- p3i-scene-contracts removes `BOARD_NAME_EVERY_S`; p3i-layout places the name on such a surface when a set
  has one, inside the picture area and clear of the caption line.
- p3i-checks samples the camera and the marks: all three words, letter height on screen of at least
  `BOARD_NAME_MIN_PX`, inside the picture area, clear of the caption line, and not covered by a later mark.

## Canvas and camera (for p3i-scene-contracts)
- World space, one unit a px at zoom 1. Each beat has a station, a box the size of the picture area (safe top
  to just above the caption line). Stations follow each other without gaps a camera would have to jump, and
  neighbours with the same scenery share one wide set, so the camera travels inside it.
- A beat holds one to three things with a cue each. Dates, places and numbers are cued by the word they are
  spoken on, found by code. Other things are cued by order. The camera visits them at their cue.
- Travel eats into the end of the beat before, so the camera arrives on the cue. A short beat zooms within
  its station instead of travelling.
- A thing already drawn is not drawn again: the camera goes back to it.
- The loop line goes back to station 0 and ends on the view of the first frame.
- Between cues there is a slow drift, so no frame is still.

## Library (for p3i-library-contracts)
Figure (outfits, actions, faces), calendar, counted copies, globe, scenery sets (sea, seabed, land, ice,
street, room, sky), traced objects. Every one is a pure function that returns marks, with its box and the
time its drawing-on ends. Only `ink.paint` makes pixels, so checks and most tests read points.

## Plan data (for p3i-scene-contracts)
`Script.board`, new and optional, beside `shots`: per beat a scenery set, one to three things (date, place,
count, object, figure with outfit and action) and nothing about position, size or time. The director names;
code places. Dates, places and counts reuse `timeline_years`, the place list and the count check.

## Owner rules as checks
| Rule | How it holds |
|---|---|
| Nothing over the caption | `ink.frame` clears it (wave 1, tested) |
| No hard cut | camera step and zoom step per frame are bounded |
| A drawing stays | a thing disappears only while off screen |
| No stray lines | every mark belongs to a thing of the plan and lies in its station |
| Year inside the calendar | text box inside the page box |
| No marks on the globe | the globe returns only sphere, land and place |
| Number drawn in full | copies counted against the stated number |
| Figures move | joints move in every second of a figure's beat |
| Channel name | letter height on screen, whole and uncovered, on at most two surfaces a video |
| Drawn in time | every reveal ends before the critic's frame |
| A stated date, place or count is shown as one | plan validation against the beat's words |
| Detail, right object, no fake print | critic |

## Task graph
At most 2 in parallel; no two parallel tasks share a path.

| Wave | Tasks |
|---|---|
| 0, before Wed 2026-12-30 06:00 UTC | p3i-weekly-text-tests (Architect, needs the owner's yes), then p3i-weekly-text |
| 1 | p3i-ink, p3i-trace in one lane; p3i-retire-tests (Architect), p3i-retire-flat, p3i-retire-painted in the other |
| 2 | p3i-library-contracts (Architect), after p3i-retire-tests |
| 3 | p3i-figure, p3i-props |
| 4 | p3i-globe, p3i-scenery |
| 5 | p3i-scene-contracts (Architect), after p3i-retire-painted |
| 6 | p3i-layout, p3i-checks |
| 7 | p3i-render: videos can be rendered again |
| gate G2 | Owner watches antikythera-mechanism, built by code from a fixture plan that names things and gives no positions. The look is confirmed before any director or workflow work |
| 8 | p3i-director |
| 9 | p3i-workflow-tests (Architect), after the director since it deletes the `Shot` schema |
| 10, 11 | p3i-workflow, then p3i-cso (owner signs off) |
| gate G3 | Second script, planned by the director, no hand edits: clever-hans. No sea, so none of the reference's scenery helps; it needs people, a horse, a room and a street. All six of its images pass the key check |

p3i-ink and p3i-trace may start before wave 0 is done: they share no path with it.
Go-live (R17) waits for G3, in place of M3b.

## Dropped with the older looks
- Gate M3b on the flat look, `p3h-retire-tests`, `p3h-retire`, the repaint of the four reworded sprites
  (antikythera `mechanism-dial` and `mechanism-frame`, face-on-mars `sun-beam` and `pixel-grid`) until a
  whiteboard plan asks for them, PR #434 (rejected plans). Where a comment or an old YAML says p3h-retire,
  read p3i-retire-flat or p3i-retire-painted.
- `p3h-cso` (PR #431) covers jobs that p3i-weekly-text removes and p3i-workflow brings back changed. Hold it and
  let p3i-cso take over what stays open, instead of an owner sign-off now.

## Decisions made
- One package `visuals/board/`, with no import from the old scene code.
- Whole jobs are deleted from the workflow, not switched off: what is left is what runs, and the old jobs are in git.
- Tests read geometry. Wave 1's 59 tests take about 3 s on this PC, so the check job is not affected.
- The caption moves up to stay above `SAFE_BOTTOM_PX`; the spike's was under it (y 1500 against 1440).
- A line has a minimum and a maximum weight on screen, a limb does not: from the spike, now in the contract.
- G2 before the director: the lesson of the last weeks is to confirm the look early.

## Tried and abandoned
- Thickening the traced ink by 1 px to match the figure: fine detail closes up on the cabinet. A bold
  outline alone does it.
- A local contact sheet with `ffmpeg -y`: blocked by the permission check. Pillow made the sheets instead.

## Known risks
- Captions now lie over a full-screen picture with no bare band or fade (docs/DESIGN.md, owner 2026-12-27).
  The locked tests/visuals/board/test_ink.py still asserts the bare band below `BOARD_CAPTION_TOP` and the
  `BOARD_FADE_PX` fade (lines 236 to 282), and the "Nothing over the caption" row above relies on it. The
  Architect rewrites those cases, and `BOARD_FADE_PX` and `BOARD_CAPTION_RGB` in constants, before p3i-ink
  starts, so p3i-ink does not build the fade only for p3i-scene-contracts to remove it.
- p3i-layout is where the hand-made spike hides the most judgement. If its result looks mechanical at G2,
  fix the placement rules there, not the plan.
- A video whose sets have no large surface shows no name. Judge at G2 whether that is often enough;
  `BOARD_NAME_HOLD_S` is the number to turn.
- Check TikTok's current rules on brand names in content sent through its API before that publisher is built.
  Not looked up here.
- p3i-scenery is the largest task; its YAML says to hand off as partial after sea, seabed and land.
- The old renderers go before the new one has shown anything. If gate G2 fails there is no working renderer to
  fall back on but the one in git. The owner accepted that nothing can be rendered in between.
- Unplanned scripts pile up on `main` at up to 8 a week, and p3i-workflow plans and paints at most 4 a run.
- The missing glyphs (7, 8, D, F, J, L, M, O to Q, S, U to X, Z) have to be drawn; tests check that they
  differ, visual QA that they read well.

## Next step
Merge PR #446, then the branch with the new order. Get the owner's yes on the locked test edits, then
p3i-weekly-text-tests and p3i-weekly-text before Wed 2026-12-30 06:00 UTC. p3i-ink and p3i-trace can start as
soon as this is on `main`.

## Docs
Done here: `docs/DESIGN.md`, PLAN.md (sections 6, 7, 11), PRD.md (Phase 3i, decision, M3b), spec.md, architecture.md,
workflow.md (module order), CLAUDE.md, lessons.md. For the close-out: `p3i-plan` in `.harness/status.yaml`
with its row in workflow.md once merged. At the close-out of p3i-weekly-text: runbook section 9 (respec) goes and
section 8 says paintings are made by `repaint` only; architecture.md section 1 (Workflow A's jobs), the PLAN.md
diagram and section 7, spec.md (respec run, paint secrets), README if it names the modes. At the close-out of the
retirement tasks: the module lists in spec.md and architecture.md, and `docs/runbook.md` section 8.

## Evidence
- Wave 1 tests against a throwaway implementation: 58 passed (the channel name test came after) in 3.0 s; without `LOOM_TASK` they skip.
- After the channel name test was added, the 46 p3i-ink tests passed against it again.
- With `LOOM_TASK` set to each task, its tests fail on NotImplementedError only.
- Full local suite 3468 passed, 533 skipped (heavy and unbuilt), started before the channel name edits; the
  tests those edits can reach ran again afterwards: 309 passed, 59 skipped. Harness tests 90 passed. ruff,
  `mypy --strict pipeline/` and the docs check are clean.
- New order: `tests/test_weekly_text_only.py` on Linux (WSL, bash, git, jq): 37 pass on a throwaway version of the
  new workflow, 7 fail on today's. The existing weekly, workflow and batch split tests on that version: only the
  ones listed under "Locked tests" fail. On today's workflow nothing changes, since the new file is skipped.
- FFmpeg and heavy tests were not run; CI has not run.
