# Handoff: p3d-toon-plan (Architect)

## Goal
The owner watched the M1 renders (runs 47336044746 sample-65s, 47336099195 paint-demo) on 2026-12-05. Voice and text are approved. The painting itself is static: only the camera zoom and the snow and particle layers move, and the owner counts zoom as a transition, not animation. The owner would accept animation "like Funcheta" (`out/reference/funcheta-2` to `7`, notes.txt): off-white background, black line art, one orange accent, particles, live counters, statement text on top, camera cuts. Before choosing a direction the owner needs a spike and an example video in that style. This plan is that spike, task `p3d-toon-spike` (`.harness/tasks/phase3d/01_toon_spike.yaml`).

## Status
done (plan only, no product code), on branch `plan/p3d-toon-spike`, committed, not pushed.

## The real risk
One hand-tuned video proves nothing: the pipeline makes one video a day unattended. So the animation must come from script data the Gemini writer could fill, built from a fixed set of primitives. The spike proves this by rendering a second, different script with no code change after a recorded freeze.

## Method (no new dependency)
- Same as the diagram path: Python computes every moving thing per frame and writes libass `\p1` vector events into one `scenes.ass`, and the production `compose()` burns it over a solid background with the captions. One path per layer per frame, as the diagram spike's frame method did (17 to 21 s compose, 6 to 7% of RENDER_BUDGET_S).
- Line art is `\p1` paths with bezier curves (`b`), black outline, off-white or accent fill. No Pillow, cairo or skia. If the line art fails the look, the owner question about cairo or skia comes then, not now.
- Starting code: the diagram spike branch at `a19b0b0f092aafcbd3067468b1df2b1600815e51` (`spike/diagram/render.py`, `spike_diagram.yml`). That branch was due for deletion after G6, so the sha is pinned here.
- No camera move inside a scene. Shots are static and change only by cuts (wide, close, top). Any frame-to-frame change is a subject moving, which answers "zoom is not animation" directly.

## Scene spec (one per scene, `spike/toon/spec.schema.json`)
Flat objects, enums and short strings, no anyOf, no coordinates: the writer picks words, code does the layout.

| Field | Values | What it draws |
|---|---|---|
| `shot` | wide, close, top | Static framing. A scene over about 6 s cuts once between two shots |
| `ground` | flat, water, ice, cracked, sky, none | Backdrop line art (horizon, surface pattern) |
| `actors` (at most 3) | `glyph` from a fixed set (rock, ice_panel, wave_source, person, building, ship, drop, gear, sun, cloud, plus blob, box, dot); `count` 1 to 60; `motion` (still, drift, slide, fall, rise, pulse, spread, shake); `trail` yes or no; `accent` yes or no | The main subjects, moving along a preset path the layout picks |
| `particles` | none, wind, snow, dust, bubbles, splash, ripples | Continuous small motion, accent or line colour |
| `counter` | `label` and `value` (overlay value formats) | Live count-up under the art, monospace look |
| `grid` | `rows` x `cols`, `fill` | The Funcheta sample-size reveal: cells fill in accent over time |
| `statement` | existing `on_screen_text` | Top statement, as the diagram path (decided 2026-12-02) |

Rules: counters, grids and labels use only numbers and words the script cites, as the existing exact check would demand (the diagram spike invented a 40% and had to explain it). Unknown glyphs fall back to `blob`.

## Spike steps
1. Branch `spike/p3d-toon` from fresh origin/main. Copy the diagram spike files into `spike/toon/` and `spike_toon.yml` (push trigger on that branch; `workflow_dispatch` alone would need the file on main).
2. Write `spec.schema.json` and the glyph set as `\p1` paths.
3. Hand-write `spike/toon/paint-demo.spec.json` (sailing stones: rocks that slide with trails, thin ice panels drifting, wind, "Up to 100 m" and "60 rocks at once" as counters). Tune primitives on it, then commit with "freeze" in the message.
4. Write the second script's spec (A2) with zero change under `spike/toon/*.py`. results.json records the freeze diff; it must be empty. A missing primitive is reported, not added.
5. `--dry` locally (fake timings, no FFmpeg): events in their windows, no control bytes in event text, counters never go down and end on the value, labels fit by measured font widths.
6. Owner pushes; CI renders with the real voice (am_liam, VOICE_SPEED) and current captions:
   - T1: paint-demo, D1 palette (F4F1EA, 1A1A1A, E8501E) with current captions;
   - T1d: the same with D2 dark captions;
   - T2: script 2 in the look the owner names (default D2).
7. Evidence per video: mp4, one settled frame per scene, an 8-frame strip per scene, and a per-scene check that the accent-pixel bounding box moves across the strip. results.json: compose s, share of 300 s, Dialogue events, mp4 MB, sync within 2 frames, spec JSON size in characters, freeze diff.
8. Architect fills Results in `.harness/handoffs/p3d-toon-spike.md` from the artifact and views the frames; the handoff alone reaches main on `docs/p3d-toon-spike`.

Expected cost: about 8,000 to 15,000 events per 65 s video (3 actor groups, particles, trail, counter per frame), against 3,600 in the diagram spike. Estimate 30 to 90 s of compose (0.10 to 0.30 of the budget); the spike measures it. Fallback if over half the budget: 0.5 s `\move` segments for particles (the D1m method).

## Gemini (if a "go" makes the writer fill the spec)
- The spec rides in the existing single writer call per script, so the request count does not change: SCRIPTS_PER_BATCH 4 x SCRIPT_ATTEMPTS 2 = 8 writer calls a run (up to 16 HTTP requests with the client retry) against 20 a day.
- The risks are output size and latency (writer calls took 15 to 55 s against a 120 s timeout), the PR body cap (PR_BODY_MAX_CHARS 60,000 for 4 scripts) and a bigger exact-check surface for every label. The spike records each spec's size so the contract task can re-prove the PR body arithmetic.
- The spike makes no Gemini call by default (A3).

## Before the spike starts (owner)
- **A1. G6 reopens.** On 2026-12-01 you approved D3 (dark teal) for diagrams. Funcheta is D1 off-white with a dark caption style. The spike renders D1 and D2; a "go" would reverse that recorded decision.
- **A2. Second script.** Recommended: `queue/approved/sample-65s.json` (the Bloop: sound waves spreading, hydrophones, an ice shelf cracking, "3,219+ km"), because its motion differs from sliding rocks. Alternative: `blood-falls.json` (brine rising, a red plume, a colour change).
- **A3. A Gemini fill test: yes or no.** Yes means one extra spike job reads `GEMINI_API_KEY` on a spike branch and spends 2 writer requests to fill the spec for a third script blind. That needs a CSO note (a repo secret on a non-main branch). Recommended: no for now; ask again after a "go".
- **A4. Push permission** for `spike/p3d-toon`, and later `docs/p3d-toon-spike`. Zero Flux, so it may run any day.

**Owner answers (2026-12-05):** A1 yes, G6 reopens for the spike only (D3 stays live until a go). A2 `queue/approved/sample-65s.json`. A3 no Gemini fill test. A4 the owner pushes the branches when asked.

## Go or no-go (owner, after watching)
1. Look: does T1 or T1d read as Funcheta-style line art, or as clip art? Which caption style?
2. Motion: do the subjects move enough (rocks sliding, ice drifting, waves spreading), with no camera zoom?
3. Generality: did script 2 render with an empty freeze diff, and does it look as good as script 1? If not, which primitive was missing?
4. Render time: share of RENDER_BUDGET_S at 65 s (go needs under 0.5 at 90 s).
5. If go, what it replaces:
   - (a) only painted story and map scripts (diagram scripts keep D3), or
   - (b) everything, one look for all templates (recommended if T2 holds up: one renderer, D3 diagram kinds become toon `counter` and `grid` primitives).
   - Flux: retire it, or keep it for title or hook scenes only. Retiring removes the Cloudflare secret, the paint job and their threat model rows, and saves the daily neuron budget.
6. A go becomes a Phase 3d plan: contracts (spec schema in `schema.py`, validate rules, writer schema and prompt, batch exact check), the renderer as `pipeline/visuals/toon.py`, router wiring, visual QA, CSO (model text reaching libass).

## Decisions made
- Spec fields are enums and cited words, never coordinates, so a model can fill them and code owns the layout.
- The freeze commit plus an empty diff is the generality proof; a second hand-tuned video would not be.
- No camera moves inside a scene in the spike, so strips show subject motion only.
- Throwaway: no locked tests, `acceptance: null`, as p3c-diagram-spike. `depends_on: [p3c-diagram]`, because it reuses that module's statement helpers.

## Tried and abandoned
- A Flux line-art backdrop with vectors on top: Flux would place objects where the moving vectors cannot match them, and it spends neurons. Not planned.
- A free-form drawing spec from the model (SVG paths or coordinates): too easy to break, and impossible to validate cheaply.

## Known risks
- Glyph coverage. A fixed glyph set will not have a Clever Hans horse or the Antikythera gears in detail. `blob` plus a label is the fallback, and it may look poor. This is the question that decides generality.
- Line-art quality from hand-written beziers may read as clip art next to Funcheta's illustrated sets.
- libass cost if many actors move per frame; measured, with a `\move` fallback.
- Unescaped model text in libass (lessons.md 2026-11-26): labels go through `escape_ass_text`, and the dry check covers control bytes.

## Next step
1. Owner: answer A1 to A4, then push and merge this plan (docs and the task YAML only).
2. Orchestrator: launch `p3d-toon-spike` as an Architect session. The owner pushes `spike/p3d-toon` and downloads the artifact (`gh run download <id> -D out/spike-toon`).
3. Owner: go or no-go from the list above.

## Docs
- Applied here: this plan and `.harness/tasks/phase3d/01_toon_spike.yaml`.
- Owed at close-out (orchestrator): CLAUDE.md Status and `.harness/handoffs/orchestrator.md` (M1 verdict of 2026-12-05, the toon spike planned), workflow.md (a Phase 3d row).
- Owed only on a go: PLAN.md sections 3, 6 and 11, architecture.md, threat model (and the G6 decision record in p3c-replan-animation.md).
- lessons.md: none. M1 is the owner gate working as lessons.md 2026-11-28 intended.

## Evidence
- Read: CLAUDE.md, lessons.md (2026-11-26 to 2026-11-29), p3c-replan-animation.md, p3c-diagram-spike.md and its YAML, `pipeline/visuals/diagram.py` and `router.py` headers, compose's API, render.yml, constants (budget, voice, writer, diagram), paint-demo and the approved queue scripts, `out/reference/funcheta-3.jpg` and `funcheta-6.jpg` and notes.txt.
- Commands: see the commit; `python tests/docs_check.py` and `pytest .harness/tests -q`.
