# Handoff: p3c-render-spike (Architect)

## Goal
Measure on the runner how a painted video is built, before p3c-contracts-render locks numbers (`.harness/handoffs/p3c-plan.md`, "The look, and how a painted video is built"):
- Ken Burns on a still without whole-pixel stepping: K1 (upscale 2, 4 or 6 times, then zoompan) against K2 (a perspective window with cubic interpolation).
- Fit of the square still to 9:16: F1 (centre crop) against F2 (the square over a blurred fill of itself).
- Zoom transition: T1 (xfade zoomin) against T2 (a zoom through a hard cut).
- Overlays with no box: a counter, a timer and a ring.
- Compose time against RENDER_BUDGET_S (300 s) for a 90 s narration.
- Real Flux facts: format, size, seconds per call, the auth error body, the seed, the text rate and the daily-limit refusal.

## Status
done. The spike ran on the runner with real paintings, and G2 is partly answered (2026-11-28). Results below; closed out in p3c-wave1b-plan, which also plans what G2 left open.
- This handoff goes to main on `plan/p3c-wave1b`, not on a `docs/p3c-render-spike` branch. Then delete `spike/p3c-paint`.

## Results
### Owner gate G2 (2026-11-28)
- Approved: K1 at 4x, F1 centre crop, T1 xfade zoomin (at the spike's 0.5 s), the Flux stills and FLUX_STYLE_PREFIX as worded.
- Not approved: the overlay look. The ring looks pasted on, and the owner wants no ring and no box. The video also feels like a row of stills. Both go to p3c-motion-spike (p3c-wave1b-plan).
- **Superseded:** the RING_* rows and the overlay position and size rows in "Proposed constants" below. p3c-contracts-render takes the overlay numbers from p3c-motion-spike instead.

### Timings (`spike/results.json`)
The "90 s" story voiced in 80.35 s with af_heart, so `compose_s_per_90s` scales it linearly. Every method kept sync (video within one frame of the voice) and none timed out.

| Tag | compose_s | share of RENDER_BUDGET_S | per 90 s | mp4 MB |
|---|---|---|---|---|
| s90_k1x2_f1_t1 | 65.4 | 0.22 | 73.2 | 15.4 |
| **s90_k1x4_f1_t1 (approved)** | 86.9 | 0.29 | 97.3 | 15.3 |
| s90_k2_f1_t1 | 98.8 | 0.33 | 110.7 | 15.7 |
| s90_k1x4_f2_t1 | 82.7 | 0.28 | 92.6 | 13.1 |
| s90_k1x4_f1_t2 | 74.8 | 0.25 | 83.8 | 15.8 |
| s65_k1x4_f1_t1 | 71.9 | 0.24 | 92.7 | 11.0 |
| s65_k2_f2_t2 | 68.5 | 0.23 | 88.2 | 9.6 |
| s90_k1x6_f1_t1 | 115.7 | 0.39 | 129.6 | 15.0 |

### Flux facts (`paint/flux.json`, `quota/quota.json`)
- JPEG, 1024 x 1024, 1.3 to 2.2 s a call (mean 1.7 s) at FLUX_STEPS 4.
- Bad token: HTTP 401, code 10000.
- `seed`: refused, HTTP 400, code 5006. No seed, so recurring characters cannot hold across paintings. Recurring settings, palette and silhouettes can.
- Daily limit: HTTP 429, code 4006, "daily free allocation of 10,000 neurons", after 84 calls at steps=8 that followed the paint job's 34 paid calls at steps 4 (its seed and bad-token calls were refused). That matches the pricing formula (about 58 neurons a call at 4 steps, 96 at 8), so about 173 calls a day at FLUX_STEPS 4 holds.
- The flux_cf contract (`tests/visuals/test_flux_cf.py`) matches the real bodies. No contract change.
- Text rate: not counted from `text_sheet.png`. The owner approved the stills as they are; the PR review of every painting (G4 a) stays the control.

## What changed (spike branch only)
- `spike/flux.py`: a throwaway Flux client (stdlib urllib, redirects refused).
  - `paint` makes 14 story stills (6 for sample-65s, 8 for the 90 s narration) and 20 text-test images with a 5 x 4 contact sheet.
  - It makes 3 seed calls (seed 42 twice, seed 7 once), so the result shows whether the seed is honoured, not just accepted.
  - It makes one auth-failure call with a fixed bogus token, never derived from the real one.
  - Without the secrets it writes FFmpeg stills instead (testsrc2 and gradients) and records `real_paintings: false`.
  - `quota` calls at steps=8 (at most 250 calls). A refusal is recorded in full and retried once after FLUX_RETRY_WAIT_S, so a per-minute 429 or a passing 5xx is not mistaken for the daily cap. Two refusals in a row end the loop.
  - `flux.json` and `quota.json` are rewritten after every stage or call. Network errors of any kind are recorded rather than raised, and the uploads run on `always()`, so a crash or timeout after the allowance is spent still leaves the evidence.
  - The token and account id are replaced with `<redacted>` in every recorded body, header and error, because artifacts of a public repo can be downloaded.
- `spike/paint.py`: the render runner. For each story it voices with Kokoro (the current af_heart), aligns, and writes captions.ass plus scenes.ass (overlays). Then it runs one timed FFmpeg call per method, covering the stills, Ken Burns, the transition, both subtitle layers and the loudnorm audio, encoded with the same settings as compose.py. After each method it writes `results.json`.
  - Frame arithmetic is in whole frames. The clips must join to exactly round(voice_s × 30) frames (asserted), so the picture changes stay on the voice.
  - Each shot must be longer than two transitions (asserted).
  - A method that passes the 1500 s call timeout is recorded as `timed_out_after_s`. It counts as a result (it does not fit), not a failure. K1 at 6x runs last, so it cannot use up the step's time before the others have run.
  - Besides the strips, it writes full-resolution frames of every overlay once its count settles, plus the ring mid-fill.
  - `--dry` builds every graph and .ass file locally with fake timings and runs no FFmpeg.
- `spike/s65.json`: sample-65s with per-scene `image`, `camera` and `overlay` (narration unchanged).
- `spike/s90.json`: a 216-word sailing-stones narration with 8 scenes and 8 images, for the 90 s budget case (spike only, never published).
- `.github/workflows/spike_paint.yml` has three jobs:
  - `paint` holds the secrets and uploads `paint`.
  - `render` has no secrets. It downloads the stills to `runner.temp`, then uploads `spike`, even on failure.
  - `quota` holds the secrets. It runs only after a green render and uploads `quota`.
- I made no change to `pipeline/render/compose.py` or `pipeline/render_one.py`. The spike calls the pipeline modules directly, which is simpler and leaves production code untouched.

### Methods run (all on the voiced narrations)
| Tag | Story | Ken Burns | Fit | Transition |
|---|---|---|---|---|
| s90_k1x2_f1_t1 | 90 s | K1, 2x | F1 | T1 |
| s90_k1x4_f1_t1 | 90 s | K1, 4x | F1 | T1 |
| s90_k2_f1_t1 | 90 s | K2 | F1 | T1 |
| s90_k1x4_f2_t1 | 90 s | K1, 4x | F2 | T1 |
| s90_k1x4_f1_t2 | 90 s | K1, 4x | F1 | T2 |
| s65_k1x4_f1_t1 | sample-65s | K1, 4x | F1 | T1 |
| s65_k2_f2_t2 | sample-65s | K2 | F2 | T2 |
| s90_k1x6_f1_t1 | 90 s | K1, 6x | F1 | T1 (run last) |

All four CAMERA_MOVES appear in both stories: push_in to 1.15, still to 1.03, and pan_left and pan_right across the 15% a 1.15 crop leaves.

## Owner steps (exact)
Prerequisite: G3 is done, meaning the repo secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` exist. Without them the run still works, on test stills, and the quota job skips itself.
1. From the main checkout: `git push -u origin spike/p3c-paint`. Do not open a PR.
2. The push starts the `spike-paint` workflow, because ci.yml runs on pushes to main and scripts/** only. To watch it: Actions tab > spike-paint, or `gh run list --workflow spike_paint.yml --branch spike/p3c-paint`.
3. Expect about 10 minutes for paint, 40 to 90 minutes for render (8 methods, with K1 at 6x the slowest) and 10 to 20 minutes for quota.
4. If **render** fails, use "Re-run failed jobs". That reruns render (and then quota) on the same paintings, so you are not painted twice.
5. If **paint** fails after quota has run that day, wait until after 00:00 UTC before re-running, because the allowance is spent. The quota job only runs after a green render, so the first run cannot hit this.
6. Download the three artifacts, `paint`, `spike` and `quota`: `gh run download <run-id> -D out/spike-run`. They hold no secrets. Then tell the orchestrator the run id.
7. G2: watch the mp4s in `spike/`. Approve:
   - the Ken Burns method;
   - the fit, F1 or F2 (compare `s90_k1x4_f1_t1` with `s90_k1x4_f2_t1`);
   - the transition, T1 or T2 (compare `s90_k1x4_f1_t1` with `s90_k1x4_f1_t2`);
   - the overlay look (the counter in scene 6, the timer in scene 7 and the ring in scene 8 of s90; the counter in scene 2 and the ring in scene 7 of s65);
   - the FLUX_STYLE_PREFIX wording, judged from the paintings.
8. After the handoff is on main: delete the branch with `git push origin --delete spike/p3c-paint` and `git branch -D spike/p3c-paint`.

## What to read from the artifacts (for whoever fills in Results)
| Artifact file | Field | Answers |
|---|---|---|
| spike/results.json | compose_s, budget_share, compose_s_per_90s | method against RENDER_BUDGET_S; a share above 1.0 does not fit |
| spike/results.json | sync_ok, video_s, voice_s, shots | picture spans stay on the voice (video within 2 frames of the voice) |
| spike/results.json | mp4_mb | size against MAX_FILE_BYTES |
| spike/`<tag>`_transition_strip.png | 8 frames at 0.25 s across the first picture change | transition look |
| spike/`<tag>`_push_strip30.png | 8 consecutive full-res frames, top left quarter, mid push_in | stepping: even small moves pass, uneven jumps fail |
| spike/`<tag>`_shots.png | one frame per painting | fit and style consistency |
| spike/`<tag>`_scene`<n>`_`<kind>`_settled.png and `_midfill.png` | full-resolution overlay frames | overlay look; whether the ring arc stays centred on (540, 680) while it grows |
| spike/results.json | timed_out_after_s | the method passed 1500 s, so it does not fit the budget |
| paint/flux.json | images[].probe, image_bytes, magic, seconds, envelope_keys | format (JPEG is `ffd8ff..`), px, bytes, seconds per call |
| paint/flux.json | auth_failure | status and body of a bad token |
| paint/flux.json | seed_test | the seed is honoured if 42 and 42 give the same sha256_16 and 7 gives a different one. A 400 means it is refused |
| paint/text_sheet.png | 20 images, numbered left to right and top to bottom | text rate: count the images with any letters (also check the 14 story stills) |
| quota/quota.json | ok_calls, refusals[].status, .body, .headers | the real daily-limit response, which is the second of two refusals in a row; compare it with flux_cf's guess (code 4006 or "daily free allocation") |

If the quota refusal does not match the flux_cf contract (`tests/visuals/test_flux_cf.py`), raise a contract change before p3c-flux-client is built.

## For M1: sample-65s image prompts (used in this spike, p3c-validate-images copies them)
Style prefix FLUX_STYLE_PREFIX, added in front of each prompt. Scene numbers are 1-based.

| Scene | camera | image prompt | overlay |
|---|---|---|---|
| 1 | push_in | A lone research ship on a dark southern Pacific swell at dusk, a thin cable trailing from its stern into the water, low storm clouds on the horizon, faint amber deck lights reflected on the waves | none |
| 2 | push_in | Deep underwater in the open Pacific, a hydrophone hanging on a long cable in blue darkness, faint rings of sound rippling outward through the water, tiny particles drifting in a shaft of light | counter, "kilometres apart", 3219 |
| 3 | still | A vast shadowy shape of an unknown sea creature far below the surface, a whale silhouette and the faint outline of a submarine in the murky deep, pale shafts of light from above | none |
| 4 | (keeps scene 3's painting) | none | none |
| 5 | pan_left | A small ship sailing south through icy grey water toward distant Antarctic ice cliffs, floating chunks of ice, a pale low sun behind thin clouds | none |
| 6 | push_in | A giant iceberg cracking and breaking away from an Antarctic glacier wall, huge slabs of ice falling into dark churning sea, spray and mist, cold blue light | none |
| 7 | pan_right | The endless dark ocean at night seen from just above the waves, moonlight glinting on the swell, a lone iceberg on the far horizon under a sky full of stars | ring, "still unexplored", 95% |

Six paintings for seven scenes. Scene 4 has no image, which exercises the "keep the previous painting" rule. The committed files are `paint/stills/s65/<scene>.jpg`.

## For M1: paint-demo draft (p3c-contracts-script copies it)
Source `sources/sailing-stones.yaml`. 157 words, about 65 s at the current rate (sample-65s: 167 words in 69.6 s). The syllable rate of the new voice may move it. The six prompts are scenes 1, 2, 3, 5, 6 and 7 of `spike/s90.json`, word for word, so the spike's paintings `paint/stills/s90/<n>.jpg` can be committed for them.

- hook: "In Death Valley, rocks move across the desert on their own."
- scene 1, facts [101], push_in, image = s90 scene 1: "Racetrack Playa is a dry lakebed in Death Valley National Park, California. Heavy rocks leave long tracks across its cracked floor."
- scene 2, facts [102], pan_right, image = s90 scene 2: "The tracks are often up to one hundred meters long. Something was pushing these rocks. But what?"
- scene 3, facts [103, 104], still, image = s90 scene 3: "The explanations ranged from the supernatural to the complex. Most geologists suspected strong winds, pushing the rocks across wet mud."
- scene 4, facts [105, 107], push_in, image = s90 scene 5: "Then a team led by Norris tracked the rocks with GPS and time-lapse cameras. In winter, thin panels of ice, a few millimeters thick, formed on a shallow pond."
- scene 5, facts [106], push_in, image = s90 scene 6, overlay counter "rocks moving at once" 60: "On the twentieth of December, 2013, the team recorded more than 60 rocks moving at once."
- scene 6, facts [108, 109], pan_left, image = s90 scene 7, overlay counter "meters, the longest trail" 224: "The drifting ice shoved them at up to five meters per minute. Some traveled as far as 224 meters. It was ice shove."
- loop_line: "Ice, a little water and a gentle wind. Because in Death Valley, rocks move across the desert on their own."

**Finding for p3c-contracts-script: the YAML's "one counter, one ring, one timer" cannot all be backed by a fact.** I grepped the 15 seeded sources:
- The only percentage is bloop's "About 95 percent". That ring belongs to sample-65s (scene 7 above).
- No source states a duration in seconds. The nearest is sailing stones' "5 meters per minute", which is a rate.

A timer of 60 would pass the literal exact check only by accident, through "more than 60 rocks" in fact 106. I did not invent a value. Options:
- (a) The ring is covered by sample-65s and paint-demo carries two counters, as drafted. The timer gets a unit-test fixture only.
- (b) The owner adds a source with a duration in seconds.

I recommend (a). The 90 s spike narration does show a timer and a ring, for the look only. It is never published.

Also for the exact check, the value format differs from the fact text: the counter "3219" against the fact's "3,219", and the ring "95%" against "95 percent". The contract must say how values are matched, digits with or without separators and "%" against "percent". Otherwise both sample-65s overlays get flagged and dropped by batch.

## Proposed constants for p3c-contracts-render
These are the spike's values. Each row is confirmed or changed from `results.json` and G2 before p3c-contracts-render locks it.

| Constant | Proposed | Source |
|---|---|---|
| Ken Burns method | K1 if `s90_k1x4` (or 2x) has an even push_strip30 and budget_share well under 1. Else K2 | results.json and strips; owner G2 |
| KB_UPSCALE | 4 (2 if 4 is over about half the budget; 6 only if 4 visibly steps) | compose_s of k1x2, k1x4, k1x6 |
| PAINT_PUSH_ZOOM | 1.15 at the end of a shot (replaces PUSH_IN_SCALE 1.08 for paintings; the sets keep theirs) | spike value, G2 |
| PAINT_STILL_ZOOM | 1.03 | spike value, G2 |
| PAINT_PAN_ZOOM | 1.15, panning across the crop margin | spike value, G2 |
| TRANSITION_S | 0.5 (15 frames), centred on the first word of the new picture's scene | spike value; the YAML range is 0.4 to 0.8 |
| TRANSITION | "zoomin" xfade (T1) or zoom through cut (T2) with ZOOM_CUT_BOOST 0.6 | G2 |
| SHOT_MIN_S | 2 × TRANSITION_S + a margin, for example 1.5. A shorter picture span keeps the previous painting (router rule) | asserted in the spike; a short scene with its own image breaks the xfade |
| IMAGE_FIT | "crop" (F1) or "blur" (F2); for F2, BLUR_FILL_SIGMA 10 at 270x480 and BLUR_FILL_BRIGHTNESS -0.08 | G2 |
| OVERLAY_NUM_POS, OVERLAY_LABEL_POS | (540, 700), (540, 840) | spike layout, clear of the caption band (CAPTION_BAND_TOP_PX 1048) |
| OVERLAY_NUM_FONT_SIZE, OVERLAY_LABEL_FONT_SIZE | 170, 58 | spike layout |
| OVERLAY_OUTLINE_PX, OVERLAY_SHADOW_PX | number 7 and 5, label 4 and 3; outline colour 141414, shadow black at alpha 90 | spike layout |
| RING_CENTRE, RING_RADIUS_PX, RING_WIDTH_PX | (540, 680), 190, 30 | spike layout (ring top at y 490, above SAFE_TOP_PX 288) |
| RING_NUM_FONT_SIZE, RING_LABEL_Y | 110, 935 | spike layout |
| RING_RGB, RING_TRACK_ALPHA | "E3A332" (the existing CARD_ACCENT_RGB), "B0" | spike layout |
| OVERLAY_DELAY_S, OVERLAY_FADE_IN_S, OVERLAY_FADE_OUT_S | 0.3, 0.25, 0.3 | spike layout |
| COUNTER_STEPS, COUNTER_STEP_S | kept at 30 and 0.1; the timer and ring step the same way (the timer is accelerated, not real time) | existing constants |
| RENDER_BUDGET_S | kept at 300; a heavy test times the compose call of the 90 s case | existing |

## Decisions made
- One FFmpeg call per method. The stills go in as single frames. Fit and upscale run once in the graph, then zoompan emits the shot's frames (K1), or `loop` repeats the fitted frame for `perspective` (K2). No upscaled intermediate files: they would be hundreds of MB, and their encode time would distort the budget figure.
- The paint, render and quota jobs are split, so a render bug cannot burn the day's quota. Quota runs only after a green render.
- A push trigger on the spike branch, because workflow_dispatch needs the file on main.
- The voice stays af_heart. G1 picks the new voice separately (p3c-voice-samples), and the compose time does not depend on it.
- The timer counts up in COUNTER_STEPS steps, not in real time, because a 60 s value would outlast an 8 s scene.

## Tried and abandoned
- Writing the 4x and 6x upscaled stills to PNG once and feeding them to zoompan: dropped before running, for the size and timing reasons above.
- A scene-detection pass to measure cut times: frame arithmetic plus the ffprobe duration check covers sync more cheaply.

## Known risks
- **Nothing ran locally**, because no FFmpeg is installed (by rule). The graphs are checked only by `--dry`. A filter option error shows up on the first run, so expect perhaps one fix round on the branch, on top of the "Re-run failed jobs" path.
- K1 at 6x keeps 6480x11520 frames in memory per shot and builds a scaler per output frame. It may take several hundred seconds. The 1500 s call timeout lets it be measured rather than killed.
- `perspective` may run slowly at 1080x1920 cubic. If so, K2 loses on budget.
- The text rate is counted by eye from `text_sheet.png`. Nothing automates that.
- The quota loop spends the whole UTC day's allowance, on purpose, as the task asks.
- The ring is a `\p1` drawing in absolute coordinates under `\an7\pos(0,0)`. Its bounding box grows every step, so check the mid-fill frame to see that the arc stays on the ring's centre and does not drift (lessons.md, "\org is not a scale pivot").

## Next step
Steps 1 and 2 are done: the run, the downloads, G2 in part, and Results. The rest is in `.harness/handoffs/p3c-wave1b-plan.md`: wave 1b (p3c-motion-spike, p3c-i2v-spike) runs next to wave 2 (p3c-flux-client, p3c-contracts-script). p3c-contracts-script takes the paint-demo draft, the sample-65s prompts and the overlay value-format finding above.

## Docs
- Applied: none. The spike branch is never merged.
- Owed after the run, on `docs/p3c-render-spike`:
  - this handoff with Results;
  - the orchestrator State (G2 outcome);
  - PRD.md section 7 rows for the G2 decisions (method, fit, transition, overlay look, style prefix);
  - if the quota body differs, a CONTRACT_CHANGE note for `tests/visuals/test_flux_cf.py`.
- PLAN.md section 3 (fit wording) changes if the owner picks F1 (already flagged in p3c-plan.md).
- lessons.md: none.

## Evidence
- `python -m spike.paint spike/out/stills spike/out --dry`: all 8 methods built. The frame and length asserts held, and the control-character, safe-zone and caption-band asserts held for both stories' scenes.ass (124 overlay events for s90).
- `ruff check spike/`: clean, after `ruff format spike/`.
- `python -m spike.flux quota <dir>` without secrets: it skips itself, as intended.
- Word counts: s90 216 words (about 90 s at 144 wpm), s65 167 words. Prompts are at most 195 characters, under IMAGE_PROMPT_MAX_CHARS 300.
- Sources grepped for percentages and durations (the paint-demo finding).
- Not run: FFmpeg, Kokoro, alignment and the Cloudflare calls (runner only). actionlint was not run locally.
