# Handoff: p3g-toon-port-plan (Architect)

## Goal
Owner decision (2026-12-08): the whole account uses the toon look of the Bloop video (spike round 10, run 47887594069, posted by hand on TikTok and YouTube as MYIIJZW5iNw). Go-live (R17) waits for that look in the production pipeline, and the paintings look will not be published. This is the plan for the port. It has no contracts or locked tests; those follow the owner's approval of the gates below.

## Status
Plan approved by the owner on 2026-12-08 (PR #326). Task YAMLs for waves 1 to 5 are in `.harness/tasks/phase3g/`. The wave 1 contracts (p3g-contracts-spec) are not written yet; see Next step.

## Owner decisions 2026-12-08
- T1: yes. Toon replaces paintings and D3 diagrams for every template.
- T2: (a). A sprite that fails its key check rejects the script, flagged in the PR. No glyph fallback.
- T3: all recommendations. Close-ups may exceed SUBJECT_MAX; a cut neighbour stays hidden for the shot; ground line width is capped at high zoom; row pull-outs are accepted as they are; ground and water lines are cut at the headline band at every zoom.
- T4: yes to both. Respec the 5 queued scripts; Workflow A keeps running meanwhile.
- T5: (a) first (p3g-speed reaches under 0.5 at 90 s at full resolution), then (b) or (c) on the measured number.
- T6: yes. Local FFmpeg preview frames are allowed for the port tasks and p3g-gen-check; production heavy tests stay CI only.
- T7: tag `archive/p3d-toon` at e2c22e7, then delete `spike/p3d-toon`, pending the CSO's ruling.
- T9: accepted. One look; variety from casts, motions and layouts.
- T8 stays open until p3g-gen-check reports.

## Owner feedback 2026-12-09 (input to T8 and p3g-gen-check)
A one-off clever-hans render from the spike kit was rejected (lessons.md, 2026-12-09). The owner's rule: the port takes the toon art style, not the Bloop video's structure. Every shot must show what its narration line says, including text on props (a chalkboard shows the sums); no globe or place the narration does not name; generic motions (shake, pulse) only where the line calls for them. The kit as frozen at e2c22e7 cannot express people that survive keying, text on props or story actions such as a hoof tapping, so p3g-gen-check should judge T8 against this standard, not only against "does it render". The writer should also favour flowing sentences over very short ones, and spell out hard names, so Kokoro reads smoothly.

## What changed (and why)
- New file: this plan.
- After the owner's answers: the owner decisions section and seven task YAMLs in `.harness/tasks/phase3g/` (waves 1 to 5). No code, contracts or locked tests yet.

## 1. What the Bloop video is made of
Source: `spike/p3d-toon` at e2c22e7 (`spike/toon/render.py` 2,890 lines, `sprites.py` 526, `globe.py` 216, `test_overlays.py` 108 cases, `spec.schema.json`, `sample-65s.spec.json`).

**Per scene** the hand-written spec gives `ground` (water in all 7 Bloop scenes, none for the grid), `particles` (ripples, bubbles, snow, splash, none), up to 4 `members` (cast id, place sky, horizon, ground, in_water or on_water, count, accent), up to 6 `beats` (a cue word, camera wide, detail, pull_out or follow, a motion from 13, frame fact or theory), an optional `locate` (globe spins to a Natural Earth place on its cue word), an optional counter (counter or percent, cited value and label) and an optional grid (the 95% scene). Calendars appear on spoken dates. The headline is the scene's `on_screen_text`; captions are plain outlined words over full-bleed art.

**Rendering** is one FFmpeg call: palette A background, `under.ass` (ground lines, trails, grid), a numpy RGBA sprite layer piped on stdin (keyed sprites placed, moved and camera-framed per frame), `over.ass` (particles, rings, splash, globe, calendar, counter, THEORY tag, headline) and the captions. Every timed visual is checked against its aligned word (`check_cues`), and the overlap, safe-frame, line-cut, globe and calendar checks raise on a fault.

**Flux.** "Round 10 had 0 Flux calls" only because its 8 cast sprites were restored from the spike's sprite cache (painted in push B, 8 calls, about 460 neurons). Each sprite is one Flux call: black line art on a green key, keyed to alpha plus a line mask with numpy. A new topic has a new cast, so **every script needs up to 8 Flux calls**. The look is not Flux-free; the scenes are code, the subjects are Flux.

**Measured cost (round 10 results.json):** compose 151 s for 71 s of voice, budget share 0.50 (60 s of it is the sprite layer conversion). At 90 s of voice that is about 0.64 of RENDER_BUDGET_S, over the "under 0.5 at 90 s" rule. Spec size 3,400 to 4,200 characters a script.

**How the writer drives it for any topic.** The spec rides in the existing single writer call (no extra Gemini request): the writer picks a cast (id plus a short subject prompt) and fills each scene's fields from enums and cited words. Code owns all layout. Flux draws the cast in Workflow A's paint job, as it draws paintings today, and the sprites go in the scripts PR for the owner to see.

**What does not generalise** (checked against the 5 unpublished queue scripts):
- No writer has ever filled a spec. Both specs were hand-written. This is the main risk and gets its own gate (T8).
- Missing motions: gears turning (antikythera, no `spin`), a hoof tapping (clever-hans, only `shake` or `bob`), a colour change (blood-falls brine turning red; there is one accent colour, orange), a blurred photo sharpening (face-on-mars).
- The globe is Earth only: face-on-mars cannot locate Cydonia. A small island (Antikythera) may only resolve to its country.
- Grounds are outdoor only (flat, water, ice, cracked, sky, none). A lab, a courtyard or a dig site becomes `flat`.
- `crack` and `shove` only mean something on ice.
- Text-like subjects (Linear B tablets, symbols) depend on Flux drawing markings without letters.
- Layout numbers were tuned on two specs (paint-demo and sample-65s). Writer specs will hit layouts never seen.
- The port is a parity port: no new primitive is added. A script that needs a missing one gets the closest enum and the PR shows it. New primitives are a later phase, after go-live, by owner choice.

## 2. Design decisions
- **One look for every template.** `template` stays in the script (content type, hook rotation) but every script renders toon. The D3 diagram kinds map to toon `counter` and `grid`; bar and compare charts and step diagrams have no toon form and are dropped (no script in the queue uses them).
- **Where the spec lives.** `Script` gains `cast: list[CastMember]` (default empty, so old files still parse). Each scene's `visual.data` holds that scene's toon fields, validated by a strict `ToonScene` model in `schema.py`. Palette A is fixed, not a field.
- **Parity first.** The approved Bloop video is the reference. The renderer contract carries golden plans from the spike's dry build at e2c22e7 (per-shot camera zoom, per-instance boxes, event windows at sampled frames) for sample-65s and paint-demo. Production must reproduce them within tolerance, except for the deltas the owner picks at T3, which the locked tests encode.
- **Checks move left.** The spike's checks raise. In production they run twice: in Workflow A's `validate` job as a dry build (fake timings), so a failing spec is a flag in the PR before the owner merges; and at render time, where a failure is a QA failure and the daily picker moves to the next script (PLAN.md section 7 step 7).
- **Main stays green between waves.** Validate and paint accept both shapes (painted, or toon with a `cast`) until p3g-retire, so the queued scripts, the locked queue tests (`test_queue_scripts.py` and others read `queue/approved/`) and any Workflow A run in between keep passing. `render_one` requires a toon spec only from p3g-wire, which comes after p3g-respec has given every queued script one.
- **Keying stays out of secret-holding jobs** (threat model 4.12): the paint job writes raw JPEGs; a new `key-check` job in `weekly_scripts.yml` with no secret keys them and reports to `open-pr`; the render job keys again.
- **Module layout:** `pipeline/visuals/toon/` with `types.py` (Pt, Rect, Cam; contract), `sprites.py`, `globe.py`, `layout.py` (members, places, motion states, camera), `effects.py` (ground, particles, ice, rings, calendar), `scene.py` (assembly, counter, headline, THEORY, leave-out, keep-out), `checks.py`, `layer.py` (sprite layer frames). `assets/geo/world.json` (Natural Earth). Every spike number moves to `constants.py`.

## 3. Task graph
Contracts first; at most 2 tasks per wave; no shared path inside a wave. Reviews: Gate 2 applies to every task; Sec is the security reviewer; VQA is visual QA. Owner gates are T1 to T9 and M3, so they do not clash with the older G2 (F1 crop) and G6 (D3) decisions.

| Wave | Task | Role | paths_allowed (implementers) | Reviews | Sessions |
|---|---|---|---|---|---|
| 1 | p3g-contracts-spec: `CastMember`, `ToonScene` and `Script.cast` in schema.py; spec enums and caps in constants.py; locked tests for validate, writer, batch (exact check, PR body size with 4 maximum specs), paint and respec; fixtures `tests/fixtures/toon/` (the two spike specs as scripts; sample-65s itself stays untouched, lessons 2026-12-08); `assets/geo/world.json` (444 KB Natural Earth outlines) and its licence row, so validate can check place names | architect | n/a | Gate 2 | 2 |
| 2 | p3g-validate: toon rules for a script with a `cast`, beside the painted and diagram rules, which stay until p3g-retire (cues are narration words, counters cite the scene, cast ids exist, places resolve in the Natural Earth names) | implementer | `pipeline/script/validate.py` | Gate 2 | 1 |
| 2 | p3g-paint-sprites: paint the cast (line-art prefix, `queue/images/<id>/<cast id>.jpg`, at most CAST_MAX calls a script) for a script with a `cast`; a script without one keeps its scene paintings until p3g-retire | implementer | `pipeline/visuals/paint.py` | Gate 2, Sec | 1 |
| 3 | p3g-writer: writer schema and prompt fill cast and scene specs; image, camera, motion, overlay and diagram fields go | implementer | `pipeline/script/generate.py`, `pipeline/script/prompt_data.py` | Gate 2 | 1 |
| 3 | p3g-batch: exact check of counter, grid and locate words; compact spec summary and sprite list in the PR body | implementer | `pipeline/script/batch.py` | Gate 2 | 1 |
| 4 | p3g-respec: `python -m pipeline.script.respec`, one writer call per approved script without a spec (narration fixed, spec only); `weekly_scripts.yml` dispatch input `respec` runs it in place of generate, then validate, paint and open-pr as usual. The job refuses to run on a Wednesday or Saturday UTC (the writer's days; lessons 2026-12-05 says asking is not enough) and skips `sample-65s` (published, and a locked fixture) | implementer | `pipeline/script/respec.py`, `.github/workflows/weekly_scripts.yml` | Gate 2, Sec | 1 |
| 5 | p3g-gen-check: throwaway. Render dry builds and local preview frames of the writer-filled specs from the respec PR with the archived spike code, extracted by `git archive` of the tag (or of e2c22e7) into a scratch folder outside the repo, never checked out or merged; report gaps per script | architect | n/a | none | 1 |
| | **Gate T8** (owner): go or no-go on generality from those frames | | | | |
| 6 | p3g-contracts-render: every layout, camera and effect number into constants.py; `toon/types.py`; module signatures with docstrings; the 108 spike cases rewritten as locked tests per module; golden parity plans; plain-caption contract in captions tests; compose entry contract | architect | n/a | Gate 2 | 3 |
| 7 | p3g-sprites: keying, key checks, sampling, mip chains | implementer | `pipeline/visuals/toon/sprites.py` | Gate 2 | 1 |
| 7 | p3g-globe: globe locator on the Natural Earth data | implementer | `pipeline/visuals/toon/globe.py` | Gate 2, VQA | 1 |
| 8 | p3g-layout: members, places, motion states, shots, settle, leave-out | implementer | `pipeline/visuals/toon/layout.py` | Gate 2 | 2 |
| 8 | p3g-effects: ground, particles, ice, rings, calendar | implementer | `pipeline/visuals/toon/effects.py` | Gate 2, VQA | 2 |
| 9 | p3g-scene: scene assembly, counter, headline, THEORY, keep-out, under and over events | implementer | `pipeline/visuals/toon/scene.py` | Gate 2, VQA | 2 |
| 10 | p3g-checks: every spike check as a function that raises `ToonError` | implementer | `pipeline/visuals/toon/checks.py` | Gate 2 | 1 |
| 10 | p3g-compose-toon: compose with the sprite layer on stdin, frames capped at round(voice_s x FPS); plain captions | implementer | `pipeline/render/compose.py`, `pipeline/render/captions_ass.py`, `pipeline/visuals/toon/layer.py` | Gate 2, Sec, VQA | 1 |
| 11 | p3g-wire: router and render_one call toon; dry build in the validate job; `key-check` job | implementer | `pipeline/visuals/router.py`, `pipeline/render_one.py`, `pipeline/visuals/toon/__init__.py`, `.github/workflows/weekly_scripts.yml` | Gate 2, Sec, VQA | 1 |
| | **Gate M3** (owner): watch render.yml mp4s of sample-65s (parity) and two writer-filled scripts | | | | |
| 12 | p3g-speed: bring compose under RENDER_BUDGET_S at 90 s (convert only sprite boxes; LAYER_DIV 2 only if T5 allows) | implementer | `pipeline/visuals/toon/layer.py` | Gate 2, VQA | 1 |
| 13 | p3g-retire: delete the paintings path (Ken Burns, motion layers, reveals, art, sets, image prompt constants), the D3 diagram drawing and their tests; keep the text-fit helpers toon uses (`diagram._fit`, `_px`, `_statement`, `overlays.count_up_events`) by moving them into toon | architect | n/a | Gate 2, Sec | 2 |
| 14 | p3g-cso and p3g-audit (Natural Earth, Flux sprite terms, threat model: model text to libass, JPEG decode in render, the new jobs) | cso, auditor | `docs/threat-model.md` | owner sign-off | 2 |
| 15 | p3g-qa-lead and p3g-phase-review | qa-lead, architect | n/a | owner | 2 |

Rough size: about 29 sessions plus rework, say 30 to 35, the renderer port (waves 6 to 12) about 15 of them. Wave 5 is the cheap point to stop if the writer cannot fill specs.

Visual QA for every render task uses strips at each element's own cue time and frame-by-frame crops of animated overlays (lessons 2026-12-07), never sparse golden frames; the owner watches the mp4 at M3 (lessons 2026-12-05).

## 4. Fate of the old paths
| Path | Fate | Why |
|---|---|---|
| Paintings (Ken Burns, motion layers, art overlays, sets, F1 crop) | Retire in p3g-retire, after M3 | Owner: never published |
| Flux (`flux_cf.py`) | Keep, repurposed for cast sprites | Every new cast needs it; no free alternative draws arbitrary subjects |
| Cloudflare token | Keep in the `paint` job only | Same job, same scope; the spike's copy goes with the spike branch (section 6) |
| D3 diagram path | Retire the drawing; keep its text helpers inside toon | One look for every template; no queued script uses it |
| `queue/images/<id>/<n>.jpg` paintings | Delete with p3g-retire once each script has sprites | Sprites replace them |

## 5. Owner gates
- **T1. The plan.** Toon replaces paintings and D3 diagrams for every template. This reverses G2 (F1 crop, 2026-11-28) and G6 (D3, 2026-12-01). Recommended: yes.
- **T2. A sprite that fails its key check.** (a) Reject the script, flagged in the PR so you can reword the prompt, or (b) fall back to a glyph, which publishes clip art. Recommended: (a).
- **T3. Round 10's open questions.** The port bakes the answers into locked tests:
  - Close-ups may exceed SUBJECT_MAX (the hydrophone at about 1.6x)? Recommended: yes, you already posted it.
  - A close-up hides a neighbour the frame would cut, for that shot? Recommended: keep.
  - Lines heavy at 2.4 zoom (about 7 px)? Recommended: fix, so ground line width grows with zoom only up to a cap.
  - Row pull-outs barely move (about 1.0)? Recommended: accept for now.
  - Zoomed water lines rise beside the headline (B 14.5 s and 33.8 s)? Recommended: fix, so ground lines are cut at the headline band at every zoom.
- **T4. Queue migration.** The 5 unpublished scripts get specs from p3g-respec (5 writer calls, never on a Wednesday or Saturday, and about 40 Flux calls, about 2,300 neurons), reviewed in a PR. Workflow A keeps running until p3g-writer merges; its scripts get respec too. Recommended: yes to both.
- **T5. Render budget.** Round 10 is at 0.50 of RENDER_BUDGET_S at 71 s, about 0.64 at 90 s. Options: (a) p3g-speed must reach under 0.5 at 90 s at full resolution; (b) allow the half-size sprite layer (softer sprites) if (a) fails; (c) relax the rule (compose stays well inside COMPOSE_TIMEOUT_S 600). Recommended: (a), then decide between (b) and (c) on the measured number.
- **T6. Local FFmpeg for the port.** The 2026-12-07 exception covers `spike/toon/` only. Extend it to preview frames of `pipeline/visuals/toon/` in the port tasks and p3g-gen-check, so no round is built blind (lessons 2026-12-07). Production heavy tests stay CI only. Recommended: yes.
- **T7. Spike branch.** Recommended: push a tag `archive/p3d-toon` at e2c22e7 (its workflow only runs on branch pushes, so a tag runs nothing), then delete `spike/p3d-toon`. The CSO condition (PR #290) says delete the branch or roll the token; a tag in its place is a new variant, so it is proposed to the CSO for a ruling before you push it. If the CSO agrees, no token roll is needed and the port reads the code by tag (`git show` or `git archive`). Alternative: keep the branch and roll the token.
- **T8. Generality** after p3g-gen-check: go or no-go on the port, and which missing primitives (spin, colour change, non-Earth places, indoor grounds) to plan after go-live.
- **T9. Variety.** PLAN.md section 6 counts 4 to 6 visual templates against YouTube's inauthentic content policy. With one look, variety comes from per-topic casts, motions and layouts. Recommended: accept; line art needs no synthetic content disclosure.
- **M3.** Watch the parity and writer-filled mp4s before p3g-speed and p3g-retire.

## 6. Go-live, $0 and the spike branch
- **Go-live order:** agent deny rules (owner only, not visual) can be done now. R17 waits for p3g-wire, M3 and a green render.yml run on main with the toon look; then re-enable `daily-publish` last. The 78.5 s paintings go-live render is moot. If T5 ends at (a) or (b), p3g-speed comes before R17.
- **$0:** no new dependency (numpy, FFmpeg and libass are approved). Gemini: the spec rides in the writer call, so requests stay at up to 16 a run against 20 a day; respec is up to 10 on a non-writer day. Flux: up to 32 sprite calls a run (about 1,850 neurons) against 10,000 a day, fewer than today's paintings once a cast id repeats. Actions: public repo, unmetered; compose 150 to 190 s a day.
- **Spike branch:** T7. Until it is done, the CSO rules hold: no push to `spike/p3d-toon`, never merge or PR it.

## 7. Risks
- The writer may not fill specs well: cue words that are not in the narration, invented subjects (lessons 2026-12-05 theory beast), weak cast prompts. Wave 5 tests this before the port.
- Writer output grows by about 4,000 characters a script; writer calls took 15 to 55 s against a 120 s timeout. p3g-writer logs the new timings; the contracts re-prove PR_BODY_MAX_CHARS.
- Parity drift across 8 renderer tasks. Golden plans from e2c22e7 catch it, not only the case tests.
- The layout was tuned on 2 specs. Writer specs may fail checks often; failures land as PR flags, not dead daily runs, but too many leaves the queue short.
- Render budget (T5).
- Natural Earth names against the writer's place names: an unknown place is a validate problem, not a silent drop.
- Retiring the paintings path touches many locked tests; p3g-retire runs after M3 so a rollback stays cheap until then.

## Decisions made
- Flux stays for cast sprites; only the paintings path and the D3 drawing retire.
- A parity port of round 10 with owner-picked deltas, no new primitives.
- Spec checks run as a dry build in Workflow A so failures are PR flags; render-time failures are QA failures.
- A cheap generality check (p3g-gen-check) with the archived spike code comes before the costly renderer port.
- Sound design and the `@handle` label stay in the backlog until after go-live.

## Tried and abandoned
- Porting the renderer first and testing writer specs last: it would spend about 15 sessions before the main risk is known.
- A separate Gemini call for the spec: doubles writer requests against the 20 a day limit.
- Glyph fallback for failed sprites as the default: it would publish clip art (T2).

## Known risks
See section 7.

## Next step
1. Done: owner answers (above) and the YAMLs for waves 1 to 5 (`01_contracts_spec.yaml` to `07_gen_check.yaml`).
2. Next: a fresh Architect session runs p3g-contracts-spec as its YAML says. This session stopped before it to keep its context under 50%. Nothing of it is written yet:
   - schema.py models (CastMember, ToonMember, ToonBeat, ToonLocate, ToonScene, `Script.cast` default []);
   - constants.py spec enums and caps, the sprite style prefix, RESPEC_BLOCKED_WEEKDAYS;
   - fixtures `tests/fixtures/toon/` (paint-demo and Bloop as full scripts) and `assets/geo/world.json` with its LICENSES row;
   - locked tests `tests/test_schema_toon.py`, `tests/script/test_validate_toon.py`, `tests/visuals/test_paint_sprites.py`, `tests/script/test_generate_toon.py`, `tests/script/test_batch_toon.py`, `tests/script/test_respec.py`, `tests/test_weekly_respec.py`, each with a `test_acceptance` where its YAML names one;
   - their locks.yaml entries.
3. Then waves 2 to 4 (implementers), the respec dispatch on a day that is not Wednesday or Saturday, and p3g-gen-check for T8.
4. Waves 6 onwards are written as YAMLs only after T8.
5. CSO: rule on the T7 tag variant before the owner pushes the tag and deletes the branch.

## Docs
- Applied here: this plan.
- Owed at close-out (orchestrator): CLAUDE.md Status and `.harness/handoffs/orchestrator.md` (toon port planned, go-live on hold), backlog row "Port the toon look" (points here), workflow.md (a Phase 3g row).
- Owed in the tasks: PLAN.md sections 3, 6, 7 and 11 (Flux draws cast sprites, one toon look), architecture.md section 1b, spec.md (constants, schema), docs/threat-model.md (p3g-cso), docs/runbook.md (respec dispatch).
- lessons.md: none.

## Evidence
- Read: CLAUDE.md, lessons.md (2026-11-28 to 2026-12-08), `p3d-toon-plan.md`, the backlog toon rows, orchestrator.md, PLAN.md sections 3, 6, 7 and 11, architecture.md 1b, spec.md section 7, `pipeline/render_one.py`, `pipeline/schema.py`, `router.py` header, generate.py and validate.py visual parts, weekly_scripts.yml paint job, the 5 unpublished queue scripts.
- Spike at e2c22e7 by `git show`: `p3d-toon-spike.md`, `p3d-toon-r10.md`, `p3d-toon-round2.md`, `spec.schema.json`, `sample-65s.spec.json`, `paint_sprites.py`, `spike_toon.yml`, render.py structure and render_args, sprites.py and globe.py headers.
- Round 10 numbers from `out/toon-r10/spike-toon/results.json` (run 47887594069 artifact): PA compose 151.57 s, share 0.505; B compose 151.18 s, share 0.504, 8 real sprites.
- Grep of `tests/` for `queue/approved` and `validate.problems`: 10 files read the queue or validate it (among them `test_queue_scripts.py`, `test_render_default.py`, `test_weekly_images.py`), hence the both-shapes rule in section 2.
- `python tests/docs_check.py`: docs check passed. `pytest .harness/tests -q`: 90 passed.

## Owner decisions 2026-12-11 (after the clever-hans preview)
- Tap: add a `tap` motion to the toon vocabulary and a hoof knock sound played at the cue word's time (one knock per count when the line counts). Sound design moves from the backlog into the port.
- Colour: no orange on characters. The accent colour is for objects only.
- Slide: remove the slide wedge trail entirely.
- Writer: the cast prompt rules need more specific subjects (a "blindfold" came out as a bridled horse head); camera moves and edge strips need checks. These go into the wave 6 contracts after T8.

## Owner decision T8, 2026-12-12 (after p3g-gen-check)
- Go. The owner's words: match the Bloop video's theme, not 1-1; every story differs, so its animations are not copied; no more back and forth.
- The port follows the rules in `.harness/handoffs/p3g-gen-check.md` ("What T8 needs"): the same art style and no Blender. The Architect picks the motions per story.
- First extra motions: `tap` with a synthesised knock, `spin` and `colour`. Blur to sharp and text on props come after M3.
- `CastMember.kind` (object or character) is added, so "no orange on people or animals" can be checked.
- The sprite key check moves into the scripts PR (task p3g-key-check), and out of p3g-wire.
- M3 gets a written pass bar: every shot shows what its line says, no empty frames, no orange on people or animals, and one real mp4.
- The task list and the pass bar are in `.harness/handoffs/p3g-writer-retry-plan.md`. Wave 6 YAMLs follow owner approval of that plan.
