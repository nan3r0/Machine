# Handoff: p3c-motion-spike (Architect)

## Goal
Measure on the runner what makes a painted video stop feeling like a row of stills, before p3c-contracts-script and p3c-contracts-render lock numbers (p3c-wave1b-plan, p3c-plan "The look" and "Chained scenes"):
- Chained prompts (one journey per story) and a camera that carries across each cut (C1) against independent shots (C0).
- FFmpeg-only motion layers over a painting: M1 fog, M2 ripples, M3 particles (snow, dust, bubbles).
- The number overlay with no box and no ring: O1 large type set into clear space the prompt left, in two zones; O2 a fog reveal for a percent.
- Compose seconds against RENDER_BUDGET_S (300 s) at bm_lewis's real length, with the share each layer adds.

Fixed base (G2): K1 at 4x, F1 centre crop, T1 xfade zoomin at 0.5 s, FLUX_STYLE_PREFIX. Voice bm_lewis at 0.9, lang "b".

## Status
done. The re-run (run 46175815740, paint job 2026-12-01 13:48 to 13:49 UTC, render job 13:49 to 14:19 UTC) made real paintings and rendered all 16 variants. G2b is answered in part (below). Results were filled in by the Architect on `plan/p3c-replan-animation` (`.harness/handoffs/p3c-replan-animation.md`), not on a separate `docs/p3c-motion-spike` branch.

## Results (run 46175815740, artifacts `paint` and `spike`, owner copy in `out/spike-motion/`)
- **Real paintings:** `paint/flux.json` has `real_paintings: true` and 19 of 19 calls returned HTTP 200 at FLUX_STEPS 4, from 1.4 to 8.86 s a call (mean 4.76 s). No test-pattern stills. The first run's 429s (lessons.md, 2026-11-29) were a same-day clash with another spike, not this spike's size: 19 calls are about 1,100 of the 10,000 daily neurons.
- **Every variant kept sync** (`sync_ok` true, no `timed_out_after_s`).
- **Compose seconds** (budget RENDER_BUDGET_S 300 s; S is 84.7 s of bm_lewis, A is 72.6 s):

| Variant | compose s | share |
|---|---|---|
| s_c0 (old camera) | 78.4 | 0.261 |
| s_c1 (chained, surge, 1.25) | 79.9 | 0.266 |
| s_c1_again (noise check) | 79.2 | 0.264 |
| s_c1_z115, s_c1_z140, s_c1lin | 78.5, 79.9, 79.7 | 0.262 to 0.266 |
| s_bare (no captions, no type) | 78.4 | 0.261 |
| s_m1fog, s_m3particles, s_m2ripples (every shot) | 84.3, 88.2, 101.1 | 0.281, 0.294, 0.337 |
| s_full_o1top, s_full_o1mid, s_full_o2 (per-scene mix) | 91.6, 89.8, 93.3 | 0.305, 0.299, 0.311 |
| a_full_o1top, a_full_o1mid, a_full_o2 | 77.1, 74.5, 79.5 | 0.257, 0.248, 0.265 |

- **Layer shares** (`shares` in results.json, against run-to-run noise of -0.002): C1 over C0 +0.005, captions and type +0.005, fog +0.014, particles +0.028, ripples +0.071 (every shot), per-scene motion mix +0.039, O2 fog reveal +0.006. The full stack scaled to a 90 s video is about 99 s, a 0.33 share. Every layer fits; none has to be dropped for cost.
- **What the frames show** (`*_shots.png`, `*_settled.png`, the reveal mid-move frame; the Architect cannot watch the mp4s):
  - The top-zone number sits on open sky in S scenes 6 to 8 and A scene 7. The mid-zone number sits on dark open water in A scene 2 and clear of the captions.
  - O2 at 85% on A scene 7 shows the iris working, but the painted moon sits right under the number: Flux did not keep that space clear. Clear space is a hint, not a guarantee.
  - M3 snow and bubbles read clearly; fog reads as soft cloud over the lower frame.

### G2b answers (owner, 2026-12-01)
- **Decided:** the re-run's paintings are better than before, and paintings with Ken Burns and zoom transitions are accepted as the baseline for painted scenes.
- **Not yet decided** (the "G2b remainder", see `.harness/handoffs/p3c-replan-animation.md`): C1 or C0 and its easing and end zoom, each motion layer, the O1 zone, and O2. The Architect's recommendation is there. p3c-contracts-script waits for these answers.

## What changed (spike branch only, never merged)
- `spike/motion/flux.py`: the paint part of spike/p3c-paint's `spike/flux.py`. The text test, seed test, auth test and quota loop are gone, because they were answered in p3c-render-spike.
  - It paints each `image` and each `image_mid` of the two stories: 19 calls.
  - An assert, checked before the first call, keeps the total at most 20.
  - Redaction, refused redirects, the recorded error bodies and the FFmpeg test stills without secrets are as before.
  - `flux.json` records each prompt, status, seconds and sha256_16, and is rewritten after every call.
- `spike/motion/render.py`: the render runner. It voices both stories with bm_lewis, aligns them, writes `captions.ass` and `scenes_top.ass` / `scenes_mid.ass`, then runs one timed FFmpeg call per variant and writes `results.json` after each.
  - Voice: `kokoro.VOICE_LANG_CODE` and the bm_lewis sha256 are set on the module at runtime, as spike/p3c-voice did. `voice="bm_lewis"` is passed explicitly, because the default argument binds at import. results.json records `voice` and `voice_s`.
  - Camera:
    - C0 is p3c-render-spike's (push 1.15, still 1.03, pans at 1.15).
    - C1 pushes every shot from 1.0 to C1_END 1.25, so each shot opens pulled out and ends pushed in. The T1 zoom continues the push through the cut.
    - Two easings: "surge" (u = p + 0.6 sin(2πp)/2π, so the zoom rate is 1.6 times the mean at both cuts and 0.4 times mid-shot) and "lin" (a constant rate).
    - Under C1 a pan keeps its sideways drift on top of the push, and "still" pushes too.
  - Motion layers, per clip before the xfade:
    - Each is a texture made once per clip at low resolution, looped for exactly the clip's frames and scrolled with `crop`. No per-frame geq at full size.
    - M1 `fog`: blurred noise as the alpha of a pale blue-grey layer, about 4 to 23% cover, drifting 9 px a second.
    - M2 `ripples`: two sine displacement maps (at most 3 px), none in the top 35% of the frame and full strength at the bottom, scrolled sideways. `displace` runs in gbrp so the planes move together.
    - M3 particles: sparse soft dots, about 1 in 100 six-pixel cells, at 55% white. `snow` falls, `dust` drifts sideways and `bubbles` rise.
  - O1:
    - The number is Montserrat Bold at 210 px in amber E3A332, with no outline. A soft dark halo (blurred border at alpha 60) takes the outline's place.
    - It counts up with a cubic ease-out over COUNTER_STEPS, fades in over 0.4 s, drifts up 24 px across the scene and fades out.
    - The label is 60 px cream, below the number, fading and drifting with it.
    - Two zones: "top" (number at y 470, label at 610, the prompt's "empty ... upper third") and "mid" (840 and 985, the prompt's "wide calm empty ... across the middle", painted separately as `<n>_mid.jpg`).
  - O2: a dark fog iris (1C262D at 90%, 32 px soft edge) closes in on the number over the count-up, until it covers the percent's share of the frame. For 95%, a clear circle of 5% of the frame, radius 181 px, stays open. The O1 type sits on top.
    - Built in FFmpeg: geq on a quarter-size mask with the radius a function of T, scaled up, and overlaid only for that scene's frames.
  - Frame arithmetic as in p3c-render-spike: the clips must join to exactly round(voice_s × 30) frames (asserted), every shot must be longer than two transitions (asserted), and `sync_ok` checks the mp4 against the voice within 2 frames.
  - Evidence per variant:
    - the mp4;
    - two 8-frame strips, 0.125 s apart, across two chained cuts (`<tag>_cut<i>_strip.png`);
    - one frame per painting (`<tag>_shots.png`);
    - full-resolution frames of each overlay once settled (`<tag>_scene<n>_<kind>_settled.png`);
    - for O2, the reveal mid-move (`<tag>_scene<n>_reveal_midmove.png`).
  - results.json `shares` holds the share of RENDER_BUDGET_S each layer adds, as a difference between two variants (DELTAS in render.py).
  - A variant over the 1500 s call timeout is recorded as `timed_out_after_s`. It counts as a result, not a failure.
  - `--dry` builds every graph and .ass file with fake timings.
- `spike/motion/s.json` (S): the sailing stones. The narration is p3c-render-spike's s90 word for word (216 words, about 88 s at 147 wpm), with chained prompts and a `motion` key per scene.
- `spike/motion/a.json` (A): sample-65s with the words unchanged, chained prompts and `motion` keys.
- `.github/workflows/spike_motion.yml`: push to `spike/p3c-motion` only, `contents: read`.
  - `paint` is the only job with the Cloudflare secrets, which are step env only.
  - `render` holds no secrets. It downloads the stills to `runner.temp`.
  - There is no quota job.
  - The paint artifact is kept 30 days (the stills may be committed later) and the spike artifact 14 days.

### Variants (one compose call each)
| Tag | Story | Camera | Motion | Overlay | Measures |
|---|---|---|---|---|---|
| s_c0 | S | C0 | none | O1 top | today's camera with the new type |
| s_c1 | S | C1 surge | none | O1 top | base for the layer shares |
| s_c1_z115, s_c1_z140 | S | C1 surge, end zoom 1.15 and 1.40 | none | O1 top | end zoom, beside s_c1 at 1.25 |
| s_c1lin | S | C1 lin | none | O1 top | easing |
| s_bare | S | C1 surge | none | none, no captions | captions and type share |
| s_m1fog | S | C1 surge | fog on every shot | O1 top | M1 |
| s_m2ripples | S | C1 surge | ripples on every shot | O1 top | M2 |
| s_m3particles | S | C1 surge | each scene's particle kind, else dust, on every shot | O1 top | M3 |
| s_full_o1top | S | C1 surge | per scene | O1 top | full stack, the budget case |
| s_full_o1mid | S | C1 surge | per scene | O1 mid, `_mid` stills | second placement |
| s_full_o2 | S | C1 surge | per scene | O2 for the percent, O1 top for the rest | O2 |
| a_full_o1top, a_full_o1mid, a_full_o2 | A | C1 surge | per scene | as above | the same on sample-65s |
| s_c1_again | S | as s_c1 | none | O1 top | run-to-run noise: a layer share below it has no measurable cost |

16 variants. They run in this order: s_c1, s_full_o1top, s_c0, a_full_o2, s_full_o2, s_full_o1mid, a_full_o1top, a_full_o1mid, s_c1_z115, s_c1_z140, s_c1lin, s_bare, s_m1fog, s_m3particles, s_m2ripples, s_c1_again. The budget case and the looks come first. The every-shot layers come last, because they are the likeliest to run long (ripples converts every frame to gbrp and back), so a step timeout loses only them.

## Prompts and scene numbers (p3c-contracts-script and p3c-validate-images copy these)
Style prefix FLUX_STYLE_PREFIX, added in front of each prompt. Scene numbers are 1-based. Stills land in the `paint` artifact as `stills/<s|a>/<scene>.jpg` and `<scene>_mid.jpg`.

**(S) sailing stones, one journey: ridge, playa floor, storm, hillside, winter pond, ice, the rock, night**
| Scene | camera | motion | image | overlay |
|---|---|---|---|---|
| 1 | push_in | dust | High on a rocky desert ridge at dawn, looking down across a vast dry lakebed far below, its pale cracked floor stretching to dark mountains, soft pink light low in the sky, a few tiny rocks on the flat ground | none |
| 2 | pan_right | dust | Down on the same pale cracked lakebed at dawn, low to the ground, a single long shallow groove curving away toward a dark heavy rock in the distance, long pink morning shadows, dark mountains behind | none |
| 3 | still | fog | The same lakebed at dusk as a dark storm rolls in over the mountains, wind whipping pale dust across the cracked floor, the heavy rock and its groove in the foreground, rain puddles forming | none |
| 4 | pan_left | fog | Twilight after the storm on a rocky hillside above the same lakebed, a small camera on a tripod in the foreground looking down at the flat floor, the first stars appearing, mist drifting over the playa | none |
| 5 | push_in | ripples | Down on the same lakebed in winter, a shallow pond now covering the cracked floor, a thin sheet of ice catching cold blue morning light, the heavy rocks half submerged, frost on the dark mountains | none |
| 6 | push_in | ripples | Close over the same shallow winter pond, broken panels of thin ice drifting slowly among dozens of rocks, ripples in a light wind, pale winter sun, empty open sky filling the upper third of the picture | counter, "rocks moving at once", 60 |
| 6 mid | | | Close over the same shallow winter pond, broken panels of thin ice drifting slowly among dozens of rocks, pale winter sun, a wide calm empty stretch of smooth water across the middle of the picture | |
| 7 | pan_left | ripples | Following one large flat rock as a drifting slab of ice pushes it through the shallow pond, a muddy trail forming behind it, low golden light skimming the water, empty open sky filling the upper third of the picture | timer, "up to 5 m a minute", 60 (spike look only, no fact) |
| 7 mid | | | Following one large flat rock as a drifting slab of ice pushes it through the shallow pond, a muddy trail behind it, low golden light, a wide calm empty band of smooth water across the middle of the picture | |
| 8 | push_in | none | Night over the same dry lakebed, the pond gone, long faint tracks behind the rocks glowing softly in moonlight, dark mountains on the horizon, empty starry sky filling the upper third of the picture | percent, "mystery solved", 100% (spike look only) |
| 8 mid | | | Night over the same dry lakebed, the pond gone, faint tracks behind the rocks in moonlight, the Milky Way over dark mountains, a wide empty stretch of smooth dark ground across the middle of the picture | |

**paint-demo (p3c-contracts-script):** p3c-render-spike's draft took the s90 prompts of scenes 1, 2, 3, 5, 6 and 7. It now takes the (S) prompts of those scenes from the table above, because the old prompts were not chained. For an overlay scene, the still to commit is `<n>.jpg` if G2b picks the top zone and `<n>_mid.jpg` if it picks mid. The `image` text in the fixture is the prompt of that still.

**(A) sample-65s, one journey: ship, down the cable, the deep, south through the ice, the glacier, the night ocean**
| Scene | camera | motion | image | overlay |
|---|---|---|---|---|
| 1 | push_in | ripples | A lone research ship on a dark southern Pacific swell at dusk, a thin cable trailing from its stern down into the water, low storm clouds on the horizon, faint amber deck lights reflected on the waves | none |
| 2 | push_in | bubbles | Deep below the same swell, the thin cable from the ship descending into blue darkness, a hydrophone hanging on it, faint rings of sound rippling outward, empty dark water filling the upper third of the picture | counter, "kilometres apart", 3219 |
| 2 mid | | | Deep below the same swell, the thin cable from the ship descending into blue darkness, a hydrophone hanging on it, faint rings of sound, a wide empty band of dark open water across the middle of the picture | |
| 3 | still | dust | Further down in the same deep blue water, far below the cable, a vast shadowy shape of an unknown creature, a whale silhouette and the faint outline of a submarine, pale shafts of light from far above | none |
| 4 | (keeps scene 3's painting) | | none | none |
| 5 | pan_left | snow | Back up at the surface, the same small ship sailing south through icy grey water toward distant Antarctic ice cliffs, floating chunks of ice, a pale low sun behind thin clouds, light snow falling | none |
| 6 | push_in | fog | Closer to the same Antarctic ice cliffs, a giant iceberg cracking and breaking away from the glacier wall, huge slabs of ice falling into dark churning sea, spray and mist, cold blue light | none |
| 7 | pan_right | ripples | Night on the open ocean beyond the glacier, seen from just above the waves, moonlight glinting on the swell, a lone iceberg on the far horizon, empty starry sky filling the upper third of the picture | percent, "still unexplored", 95% |
| 7 mid | | | Night on the open ocean beyond the glacier, seen from just above the waves, a lone iceberg on the far horizon, starry sky, a wide calm empty stretch of dark water across the middle of the picture | |

## Proposals for G2b (confirm or change from the run)
- **MOTION_LAYERS** = ("fog", "ripples", "snow", "dust", "bubbles"), minus any G2b drops.
  - **The writer picks one per scene with an optional `motion` key.** Absent means none.
  - Only the prompt's author knows whether a picture holds water, air, snow or the deep. A rule would have to parse the prompt, or guess from the template.
  - Writer schema: a flat `motion` enum with "none", like `overlay_kind`. A bad value is dropped in code.
- **Writer prompt wording for overlay scenes:** end the prompt with the zone the run shows Flux keeps clear, word for word:
  - top: "empty open sky filling the upper third of the picture" (or "empty dark water ..." underwater);
  - mid: "a wide calm empty stretch of ... across the middle of the picture".
  - Pick the zone whose `_settled.png` frames show the number on clear space in most of the 5 overlay scenes.
- **Chained wording** (already in p3c-plan): each prompt names "the same <place>" from the scene before, and says where the camera has gone ("down on", "closer to", "back up at", "further down in").
- Constants for p3c-contracts-render, as run here:

| Constant | Spike value | Decided by |
|---|---|---|
| CHAIN_END_ZOOM, CHAIN_OPEN_ZOOM | 1.25 (1.15 and 1.40 also run), 1.0 | C1 at G2b: s_c1_z115, s_c1, s_c1_z140 |
| CHAIN_EASE, CHAIN_SURGE | "surge", 0.6 (or "lin") | s_c1 against s_c1lin |
| Pans under C1 | keep their drift on top of the push | G2b |
| FOG_RGB, FOG_DRIFT_PX_PER_F, fog lut | C9D3DA, 0.3, `clip((val-100)*3,0,255)*0.4` | M1 |
| RIPPLE_PX, RIPPLE_DRIFT_PX_PER_F, calm top share | 3, 1.0, 0.35 | M2 |
| PARTICLES (dx, dy px a frame), alpha, cell | snow (0.6, 2), dust (0.8, -0.2), bubbles (0, -2); 0.55; 6 px | M3 |
| OVERLAY zone centres (number, label) | top (540, 470), (540, 610); mid (540, 840), (540, 985) | O1 zone |
| OVERLAY_NUM_FS, OVERLAY_LABEL_FS, halo | 210, 60, \bord 6 / 4 blurred 8, alpha 60, 141418 | O1 |
| Number and label colour | E3A332 (CARD_ACCENT_RGB), F2E6CC | O1 |
| OVERLAY_DELAY_S, fade, drift | 0.3, 0.4 s in and out, 24 px up over the scene | O1 |
| Count-up | COUNTER_STEPS 30 at 0.1 s, cubic ease-out | O1 |
| IRIS_RGB, IRIS_ALPHA, IRIS_EDGE_PX | 1C262D, 0.9, 32; centred on the number | O2 |

## Decisions made
- **One compose call per variant, so each layer's share is a subtraction** (DELTAS). The "every shot" motion variants give each layer's own cost. The per-scene variant gives the real mix.
- **(S) keeps s90's words.** TIKTOK_WORDS is still (149, 216) in constants.py, and s90 is 216 words. At bm_lewis's 147 wpm that is about 88 s, which is the task's "about 90 s". Padding to 220 words would mean new unchecked words for no gain.
- **Two placements, one prompt each.** Each overlay scene is painted twice, once with the clear space in the upper third and once in the middle. That makes 19 calls, under the 20 limit.
- **O2 in FFmpeg, not libass.** A libass full-frame drawing with `\blur` is rasterised again on every frame and has no texture. The FFmpeg mask is computed at quarter size and laid over only that scene's frames. The libass version was not timed (see Tried and abandoned).
- **Motion layers are built once per clip and scrolled with crop**, never generated per frame at 1080x1920. The masks scroll in gray, so a crop offset is not rounded to the chroma grid.
- **No quota, seed or text tests.** p3c-render-spike answered them.
- **The voice is set at runtime on `pipeline.voice.kokoro`**, so the same code path runs. `pipeline/` is not edited.

## Tried and abandoned
- Particle density from a noise threshold at full or quarter size: the `noise` filter's uniform mode spans 128 ±50 in whole steps, so the sparsest threshold lights 1 cell in 100. That is too dense at a 4 px cell. It now uses 6 px cells. Found by reading vf_noise.c before the run, not on the runner.
- A libass darkness iris for O2: dropped before the run. It costs a blurred full-frame raster on every frame, and it cannot carry a fog texture.
- Ripple maps generated in gray and converted to gbrp: dropped. A range conversion can move 128 to about 130, a constant 2 px shift. The maps are made in gbrp directly.

## Known risks
- **Nothing ran locally**, because FFmpeg is not installed (by rule). `--dry` checks only the graph text, the frame arithmetic and the .ass rules. Filter option errors show up on the first run. Expect one fix round on the branch. A fix push starts a fresh run that paints again (19 calls, about 1,100 neurons), because "Re-run failed jobs" reruns the old commit's code. Two runs in one UTC day stay well inside the allowance.
- **The overlay timing is unproven:** the iris and fog streams are offset with setpts and rely on `overlay`'s pass-through before the first and after the last overlay frame. `sync_ok` and the frame counts would show a stall.
- **The 16 variants may take 70 to 110 minutes** on the runner. The step limit is 130 minutes, and results.json is written after each variant. The order puts the most important answers first.
- **sample-65s has `template: "steps"`.** Under p3c-plan's chained rule, the production router would not chain it. The spike chains it, as the task asks. p3c-contracts-script or p3c-validate-images must either change sample-65s's template to "story" or narrow the rule. Owner or Architect decision before wave 3. **Resolved in p3c-replan-animation:** "steps" and "chart" scripts now render as diagram videos, so sample-65s moves to `template: "story"` in p3c-validate-images and stays painted and chained.
- **The S timer (60) and the 100% percent have no fact behind them.** They are for the look only, as in p3c-render-spike. The O2 look on a real percent is a_full_o2 (95%).
- **Clear space depends on Flux honouring the hint**, which schnell does loosely. The settled frames are the evidence. Nothing measures it automatically.
- **Cloudflare's 10,000 daily neurons are shared with p3c-i2v-spike** (about 1,100 here). Do not push on a UTC day when the i2v spike makes a Workers AI video call.

## Next step
Update 2026-12-01: steps 1 to 4 are done, step 5 is answered in part (see G2b answers), and step 6 is done on `plan/p3c-replan-animation`. Left: the G2b remainder, then steps 7 and 8 once that branch is merged.

Exact owner steps (as written before the run):
1. From the main checkout: `git push -u origin spike/p3c-motion`. Do not open a PR. The push starts `spike-motion`, since ci.yml runs only on pushes to main and scripts/**. Check first that no p3c-i2v-spike Workers AI video call ran, or will run, on the same UTC day.
2. Watch it with `gh run list --branch spike/p3c-motion --limit 1`, or the Actions tab, then spike-motion. Expect about 5 minutes for paint and 70 to 110 minutes for render.
3. If **render** fails on a runner hiccup (a download or install error), use "Re-run failed jobs", so paint is not repeated. If it fails in `spike.motion.render` (an FFmpeg filter error, in results.json or `logs/`), send the run id to an Architect session for a fix. The fix push starts a fresh run that paints again: 19 calls, about 1,100 neurons, so two runs in one UTC day fit the allowance.
4. Download both artifacts: `gh run download <run-id> -D out/spike-motion`. They hold no secrets. Keep `out/spike-motion/paint`: its stills may be committed by p3c-contracts-render.
5. **G2b.** Watch the mp4s in `out/spike-motion/spike/` and answer:
   - **Camera, C1 or C0:** compare `s_c1.mp4` with `s_c0.mp4` and look at the cut strips. If C1, pick the easing, surge (`s_c1`) or linear (`s_c1lin`), and the end zoom: 1.15 (`s_c1_z115`), 1.25 (`s_c1`) or 1.40 (`s_c1_z140`).
   - **Each motion layer, yes or no:** M1 fog (`s_m1fog`), M2 ripples (`s_m2ripples`), M3 particles (`s_m3particles`, and snow, dust and bubbles in `a_full_*`). Then the per-scene mix (`s_full_o1top`, `a_full_o1top`): does the writer picking one per scene work?
   - **O1:** the type look (`*_settled.png` and the mp4s). Which zone kept the number on clear space, top (`*_full_o1top`) or mid (`*_full_o1mid`)?
   - **O2:** the fog reveal for a percent (`a_full_o2`, scene 7, with `*_reveal_midmove.png`). O1, O2 or both?
   - **Budget:** `results.json` gives `compose_s` per variant and `shares` per layer. The full stack is `s_full_o1top` or `s_full_o2` against 300 s. A layer can be dropped for cost even if you like it.
6. Then an Architect session fills in Results here, on its own branch `docs/p3c-motion-spike` (this .md only, no spike code). Push and merge it **before wave 3**, because p3c-contracts-script reads it.
7. After that merge, delete the spike branch: `git push origin --delete spike/p3c-motion` and `git branch -D spike/p3c-motion`.
8. `spike/p3c-paint` is no longer needed. Its flux.py and paint.py are copied here. Delete it now: `git push origin --delete spike/p3c-paint` and `git branch -D spike/p3c-paint`.

## Docs
- Applied: none. The spike branch is never merged.
- Owed after the run, on `docs/p3c-motion-spike`: this handoff with Results (timings, shares, G2b answers, the zone that held, final constants); the orchestrator State (G2b outcome); a CLAUDE.md Status line (wave 1b motion spike done).
- Owed by tasks: PRD.md section 7 rows for the G2b answers (p3c-contracts-script); PLAN.md sections 3, 6 and 11 for motion layers and the chained camera at phase close-out; the sample-65s template question (see Known risks) in p3c-contracts-script.
- lessons.md: none. No mistake was found in this session.

## Evidence
- `python -m spike.motion.render out/stills out/spike-dry --dry`: all 16 variants built. The frame-join and shot-length asserts held for both stories. The control-character, safe-top and caption-band asserts held for both zones' scenes.ass.
- `python -c "from spike.motion.flux import plan; ..."`: 19 paintings planned (the limit is 20). The longest prompt is 215 characters, under IMAGE_PROMPT_MAX_CHARS 300.
- `ruff check spike/motion`: clean, after `ruff format spike/motion`.
- Read: the task YAML, p3c-wave1b-plan, p3c-plan ("The look", "Chained scenes", scene format, writer), p3c-render-spike, p3c-voice-samples, lessons.md, ass_kit.py, kokoro.py, the constants used, and spike/p3c-paint's flux.py, paint.py, s65.json, s90.json and spike_paint.yml.
- The workflow parses with `yaml.safe_load`: jobs paint and render, `contents: read`. actionlint is not installed locally, so it was not run.
- Not run: FFmpeg, Kokoro, alignment and the Cloudflare calls (runner only).
