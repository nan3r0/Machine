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
- `.harness/tasks/phase3i/` (18 YAMLs). `p3h-retire-tests` and `p3h-retire` deleted.
- `docs/DESIGN.md`, and the docs listed under Docs.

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

## Channel name (owner, 2026-12-26)
`CHANNEL_PRINT` on the figure's chest in every outfit and on suitable library props, inside the scene.
- Size is the catch. EXPLAINED is 7.9 times as wide as it is high in the spike's lettering, and the coat is
  about 95 figure px wide at the chest, so the letters are about 12 figure px high. At `BOARD_NAME_MIN_PX`
  (24, judged at phone size) the figure has to be on screen at twice its base size, about 1,300 px from hat
  to shoe against a picture area of about 980 px. So the chest is legible in a head to waist view only.
- p3i-library-contracts therefore gives the coat as much chest as the proportions allow, and lets props carry
  the name: on the calendar's band the three words fit one line, a hull and a sign take larger letters.
- p3i-layout opens on a legible name and plans head to waist views, or a prop with the name, inside
  `BOARD_NAME_EVERY_S`.
- p3i-checks samples the camera and the marks: all three words, letter height on screen, inside the picture
  area above the fade, and not covered by a later mark (an arm across the chest).

## Canvas and camera (for p3i-scene-contracts)
- World space, one unit a px at zoom 1. Each beat has a station, a box the size of the picture area (safe top
  to the caption's fade). Stations follow each other without gaps a camera would have to jump, and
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
| Channel name | letter height on screen, whole and uncovered, at the opening and every `BOARD_NAME_EVERY_S` |
| Drawn in time | every reveal ends before the critic's frame |
| A stated date, place or count is shown as one | plan validation against the beat's words |
| Detail, right object, no fake print | critic |

## Task graph
At most 2 in parallel; no two parallel tasks share a path.

| Wave | Tasks |
|---|---|
| 1 | p3i-ink, p3i-trace |
| 2 | p3i-library-contracts (Architect) |
| 3 | p3i-figure, p3i-props |
| 4 | p3i-globe, p3i-scenery |
| 5 | p3i-scene-contracts (Architect) |
| 6 | p3i-layout, p3i-checks |
| 7 | p3i-render |
| gate G2 | Owner watches antikythera-mechanism, built by code from a fixture plan that names things and gives no positions. The look is confirmed before any director or workflow work |
| 8 | p3i-director, p3i-workflow-tests (Architect) |
| 9 | p3i-workflow, then p3i-cso (owner signs off) |
| gate G3 | Second script, planned by the director, no hand edits: clever-hans. No sea, so none of the reference's scenery helps; it needs people, a horse, a room and a street. All six of its images pass the key check |
| 10, 11 | p3i-retire-tests (Architect), then p3i-retire |

Go-live (R17) waits for G3, in place of M3b.

## Retired after G3
- Now dropped: gate M3b on the flat look, `p3h-retire-tests`, `p3h-retire`, the repaint of the four reworded
  sprites (antikythera `mechanism-dial` and `mechanism-frame`, face-on-mars `sun-beam` and `pixel-grid`)
  until a whiteboard plan asks for them, PR #434 (rejected plans). Where a comment or an old YAML says
  p3h-retire, read p3i-retire.
- Still useful: `p3h-cso` (PR #431), since the jobs it covers run today; p3i-cso takes over what stays open.
- Deleted by p3i-retire: `visuals/shots/` except `draw.py`, `types.py` and the frame pool; the `Shot` union
  and `Script.shots`; `LOOK_*`, `SHOT_*` and `ACT_*` except what the pool, `SHOT_MANY_MAX`, `SHOT_YEAR_RANGE`
  and validation use; `ToonScene` and its rules, `toon/` layout, scene, effects, layer and checks, the respec
  mode; the spikes and `spike_director.yml`.
- Kept: `validate.beats`, `timeline_years`, count and place checks, `sprites`, `toon/globe.py`, the paint job,
  the key check, the critic, `shots_job`, `compose_toon`.
- Not removed before G3: scripts with `shots` keep rendering as they do today.

## Decisions made
- One package `visuals/board/`; the old path is untouched, so either can be dropped.
- Tests read geometry. Wave 1's 59 tests take about 3 s on this PC, so the check job is not affected.
- The caption moves up to stay above `SAFE_BOTTOM_PX`; the spike's was under it (y 1500 against 1440).
- A line has a minimum and a maximum weight on screen, a limb does not: from the spike, now in the contract.
- G2 before the director: the lesson of the last weeks is to confirm the look early.

## Tried and abandoned
- Thickening the traced ink by 1 px to match the figure: fine detail closes up on the cabinet. A bold
  outline alone does it.
- A local contact sheet with `ffmpeg -y`: blocked by the permission check. Pillow made the sheets instead.

## Known risks
- p3i-layout is where the hand-made spike hides the most judgement. If its result looks mechanical at G2,
  fix the placement rules there, not the plan.
- The name rule pulls against wide shots and may make close views feel repeated. Judge at G2;
  `BOARD_NAME_HOLD_S` and `BOARD_NAME_EVERY_S` are the numbers to turn.
- Check TikTok's current rules on brand names in content sent through its API before that publisher is built.
  Not looked up here.
- p3i-scenery is the largest task; its YAML says to hand off as partial after sea, seabed and land.
- Weekly runs still plan scripts for the flat look. The scripts themselves stay usable, since the board plan
  is a new field.
- The missing glyphs (7, 8, D, F, J, L, M, O to Q, S, U to X, Z) have to be drawn; tests check that they
  differ, visual QA that they read well.

## Next step
Merge this as an architect PR, then run p3i-ink and p3i-trace in parallel.

## Docs
Done here: `docs/DESIGN.md`, PLAN.md (sections 6, 7, 11), PRD.md (Phase 3i, decision, M3b), spec.md, architecture.md,
workflow.md (module order), CLAUDE.md, lessons.md. For the close-out: `p3i-plan` in `.harness/status.yaml`
with its row in workflow.md once merged.

## Evidence
- Wave 1 tests against a throwaway implementation: 58 passed (the channel name test came after) in 3.0 s; without `LOOM_TASK` they skip.
- After the channel name test was added, the 46 p3i-ink tests passed against it again.
- With `LOOM_TASK` set to each task, its tests fail on NotImplementedError only.
- Full local suite 3468 passed, 533 skipped (heavy and unbuilt), started before the channel name edits; the
  tests those edits can reach ran again afterwards: 309 passed, 59 skipped. Harness tests 90 passed. ruff,
  `mypy --strict pipeline/` and the docs check are clean.
- FFmpeg and heavy tests were not run; CI has not run.
