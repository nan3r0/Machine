# Handoff: p3c-replan-animation (Architect)

## Goal
Re-plan Phase 3c after the owner's decisions of 2026-12-01:
1. G2b, in part: the motion spike re-run (run 46175815740) made real Flux paintings, better than before. Paintings with Ken Burns and zoom transitions are the baseline for painted scenes.
2. Voice: bm_lewis is out. The owner wants a lighter, younger male voice: `am_liam` (fallback `am_fenrir`), lang "a".
3. The owner wants real animation, not stills. Reference clips (screenshots only): wildgrowth8 (continuous CGI 3D, one big caption word, stat badge, in-scene labels), bullettoon3d1 (flat top-down toon), funcheta.studio (2D line-art simulation explainer: off-white background, black outlines, one orange accent, particles, live counters, statement text on top, camera cuts), jamezexplainz (low-poly 3D cutaway). The Funcheta flat diagram look is acceptable if it is animated.
4. Direction: (a) a new programmatic 2D diagram scene type for explainer, number and process scripts, with zero Flux calls; (b) parallax and richer motion on painted scenes as a stopgap; (c) Blender stays a later phase (the hybrid decision of 2026-11-29 stands).
5. Target: one video a day, about 65 s, at $0.

## Status
done (plan only, no product code), on branch `plan/p3c-replan-animation`, committed, not pushed. No task was started.

## What changed
- `.harness/handoffs/p3c-motion-spike.md`: brought to main from `spike/p3c-motion` with Results (timings, shares, frame notes) and the G2b answers so far. p3c-contracts-script and four later tasks list it in `context_files`, and it was only on the spike branch.
- New task YAMLs in `.harness/tasks/phase3c/`:
  - `01e_voice_liam.yaml` (p3c-voice-liam): throwaway spike, am_liam and am_fenrir at lower speeds, for G1b.
  - `01f_diagram_spike.yaml` (p3c-diagram-spike): throwaway spike, a rough diagram render for G6.
  - `05b_contracts_voice_liam.yaml` (p3c-contracts-voice-liam): re-pin and re-lock the length model.
  - `03b_contracts_diagram_script.yaml` (p3c-contracts-diagram-script): diagram key in validate, writer and batch tests, `diagram-demo.json`.
  - `06b_contracts_diagram_render.yaml` (p3c-contracts-diagram-render): `diagram.py` stub, unit tests, router tests, heavy render test.
  - `20_diagram.yaml` (p3c-diagram) and `21_router_diagram.yaml` (p3c-router-diagram): the implementers.
- Edited task YAMLs:
  - 03 contracts-script: now needs p3c-contracts-voice-liam and p3c-diagram-spike; the routing split; every painted script chains; the "steps" check is dropped; sample-65s becomes "story".
  - 04 validate-images: also the diagram rules and `test_validate_diagram.py`; sample-65s `template` becomes "story"; max_turns 30.
  - 06 contracts-render: needs p3c-contracts-diagram-script (serial on constants.py and tests); G4 is (a); every painted script chains; overlays.py gets a palette argument; the heavy test uses the new voice; parallax is limited to what the spike measured.
  - 07 writer-images and 09 batch-images: the diagram fields and their new test files; max_turns 30.
  - 11 syllables: needs p3c-contracts-voice-liam.
  - 12 router-paint: no list exception.
  - 16 cso: needs p3c-router-diagram; diagram labels and the voice re-pin are in scope.
  - 18 qa-lead and 19 phase-review: the diagram path is in scope.
- Local branch `spike/p3c-voice-liam` created at `da6bf96`, the deleted `spike/p3c-voice` head, so its spike code is not garbage-collected before p3c-voice-liam reuses it.
- `workflow.md`, "Phase 3c module order": the new wave table.

## Owner decisions (2026-12-01)
The owner accepted the recommendations below: C1 chained camera with surge easing and end zoom 1.25; M1, M2 (per scene) and M3 on; number in the top zone (O1); fog reveal for a percent (O2); G5 closed as no-go; voice `am_liam` at about 0.75, pending the measurement spike and the owner's listen (G1b). G6 (diagram look) is decided, see Decisions made.

## G2b: what the motion spike showed, and what is still open
Results are in `.harness/handoffs/p3c-motion-spike.md`. In short:
- 19 of 19 Flux calls returned 200 at 4 steps, with real paintings. About 1,100 neurons. The first run's 429s came from a same-day clash with another spike (lessons.md, 2026-11-29), not from size.
- The full stack (C1, per-scene motion, type, captions) took 91.6 to 93.3 s for 84.7 s of narration. That is a 0.31 share of RENDER_BUDGET_S, or about 0.33 at 90 s. Every layer fits.
- Answered: the painted baseline (Ken Burns plus zoom transitions) is accepted.
- **G2b remainder** (blocks wave 4, p3c-contracts-script). My recommendation for each, from the numbers and the frames I can see:

| Question | Options | Recommendation | Why |
|---|---|---|---|
| Camera | C1 (carries across cuts) or C0 | C1, surge easing, end zoom 1.25 | It is the "not a row of stills" fix, and costs +0.005. 1.15 and 1.40 cost the same, so pick by eye |
| M1 fog | yes or no | yes | +0.014 |
| M2 ripples | yes or no | yes, per scene only | +0.071 on every shot is the costliest layer, but the per-scene mix is +0.039 and still fits |
| M3 particles (snow, dust, bubbles) | yes or no | yes | +0.028, and reads clearly in the frames |
| O1 zone | top or mid | top | The number sits on open sky in S 6 to 8 and A 7. Mid works on water (A 2) but needs a second prompt wording |
| O2 fog reveal for a percent | yes or no | yes | +0.006. But the 85% frame shows a painted moon under the number, so clear space is only a hint |

Parallax (direction b) is what this spike measured: the C1 camera, motion layers drifting at their own rates, and T1. Separate depth layers would need several Flux calls per scene or a segmentation package (a new dependency), so they are not planned.

## Voice (G1b)
Sample data from `out/spike-voice/` at speed 0.9: am_liam spoke sample-65s (167 words) in 55.35 s and demo-data (181) in 54.75 s, which is 190 wpm. am_fenrir is similar (187 wpm, 56.17 s). Kokoro's length scales about as 1/speed. Estimates for am_liam, which the spike must measure:

| Speed | wpm | sample-65s s | demo-data s | TARGET_WORDS | TIKTOK_WORDS |
|---|---|---|---|---|---|
| 0.70 | 148 | 71.2 | 70.4 | 160 | (153, 221) |
| 0.75 | 158 | 66.4 | 65.7 | 172 | (164, 237) |
| 0.80 | 169 | 62.3 | 61.6 | 183 | (175, 253) |
| 0.90 | 190 | 55.4 | 54.8 | 206 | (197, 285) |

- **Recommendation: lower the speed to about 0.75, and keep scripts near 160 to 170 words.**
  - At 0.9, the approved sample-65s and the demo-data fixture (both used by many tests on main) fall under the 62 s floor and outside the new word range. Main would go red, and lengthening an approved script means new words that need a fact check.
  - At 0.8 both sit on the 62 s floor.
  - Fewer words also leave a diagram time to be read.
  - The risk is that Kokoro sounds unnatural when slowed, so the owner has to listen first.
- Two steps, because the length fit needs all four texts and an owner listen sits in the middle:
  1. **p3c-voice-liam** (spike). It re-runs the existing voice spike (commit `da6bf96`, now branch `spike/p3c-voice-liam`) with am_liam at 0.70, 0.75 and 0.80 and am_fenrir at 0.75. One run gives 25 s mp3s and the two-term fit. Zero Flux.
  2. **G1b.** The owner listens and names one pair.
  3. **p3c-contracts-voice-liam** (test_author):
     - lang "a"; the sha256 entry `voices/am_liam.pt` c82550757ddb31308b97f30040dda8c2d609a9e2de6135848d0a948368138518 (or am_fenrir's 98e507ec...); the same weights file and revision;
     - re-locks SPEECH_WPM, the word and syllable ranges, the pause and `test_validate_length.py`.
     - am_liam's fitted pause at 0.9 was -0.042 s. If it is not positive at the picked speed, the task locks 0 and a syllables-only rate.
- Order: p3c-contracts-voice-liam lands before p3c-contracts-script, which edits the same files and sizes the fixtures, and so before p3c-syllables.

## Diagram scenes (direction a)
### Method: libass vector animation from Python, no new dependency
- The repo already has a programmatic 2D animator. `ass_kit` writes vector drawings (`\p1`), `\move`, `\t` and `\clip` events into `scenes.ass`, and compose burns them on a solid background. This is method A, which the owner chose on 2026-11-25. The slice 1 sets, cards and charts (with a count-up counter) are built this way.
- A diagram scene is Python computing each moving thing's state per frame (positions, counts, fill levels) and writing it as ass_kit events. libass draws them anti-aliased, and FFmpeg encodes. That matches "drawn frame by frame in Python, encoded with FFmpeg", with no image files and no Flux.
- Why not raw numpy frames: numpy (approved) can draw shapes, but text needs a rasteriser. Pillow is not in spec.md section 7, so it would be a new dependency and an owner ask. numpy stays the fallback for particles only, if libass is too slow (the spike's D1n variant).
- Why not matplotlib or Manim: PLAN.md section 3 names "matplotlib (Manim optional)" for charts, but neither is in spec.md section 7. Both are new dependencies (Manim also needs Cairo and LaTeX), for a look libass already gives. PLAN.md section 3 should change at close-out, not my method. Owner, say if you disagree.

### Routing: one look per video, chosen by the existing `template`
- PLAN.md section 6 item 1 already maps content type to template: data to chart, place to map, process to steps, story to Flux scenes.
  - A **"chart" or "steps"** script becomes a **diagram video**.
  - A **"story" or "map"** script stays **painted**.
  - The writer already picks the template, so there is no schema change and no new field.
- One look per video, the same rule as "paintings and flat sets never mix":
  - A light diagram cut between dark paintings would look like a slide inserted into a film.
  - A whole diagram video makes zero Flux calls.
  - Mixing per scene is left as a G6 question, not the default.
- **The open item, closed.** sample-65s has `template: "steps"`, so the chained-scene rule would have skipped it.
  - Under this routing it would become a diagram video, but it is a story (the Bloop).
  - p3c-validate-images, which already migrates it, sets `template: "story"` after the usual check that `origin/ledger` holds no record for it. It stays painted and chained for M1.
  - The "steps" exception to the chained rule goes away, because "steps" is no longer painted. Every painted script chains.
- Fallback: a chart or steps script with no diagram keys renders on the existing flat sets, as a painted script with no images does.

### Data model (`visual.data` of a scene in a chart or steps script; no schema change)
```json
{"diagram": "compare",
 "items": [{"label": "Slowest, m a minute", "value": "2"},
           {"label": "Fastest, m a minute", "value": "5"}]}
```
| Kind | items | value | Animation |
|---|---|---|---|
| `title` | 1 | none | The label as statement text on top, an accent underline that draws in, drifting particles. Also the fallback kind |
| `counter` | 1 | counter format (number, optional `$`, short unit) | A live count-up (overlays.py's count-up in the diagram palette) while particles pile into a fill |
| `percent` | 1 | integer 0 to 100 plus `%` | A 10 by 10 dot grid. The accent fills round(value) cells in order while the number counts |
| `compare` | 2 | two numbers | Two shapes grow to their relative sizes with counters (the ratio is capped so the small one stays visible) |
| `steps` | 2 to 4 | optional | Boxes appear in order, joined by arrows drawn with `\clip`, with particles flowing along each arrow |

- Rules (validate):
  - `diagram` is in DIAGRAM_KINDS and appears only in chart and steps scripts.
  - `image`, `camera`, `overlay` and `motion` are not allowed there. The diagram carries its own number.
  - The item count and value format depend on the kind. The value formats and value matching are the overlay ones p3c-contracts-script locks ("3,219" against "3219", `%` against "percent").
  - Labels use VISUAL_LABEL_MAX_CHARS 24 and values VISUAL_VALUE_MAX_CHARS 12. VISUAL_DATA_SCENES_MAX does not apply, because every scene of a diagram video is a data scene.
  - The summed text cap VISUAL_TEXT_MAX_CHARS (160) was sized for at most 3 data scenes. p3c-contracts-diagram-script sizes a diagram cap from the spike's demo.json and SCENES_MAX, and re-proves the PR body arithmetic.
  - The published-field text rules apply to every label and value.
  - There is no scene-1 rule. The batch may drop scene 1's diagram on a label miss, and the `validate` job re-checks the queue before the PR opens, so such a rule would make the batch reject its own script. A scene without a diagram holds the previous diagram's final state, and scene 1 without one shows the bare background. (Owner, 2026-12-03, after the M1b visual QA: replaced. A scene without a diagram clears it and shows its statement large in the diagram area; task p3c-diagram-scenes.)
- Writer:
  - Still one Gemini call per script.
  - The schema gains a flat per-scene `diagram` enum (with "none") and an `items` array (at most 4 objects of label and value, no anyOf).
  - A chart or steps script is asked for diagrams built from the scene's cited numbers, and a story or map script for image prompts.
  - Broken or wrong-type fields are dropped in code.
  - The p4d quota guard and WRITER_MAX_CALLS_PER_BATCH are untouched.
- Batch:
  - The PR body shows each kind and its items as code spans.
  - The exact check runs on every label and value (p3-plan D4, as for overlays).
  - A value miss drops that value. A kind left without a value it needs becomes `title` with its first label.
  - A label miss drops the scene's diagram, so the scene holds the previous one. (Owner, 2026-12-03: it now shows its statement large instead; task p3c-diagram-scenes.)
  - Each is a Flag.

### Fit with captions and overlays
- Captions are unchanged: the same `captions.ass`, on top of `scenes.ass`.
  - On an off-white background the current light captions may be weak, so the spike renders D2 with dark captions.
  - If G6 picks dark captions, p3c-contracts-diagram-render adds a caption style test, and p3c-router-diagram's paths gain `pipeline/render/captions_ass.py`.
- Layout: the diagram area sits above the caption band, and `title` and labels use the top rows ("statement text on top"). The zones come from the spike, measured.
- Art overlays do not appear in diagram videos. Counters reuse overlays.py's count-up with a palette argument, which p3c-contracts-render adds, so there is no second counter.
- Background: one full-frame shape event in `scenes.ass`, so compose needs no change for diagram videos.

### Render time estimate (CI must measure it)
- Measured base: p3-spike method A took about 11% of the 600 s timeout, about 66 s, for a 70 s video with 2,564 Dialogue events.
- Estimate for a 65 s diagram video: **about 50 to 90 s of compose** (0.17 to 0.30 of RENDER_BUDGET_S). Particles drive the event count:
  - one event per frame per particle, at 40 particles, is about 78,000 events;
  - 0.5 s `\move` segments cut that to about 5,000.
  The spike times both (D1, D1m and D1p).
- Voice synthesis and alignment are as today.
- CI measures it twice:
  1. In p3c-diagram-spike (`compose_s`, share, event count per variant).
  2. In the heavy acceptance test of p3c-router-diagram, which renders diagram-demo end to end, asserts compose under RENDER_BUDGET_S scaled to 90 s, and prints the 65 s seconds.

## Budget check (one video a day, about 65 s)
| Resource | Limit | Use | Fits |
|---|---|---|---|
| Gemini writer | 20 requests a day (free) | 7 scripts a week in one batch: 7 to 14 writer requests (WRITER_MAX_CALLS_PER_BATCH 14), unchanged. Diagram fields ride in the same call | Yes, but tight, as before. A 503 storm can still use the day (architecture.md section 7). The owner still decides how to fit a batch under the daily limit |
| Cloudflare Flux | 10,000 neurons a day, about 173 calls at 4 steps | At most 56 calls a batch (7 painted scripts × 8), about 3,200 neurons. Diagram scripts make 0. Spikes in this plan make 0 | Yes. At most one Flux-spending job per UTC day (lessons.md, 2026-11-29) |
| Actions minutes | Public repo, not metered | Painted render about 0.33 of the compose budget at 90 s; diagram about 0.17 to 0.30 | Yes |
| Repo size | | Paintings about 6 MB a week under G4 (a); diagram videos add none | Yes |

## Task graph
At most two tasks a wave, and no shared path inside a wave. Every contract task edits `constants.py` and `tests/**`, so the contract tasks run one after another.

| Wave | Tasks | Gate before or after |
|---|---|---|
| done | voice-samples, render-spike, motion-spike (results here), blender-spike, flux-client, contracts-voice | |
| 2b | p3c-voice-liam, p3c-diagram-spike (throwaway, disjoint paths, zero Flux, run in parallel) | Before: owner reference stills in `out/reference/`. After: **G1b** (voice and speed), **G6** (diagram look). The G2b remainder can be answered now |
| 3 | p3c-contracts-voice-liam | needs G1b |
| 4 | p3c-contracts-script | needs the G2b remainder and G6 (routing) |
| 5 | p3c-contracts-diagram-script | needs G6 |
| 6 | p3c-validate-images, p3c-contracts-render | |
| 7 | p3c-contracts-diagram-render, p3c-writer-images | |
| 8 | p3c-overlays, p3c-batch-images | |
| 9 | p3c-compose-stills, p3c-diagram | |
| 10 | p3c-router-paint, p3c-paint | After: **M1**, a painted re-render of sample-65s and paint-demo |
| 11 | p3c-router-diagram, p3c-syllables | After: **M1b**, a diagram render of diagram-demo (render.yml) |
| 12 | p3c-weekly-images, p3c-retire-host | |
| 13 | p3c-cso, p3c-audit | threat model v4 and audit sign-off |
| 14 | p3c-qa-lead | |
| 15 | p3c-phase-review | After: **M2**, the first Workflow A run (R13.5) |

- What shrinks or drops:
  - The chained-rule list exception and the "confirm steps is the only list template" check are gone.
  - Painted parallax is limited to C1, the motion layers and T1. No extra depth layers.
  - The `items` key is no longer dropped. It stays for diagram scenes only.
  - VISUAL_DATA_SCENES_MAX does not apply to diagram scripts.
  - p3c-contracts-voice's bm_lewis values are superseded by p3c-contracts-voice-liam.
  - p3c-i2v-spike: nothing waits for it. Its only desk-check survivor is weak, and direction (a) covers the need for motion at $0. I recommend the owner close G5 as no-go and delete `spike/p3c-i2v`.
- What grows: validate-images, writer-images and batch-images each take a second locked test file (max_turns 30). Seven new tasks: two spikes, three contracts, two implementers.
- Reviews:
  - Visual QA on p3c-diagram and p3c-router-diagram (as well as the painted tasks).
  - Security on validate-images, batch-images and router-diagram (model text reaching libass).

## Test strategy
- Unit tests (fast, local), on behaviour only: `tests/visuals/test_diagram.py` and `test_router_diagram.py`.
  - Events lie inside the span and the frame.
  - A counter's shown values never go down and end on the item value.
  - A percent lights exactly round(value) of 100 cells.
  - compare sizes follow the values within a tolerance.
  - steps boxes appear in order, and particles move from each box to the next.
  - All-caps 24-character labels fit, by widths measured from the font (lessons.md, 2026-11-26).
  - Model text never reaches libass as tags (lessons.md, 2026-11-26).
  - The same input gives the same events (seeded).
  - Routing and fallback rules.
  None of these can be passed by special-casing an input, because they hold for any valid item list.
- Script side: `test_validate_diagram.py`, `test_generate_diagram.py` and `test_batch_diagram.py`, with the Gemini fakes, as the painted tests do.
- Heavy (CI only, never local): `tests/render/test_diagram_render.py` renders `diagram-demo.json` with the real voice.
  - Sync, loudness and size, as the other heavy renders check.
  - Compose seconds under the budget at 90 s.
  - Golden frames through `media.extract_golden_frames` for visual QA and the owner.
  - Two pixel checks: a corner is the palette background, and accent pixels in a counter scene grow from its start to its settled frame.
  - A skipped heavy test is not a pass: the task stays `partial`, "awaiting CI".

## Owner gates
- **Reference stills (before wave 2b):** 4 to 6 screenshots of the Funcheta clip (and bullettoon if wanted) in `out/reference/`, with a line on pacing and motion (lessons.md, 2026-11-29). The diagram spike stops without them.
- **G2b remainder (before wave 4):** camera, layers, O1 zone and O2. Recommendations are in the table above.
- **G1b (before wave 3):** listen to the p3c-voice-liam mp3s and name one voice and speed. My recommendation is am_liam at about 0.75, if it sounds natural.
- **G6 (before waves 4 and 5):** watch the diagram spike mp4s and decide:
  - the palette (D1 Funcheta or D3 dark);
  - the caption style (D1 or D2);
  - the kinds to keep;
  - the particle density and method (D1, D1p, D1m or D1n);
  - one look per video (recommended) or mixing per scene.
  The budget numbers are in its results.json.
- **G5:** close as no-go (recommended), or keep it open. Nothing waits for it.
- **M1** after wave 10, **M1b** after wave 11, threat model v4 and audit after wave 13, **M2** after wave 15.
- Still open from before: R17, threat model v3.1, re-enabling daily-publish (after M2), R13.5 held until M2.

## Decisions made
- **G6 decided 2026-12-01** after the diagram spike (CI run green, compose 17 to 21 s, 6 to 7% of the render budget): palette D3 (dark teal, cream lines, amber accent), current caption style, one look per video, no particles, the title kind dropped (counter, percent, compare and steps stay), and a bigger layout with real motion (arrows drawing in, boxes sliding in) because the spike content filled only the top half of the frame and read as a static infographic. D2 dark captions are not needed, so `captions_ass.py` stays out of p3c-router-diagram's paths. Finding to carry into p3c-contracts-diagram-render: the widest capital in Montserrat Bold is W at 1.163 em, so 24-character all-W labels fit only at about 28 px.
- Diagram scenes are libass vector animation computed per frame in Python. There is no new dependency, and numpy is the particle fallback.
- One look per video, chosen by the existing `template` (chart and steps get diagrams, story and map get paintings). No schema change.
- sample-65s becomes `template: "story"`, which closes the chained-rule open item. Every painted script chains.
- The diagram data model is the `diagram` kind plus the existing `items` shape, with five kinds, `title` as the fallback, and values on the overlay formats and matching.
- The voice re-pin is a spike plus a contract task, not a single task. The fit needs four texts, and the owner's listen sits between them.
- The voice contracts land before p3c-contracts-script, because both edit the same files and the fixtures are sized once.
- The contract tasks are split into script and render sides for diagrams, so that each fits one session.
- The motion spike's handoff and its Results go to main on this branch, as wave 1b did for the wave 1 handoffs.
- PLAN.md: no disagreement in substance. At close-out, section 3 ("matplotlib (Manim optional)" and the blurred fill), section 6 item 1 and section 11 need updates for libass diagrams, F1 and painted plus diagram videos. Flagged for the owner.

## Tried and abandoned
- Raw numpy frames with text: they need Pillow (a new dependency).
- matplotlib or Manim: new dependencies, see Method.
- Mixing diagram and painted scenes in one video as the default: a clash of looks, and Flux is still spent. It is left as a G6 option.
- One voice task that renders sample-65s once: one text cannot fit the two-term length model, and the owner's listen has to come first.
- Speed 0.9 with about 206-word scripts: the approved sample-65s and the demo-data fixture fall under 62 s and outside the word range, so main goes red.
- Parallax from separate Flux depth layers: several calls per scene or a segmentation dependency.

## Known risks
- **The diagram look may still read as a slideshow.** There is no object art (Funcheta draws objects in line art); kinds are geometric only. G6 is the check. An icon set would be a later task.
- **libass cost with per-frame particles.** The spike measures it. Fallbacks: `\move` segments, then numpy raster particles.
- **Slowed Kokoro may sound unnatural at 0.70 to 0.75.** If so, 0.8 with the fixtures re-sized, or am_fenrir. The fit's pause may come out negative.
- **The template decides the look.** The writer could pick "story" for a number-heavy script, or the reverse. The owner reviews every PR, and the weekly mix is not controlled.
- **A long serial contract chain** (waves 3 to 7). Each contract task waits on an owner gate or on the one before it.
- **Clear space in paintings is a hint**, as the 85% frame shows: numbers can sit on painted objects.
- **sample-65s migration** depends on `origin/ledger` holding no record for it, the same check as before.
- **Unescaped model text in libass**, a known failure here (lessons.md, 2026-11-26). It is tested in test_diagram.py and in the CSO scope.
- **Status bookkeeping:** p3c-motion-spike and p3c-blender-spike are done but not in `.harness/status.yaml`. p3c-contracts-script depends on the motion spike and cannot launch until it is listed (see Next step).

## Next step
1. Owner: push and merge this plan. From the main checkout:
   ```
   git push -u origin plan/p3c-replan-animation
   gh pr create --base main --head plan/p3c-replan-animation --title "Phase 3c re-plan: diagram animation, am_liam voice, G2b results" --fill
   ```
   It holds only docs and task YAMLs.
2. Orchestrator, before any launch:
   - add `p3c-motion-spike` and `p3c-blender-spike` to `done` in `.harness/status.yaml`, with rows in the `### Phase 3 status` table of workflow.md;
   - then delete `spike/p3c-motion` (remote and local), whose handoff is now on main.
   - Keep `out/spike-motion/paint`: p3c-contracts-render commits its stills.
3. Owner: put the reference stills in `out/reference/`. Answer the G2b remainder and G5.
4. Orchestrator: launch wave 2b (p3c-voice-liam and p3c-diagram-spike, both Architect sessions). For each, the owner pushes its spike branch and downloads the artifact (`gh run download <id> -D out/spike-voice-liam` and `-D out/spike-diagram`). Both make zero Flux calls, so they may run on the same day as each other.
5. Owner: G1b and G6. Then wave 3 onward, as in the table.

## Docs
- Applied here:
  - this handoff;
  - `.harness/handoffs/p3c-motion-spike.md` (Results, G2b answers so far, the sample-65s item resolved);
  - the phase3c task YAMLs;
  - workflow.md, "Phase 3c module order".
- Owed at close-out (orchestrator or Scribe):
  - CLAUDE.md Status: motion spike done, G2b in part, the voice moves to am_liam (G1b pending), diagram scenes planned, the next wave is 2b.
  - `.harness/handoffs/orchestrator.md` State: the same.
  - status.yaml and the workflow.md status rows (Next step 2).
- Owed by tasks:
  - PRD.md section 4 and 7 rows (p3c-contracts-voice-liam for G1b, p3c-contracts-script for G2b, p3c-contracts-diagram-script for G6);
  - PLAN.md section 4 and spec.md for the voice (p3c-contracts-voice-liam);
  - docs/threat-model.md (p3c-cso).
- At phase close-out: PLAN.md sections 3, 6 and 11 and architecture.md sections 1, 2, 4 and 7 (the diagram path, libass instead of matplotlib, the voice).
- lessons.md: none. No new mistake. The open sample-65s item was planned, not missed.

## Evidence
- Read: CLAUDE.md, HARNESS.md section 8, PLAN.md (sections 3, 6 and 11 by grep), p3c-plan.md, p3c-wave1b-plan.md, p3c-voice-samples.md, the p3c-motion-spike handoff (from `spike/p3c-motion`), the i2v handoff status (from `docs/p3c-i2v-spike`), every phase3c YAML, lessons.md (the Phase 3 entries), architecture.md section 7, spec.md section 7, `pipeline/schema.py` (Template), router.py, compose.py, the validate items rules, and the constants for voice, speech rate, visuals and budget.
- Artifacts:
  - `paint` downloaded with `gh run download 46175815740 -n paint`;
  - `results.json` and the shot frames extracted from the owner's `spike.zip` (run 46175815740's `spike` artifact) into `out/spike-motion/`;
  - viewed `s_full_o2_shots.png`, `s_m3particles_shots.png`, `a_full_o1mid_shots.png` and `a_full_o2_scene7_reveal_midmove.png`.
  - There is no `timings.json` in either artifact. The timings are in `results.json`.
- Voice arithmetic: seconds ≈ (0.9-speed seconds) × 0.9 / speed, and wpm ≈ 190 × speed / 0.9. These are estimates; p3c-voice-liam measures them.
- Commands run:
  - `python tests/docs_check.py`: passed;
  - `pytest .harness/tests -q`: 90 passed;
  - every phase3c YAML parses with `yaml.safe_load`, has the HARNESS.md section 8 keys, and every `depends_on` names an existing task id.
- Not run: the full test suite. No code, contract or test changed.
- paint-demo gets `template: "story"` (a line in 03), because the render spike's draft names no template and demo-data, the same story, is "chart".
