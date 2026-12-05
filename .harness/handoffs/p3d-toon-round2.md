# Handoff: p3d-toon-round2 (Architect)

## Goal
Round 2 of the throwaway toon spike, per `.harness/handoffs/p3d-toon-round2-plan.md`: Flux line-art sprites animated by code, cued on spoken words, camera beats, a globe locator, theory visuals, review fixes 5 to 8, the sync fix and frame fill. Task: `.harness/tasks/phase3d/02_toon_round2.yaml`.

## Status
partial: awaiting push A2, not before Sunday 2026-12-06 UTC. Push A ran (CI run 47534301097, 2026-12-05); round 2b (keying, prompts, cue sync) is committed on local branch `spike/p3d-toon-r2b`, not pushed. Owner items 1 to 3 of the second feedback message (trail, fallbacks, ice layer) are NOT built yet: see "Round 2b" below. Do not freeze and do not write the sample-65s spec yet.

Preconditions for push A2: a UTC day that is not Wednesday or Saturday, 2026-12-06 or later, with no other Flux-spending spike that day.

Push command (fast-forward; `origin/spike/p3d-toon` is an ancestor of this branch): `git push origin spike/p3d-toon-r2b:spike/p3d-toon`

## Round 2b (after push A)

Push A results: render works (sync gap 0.008 s; budget share P 0.284, Ph 0.183) but only ice of 6 sprites was real.
- rock: Flux HTTP 400 "Input prompt contains NSFW content" (false positive).
- ridge (residue 0.0213) and camera (0.0708): Flux drew lime and mid greens, not the fixed key green.
- creature: drawn on a pale lime card inside a white frame with a soft vignette (opaque share 1.0).
- ufo: a green card inside a white rounded frame (border opaque 73,665 px).

What changed:
- `sprites.key` keys on a sampled background, not one fixed green. `background()` grows from the image edge (seeded only by edge pixels near the edge's median colour) across neighbour steps of at most STEP_MAX 24, first through white or grey pixels (a frame), then through coloured pixels only, never through ink (luma under LINE_LUMA). Growth runs along whole row and column runs with cumsum labels, so it converges in a few passes: 0.3 s on a 1024 px sprite, numpy only. K is the median colour where the grown region meets the subject; if K is grey or white, a coloured band 3 to 8 px inside it (a card in a frame) becomes K. A coloured K is also keyed everywhere by each pixel's share of K's chroma (T_CLEAR 0.6, T_SOLID 0.3), which clears enclosed pockets and soft edges and drives a generic despill (subtract that share of K's chroma). The 1 px erode and the D1 posterise are unchanged.
- Key checks: residue is now the opaque share holding over RESIDUE_T 0.2 of K's chroma (was green > 25). Retuned because JPEG chroma smear puts a fixed chroma on line pixels, a larger share of the paler keys Flux drew; at 0.15 ridge, ice and creature failed while clean (1.0 to 1.4%), at 0.2 they read 0.35 to 0.81%. New check `rim_ink` at least RIM_INK_MIN 0.3 (ink share of the opaque outer 2 px): line art is outlined, so a card left unkeyed (rim 0.0) fails instead of passing as a white rectangle. A white card on green is not keyed; it fails this check.
- The pale orange waterline tint on sprites below the water line is removed (owner: it read as half-sunk). `sprites.draw` lost its `tint_row` argument and UNDERWATER_MIX is gone; the water surface line is still drawn.
- `spike/toon/key_check.py`: assert-based local check on synthetic lime, mid green, white-framed green card, white-to-lime vignette card, white background, white card on green (must fail) and the blob cut by the edge (must fail); IoU over 0.95 against the reference key. Given JPEG paths it keys them (Pillow decode, local only) and writes `out/key_<name>.png`.
- Prompts: STYLE_PREFIX now asks for one subject alone on a flat solid bright green background filling the image edge to edge, "No border, no card, no vignette, no ground shadow" (the old "whole subject in frame with margin" was dropped: "frame" may have primed the frames). Rock: "a single heavy rounded desert boulder, side view" became "a large weathered desert rock, side view" (removed: single, heavy, rounded, boulder; added: large, weathered, rock). Which word tripped the NSFW filter is unknown.
- Cue sync (owner report on Ph.mp4, scene 1). Cause: not the cue resolution. Beat cues resolved to their exact word starts (rocks 1.68 on the hook word, Racetrack 4.52, Heavy 9.96, tracks 11.08) and the globe opened on "California" at 9.14. But (a) the globe lights its state STATE_AT 1.6 s after it opens, so California lit at 10.74, on "tracks"; and (b) the globe span 9.14 to 12.54 covered the Heavy and tracks beats, so `shots_for` silently dropped their cuts and resumed the last one at 12.54 ("cracked floor"), while the sprite layer is hidden under the globe. Fix: the globe opens `highlight_at` (STATE_AT for a state, else COUNTRY_AT) before the locate cue, so the place lights on its word. New dry and real check `check_cues`: every beat gets its own non-globe cut within one frame of its cue word, and the globe lights its place within one frame of the locate cue; a beat under the globe is an error, never a shift. A cue not spoken after the previous beat's cue was already an error; its message now says beats go in spoken order. The check failed on the old spec ("beat 'Heavy' at 9.66s gets no shot of its own"); scene 1's Heavy beat was removed from the spec (its cue sits under the globe). results.json `cues` now also lists `locate:<cue>` with its time.
- paint-demo after the fix, push A's word times. Each beat time is its word's aligned start by construction (`timings[i].start`); the new check guards that each one gets its cut. Only scene 1 has a globe.
  - Scene 1: rocks 1.68 (hook word), Racetrack 4.52, tracks 11.08. Globe opens 7.54, California lights 9.14 (= word 9.14), globe closes 10.94, so tracks clears it by only 0.14 s.
  - Scene 2: tracks 13.80, hundred 15.00, Something 18.50, what 20.72.
  - Scene 3: explanations 21.26, supernatural 22.94, complex 24.06, winds 27.64.
  - Scene 4: tracked 32.84, winter 37.08, millimeters 39.44, pond 41.86, broke 42.48.
  - Scene 5: recorded 47.38, 60 48.36, moving 49.22.
  - Scene 6: drifting 50.98, shoved 51.68, 224 55.88, shove 58.42.

Not built yet (owner feedback 2026-12-05, second message; next session):
1. Trail: in "Up to 100 m" the track is a stub under the rock. It must trail behind the rock along the ground, opposite the motion, grow as it slides, and read at phone size.
2. Fallbacks, decided: drop a member whose sprite fails, and any beat on it, with a results.json flag, instead of drawing a glyph. The creature and camera fallbacks (grey blob with THEORY, black box) were unreadable, and a missing member reads better than a wrong shape. A scene left with no member fails the check. The keying fix should bring the real sprites back anyway. The glyphs stay only for the dry run's synthetic sprites.
3. Ice (owner's idea, adopted): a thin whitish translucent ice layer over the playa ground with the rocks frozen into it; on the wind cue it cracks into panels that push the rocks, trails forming behind. Keep it a generic primitive (a ground kind plus a motion), no paint-demo-only code, since sample-65s renders with no code change after the freeze. If the ice sprite leaves the cast, its push A2 paint call (1 of 6) is wasted; push A2 before or after this is the owner's call.

## What changed (and why)
- `.github/workflows/spike_toon.yml` has two jobs:
  - `paint` is the only job with a secret: `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, in the paint step's env only. It has `contents: read` and `persist-credentials: false`, and its actions are pinned. It restores `out/sprites` with `actions/cache` (key `toon-sprites-<hashFiles spike/toon/*.spec.json>-<run_id>`, restore prefix `toon-sprites-`, so every run saves), runs `python -m spike.toon.paint_sprites out/sprites` and uploads the folder as `toon-sprites`. No pip install. It decodes nothing.
  - `render` has no secret. It downloads `toon-sprites`, runs the dry checks, then `python -m spike.toon.render out/spike-toon --sprites <dir>`, and uploads the mp4s, PNGs, results.json, `keyed/` and the logs.
- `spike/toon/paint_sprites.py` imports only the stdlib, `pipeline.constants` and `flux_cf`:
  - It owns `STYLE_PREFIX` and `sprite_name()` (sha256 of the prompt as sent), which the renderer imports, so the two sides cannot drift.
  - It paints every cast prompt of every `*.spec.json` that has no sprite yet, at most 16 calls. It stops on `FluxQuotaError` and flags any other `FluxError`.
  - It always writes `paint.json` (calls, neurons at 57.6 a call, painted, cached, flags, quota stop) and exits 0.
- `spike/toon/sprites.py`:
  - Keying in numpy on the RGB that FFmpeg decodes: green chroma distance to alpha, a despilled luma, a 1 px alpha erode, then posterise to the D1 line and fill.
  - Key checks: the border ring has no opaque pixel, the opaque share is 3% to 75%, and the green residue is under 1%.
  - A failed or missing sprite falls back to the round 1 glyph, picked by cast id (rock, ice, ship, person, cloud, camera, else blob) and keyed by the same code.
  - A `Sprite` caches mip chains per variant: plain, accent, ghost, and the crack stages (main and piece).
  - `draw()` samples bilinear from the right mip level. It has a separable fast path when there is no rotation, and tints pixels below the waterline.
  - The crack is a jagged near-vertical line at about 62% of the width, seeded from the cast id.
- `spike/toon/spec.schema.json` (v2):
  - Script level: `cast` (at most 8: id, prompt).
  - Scene level: `members` (at most 4: id, place, count, accent) and `beats` (at most 6: cue, camera, subject, motion, frame), an optional `locate` (place, cue), and `counter_cue`.
  - Kept from round 1: ground, particles, the counter and the grid. `shot` and `top` are gone.
- `spike/toon/render.py` (rewritten):
  - Cues are matched against `narration_words()` with one normaliser (lower case, punctuation stripped). Scene 1 also takes hook words and the last scene also takes loop words. A beat's cue is the first occurrence after the previous beat's word. The counter and locate cues are the first occurrence in the scene.
  - Members are laid out by place (sky, horizon, ground, in_water, on_water). Draw order follows place, and the water surface line is drawn between in_water and on_water (item 5). Rigid motions cover all 12 enum values. `crack` grows the crack line over 0.8 s, then the piece tilts and drops below the waterline with accent splash particles and a small camera shake (item 8).
  - Theory beats draw the subject in ghost grey at 60% alpha with a fixed "THEORY" tag (Montserrat, the only font). The subject is removed at the next fact beat. A theory beat in the last scene fails the check (item 4).
  - Shots cut at the scene start, at each beat and at the globe. A gap over SHOT_MAX_S 3.5 s gets automatic camera beats: detail, pull_out and follow in turn on a moving subject, or wide and detail when nothing moves (item 6).
  - Camera: detail is 2.4x on the subject's top third. pull_out eases from that to wide and advances only while a subject moves. follow is 1.6x with damping (tau 0.35 s). The camera is clamped so the art zone is never left empty.
  - Globe: on its cue, it covers the art zone for 3.4 s. It spins to the place in 1.2 s, fills the country and then the state in the accent, then zooms in. A beat that falls under the globe takes over when it ends.
  - One FFmpeg call: the background (bounded with `d=`), then under.ass, then the sprite layer (straight-alpha RGBA on stdin, art zone y 450 to 1920 only, default `overlay`; the numpy layer is premultiplied and only its soft-edge pixels are converted back), then over.ass, then the dark captions. The audio uses `build_measure_args` and `parse_loudnorm_json`. Output is `-frames:v round(voice_s x FPS)` (sync fix). Sync is judged by the production rule: container against voice within DURATION_MATCH_TOLERANCE_S.
  - Dark captions sit on an off-white box: BorderStyle 3 with the outline colour set to the background and padding 12 (owner answer 5).
  - Counters sit at the top left of the art zone and start on their cue.
- `spike/toon/globe.py`: orthographic projection in numpy, with points behind the limb clamped to it. The lookup is case-insensitive over states, then countries, then marine areas.
- `spike/toon/geo/world.json` (444,324 bytes) is built by `spike/toon/geo_build.py` from Natural Earth v5.1.2: countries at 1:110m, admin-1 at 1:50m and marine polygons at 1:110m. `geo/SOURCE.txt` records the URLs, tag, commit, sha256s and the public-domain terms.
- `spike/toon/preview.py`: renders local frames with the real sprite layer between the under and over drawings. `--keyed DIR` takes CI-keyed `.npy` sprites.
- `spike/toon/paint-demo.spec.json` (v2): 6 cast members (rock, ridge, ice, ufo, creature, camera), 6 scenes and 26 beats. Scene 1 locates California. Scene 3 is theory: the UFO on "supernatural", the creature on "complex", the ghost rock on "winds". Scene 4 has the ice on water, the rocks in water and the crack on "broke".
- Removed: `spike/toon/freeze.sha` (round 1) and the v1 `sample-65s.spec.json`.

## Decisions made
- **Round 2b: the style prefix changed** (6 repaints, 345.6 neurons) instead of the 1-call option (old prefix, only the rock reworded), because the caller asked for it and push B's cast inherits it. "frame" was dropped from the prefix, since it may have primed the frames.
- **Round 2b: `rim_ink` instead of a bounding-box fill check.** A box-fill limit failed a real outlined box subject (the camera glyph fills 100% of its box); an unkeyed card has no ink on its rim.
- **Round 2b: a beat under the globe is an error.** The spec moves the beat; the renderer never shifts it.
- **No freeze file means "not frozen yet".** That case is reported and is not a failure. A `freeze.sha` that is present must show an empty diff. `VIDEOS` already lists B, which is skipped while its spec is missing. Push B then needs no `.py` change, and the paint job picks up the sample-65s cast by itself.
- **Keying in numpy, not FFmpeg's colorkey and despill.** The plan named FFmpeg. The numpy version does the same job and runs locally on synthetic sprites. FFmpeg only decodes, and only in the render job.
- **Push A renders both P (full-size sprite layer) and Ph (half size, scaled up by FFmpeg) on one voice.** The cost gate cannot be judged locally (see Known risks). This gives the cost and the look of both in one Flux-free render, so the fallback choice needs no extra push.
- **Trails** are drawn for any member on the `ground` place while it slides (no schema field). Slides are horizontal, with a per-instance speed, and they stop at the frame margins.
- **A grid scene has exactly one member**, its cell icon. Its fill starts on `counter_cue`.
- **The camera-only rule is enforced two ways.** A spec beat with pull_out or follow on a subject that is not moving fails the check. The frame check fails any camera move when nothing has moved in the last 0.5 s. Spread rings count as motion.
- **The camera has no rotation**, only zoom and pan. The plan allowed a small rotation; it was left out because nothing needed it.

## Tried and abandoned
- Round 2b, a single-phase grow through any non-ink pixel: it walked into ink along shallow anti-aliased edges (small steps one at a time) and, through the white frame and pale card, into the creature's white fur. Fixed by blocking ink and growing white first, then coloured pixels only.
- Round 2b, sampling K only where the grown region meets the subject: with a hard white frame around a green card the growth stops at the frame, so K came out white. Fixed by taking a coloured band just inside a white K.
- Round 2b, RESIDUE_T 0.15 and a `box_fill` at most 0.92: see Decisions and What changed.
- 2D fancy-index bilinear for every draw ran at 130 ms a frame locally. Replaced by float32 maths, pre-padded mips and a separable path (no rotation): 57 ms.
- Admin-1 points kept at 0.1 degree gave 764 KB. A 0.3-degree minimum step for states gives 444 KB.
- Premultiplied RGBA with `overlay=alpha=premultiplied` on a yuv main stream: dropped before any run. A clear premultiplied pixel may convert to video black (Y 16) and leave a seam at y 450. Straight alpha is the common path. Evidence records `bg_step` (the median colour below y 450 minus the one above) to confirm.
- A full-frame unpremultiply cost 59 ms a frame. Converting only the soft-edge pixels costs 26 ms.

## Known risks
- **Round 2b keyer:** tuned on five push A JPEGs and synthetic cases. The ridge's rim ink is 0.50 against a floor of 0.3. A subject drawn straight onto a white background with gaps in its outline can lose white fill. A white card inside a green key is not stripped; it fails `rim_ink`. Local decoding is Pillow, CI's is FFmpeg.
- **Round 2b globe margin:** scene 1's tracks beat is 0.14 s after the globe closes on push A's timings. A slower voice could put it under the globe, and the check would then fail the render rather than shift it.
- **Cost.** Local dry timing of the sprite layer, including the straight-alpha conversion, after the fill tuning made the sprites bigger:
  - P: 78.6 ms a frame. At 2,233 frames that is about 175 s of Python, about 0.58 of RENDER_BUDGET_S at 70 s of voice, so P will likely fail the gate.
  - Ph: 17.1 ms a frame, about 38 s, well inside the gate.
  - Coverage: 71.5 ms a frame.
  - FFmpeg runs in parallel in its own process; CI runner speed is unknown.
  - Expect Ph to be the choice unless its look is too soft. The next lever is nearest sampling.
- **Never run locally:** the FFmpeg decode, the RGBA pipe, `overlay alpha=premultiplied`, libass rendering of the globe and of the off-white caption box (BorderStyle 3), and the real Flux sprites. Push A is the first true look. Evidence records `edge_black_share` per settled frame (lessons 2026-12-03).
- **Fill (item 1) is tuned before push A.** The horizon moved up to y 740, the waterline to 780, the ground band to 880 to 1150 and the sky baseline to 700, and groups of 2 to 4 use 0.95 of their cell. In the preview the ground now starts at y 740. Scenes with no sky member still leave about y 450 to 700 to the particles. Recorded in `evidence[].fill` (`spans_500_1400`), not enforced. Tune again on the real sprites.
- **The UFO's beam** is whatever Flux draws. The theory ghosting tints it grey.
- **Event counts:** under.ass 1,493 events (5.5 MB) and over.ass 2,470 events (23 MB, mostly globe and particles per frame).
- **`tests/workflow_rules.directory_problems()`** (locked) now reports two problems: `spike_toon.yml paint: secret reference 'secrets.CLOUDFLARE_API_TOKEN' / 'secrets.CLOUDFLARE_ACCOUNT_ID' is not allowlisted`. This is the plan's accepted P1-1 case: the branch is never merged and ci.yml does not run on it. The locked file is not touched.
- actionlint is not installed locally, so the workflow is unchecked by it.

## Next step
0. Round 2b next session: build owner items 1 to 3 under "Round 2b" (trail, fallback drop, ice layer) and dry-check. Push A2 (`git push origin spike/p3d-toon-r2b:spike/p3d-toon`, 2026-12-06 UTC or later) can go before or after them; that is the owner's call. Pushing now tests the keyer on fresh art, and later render-only pushes cost 0 calls. Pushing after avoids a wasted ice call if the ice layer replaces the ice sprite. Push A2 Flux: the STYLE_PREFIX change renames every sprite, so all 6 are repainted: 6 calls, 345.6 neurons (well under the free 10,000 a day). Keeping the old prefix and changing only the rock prompt would be 1 call and reuse the five push A sprites, which the new keyer now passes; the prefix change was asked for and protects push B's cast. A re-push with unchanged prompts makes 0 calls.
1. (Done for push A.) CSO note in `docs/threat-model.md`, push A.
2. (Done.) Push A: 6 calls, 345.6 neurons.
3. After push A2:
   - download `toon-sprites` and `spike-toon`, and read results.json (paint, sprites real and fallback, compose_s, sync, fill, edges);
   - view the strips;
   - tune locally with `python -m spike.toon.preview paint-demo.spec.json out/pv.png --keyed <artifact>/keyed T...`;
   - choose the layer divisor;
   - commit with "freeze" and write `freeze.sha`.
4. Write the sample-65s spec and cast with no `.py` change (push B).

## Docs
- Owed at close-out (lessons.md is outside paths_allowed): the globe lights its place 1.6 s after it opens, and `shots_for` silently dropped beat cuts that fell under the globe, so the animation lagged the narration with no failing check. Rule: an event is timed by its visible moment, and a cue that cannot be shown on its word is an error, never a shift.
- Owed before push A: the CSO note in `docs/threat-model.md`.
- Owed at close-out and on a go: as in the plan handoff, plus a licences entry for Natural Earth (`geo/SOURCE.txt` holds the terms).

## Evidence
Round 2b:
- `python -m spike.toon.key_check <the five push A JPEGs>`: every synthetic case as expected (IoU 0.981 to 0.999; white card on green and blob cut by the edge fail). Real JPEGs, Pillow decode (CI decodes with FFmpeg, a few levels apart), all five now pass:
  - ridge: key 99E566, opaque 0.0524, residue 0.0047, border 0.
  - camera: key 9FE66B, opaque 0.0806, residue 0.0035, border 0.
  - ice: key 59A95B, opaque 0.055, residue 0.0047, border 0; cropped opaque share 0.457 vs 0.459 for CI's push A key (no regression).
  - creature: key DFF1B8 (the lime card inside the white frame), opaque 0.3175, residue 0.0081, border 0; fur stays white.
  - ufo: key 74D26C (the green card inside the white frame), opaque 0.0987, residue 0.0002, border 0.
  - rim_ink: ridge 0.50, camera 0.96, ice 1.0, creature 0.83, ufo 0.78; synthetic outlined box 1.0 (passes), white card on green 0.0 (fails).
  - Viewed as `out/key_*.png`: clean line art, no card or frame left.
- Dry run before the spec fix: P and Ph failed `scene 1: beat 'Heavy' at 9.66s gets no shot of its own (under the globe?)`.
- `python -m spike.toon.render out/dry-r2b --dry` after the fix: exit 0. P and Ph pass every check (1,492 under, 2,470 over events); coverage 12 scenes, 5,069 events, 24 synthetic sprites keyed, 8 forced fallbacks (unchanged), sprite layer 63.1 ms a frame (rerun after the tint removal and rim_ink). Scene 1 cues (fake timings): rocks 1.26, Racetrack 4.62, locate California 9.24, tracks 11.34.
- `ruff format` and `ruff check spike/toon`: clean.
- No FFmpeg, no torch, no Flux calls locally.

Round 2 (before push A):
- `python -m spike.toon.render out/spike-toon-dry --dry`: exit 0.
  - Freeze: not frozen, ok.
  - Coverage: 12 scenes, 5,046 events, 24 synthetic sprites keyed and 8 forced fallbacks.
  - P and Ph pass every check: 1,492 under events (5.84 MB) and 2,470 over events (22.96 MB), longest shot 3.4 s, spec 4,041 characters (cast plus scenes, compact). Shots per scene: 6, 6, 5, 7, 4, 9.
  - B is skipped (no spec yet).
- `python -m spike.toon.preview paint-demo.spec.json out/pv1.png 2.0 5.5 10.6 12.9 26.0 39.0 45.6 52.5` and `out/pv2.png` after the fill tuning (fallback glyphs), viewed:
  - the rocks slide with accent trails;
  - the detail zoom works;
  - the globe fills the USA with California;
  - the ghost UFO shows;
  - in-water rocks are tinted below the surface line, with ice on top;
  - the ice piece tilts and drops with a splash;
  - the 60 rocks have trails.
- `ruff check spike/toon`: clean, after `ruff format`.
- `env -u CLOUDFLARE_API_TOKEN -u CLOUDFLARE_ACCOUNT_ID python -m spike.toon.paint_sprites out/sprites-test`: exit 0. `paint.json` was written with 6 flags. `calls` counts attempts, so it read 6 even though none reached Cloudflare. Importing the paint module loads neither numpy nor pydantic.
- Natural Earth terms were read from naturalearthdata.com on 2026-12-05 and quoted in `geo/SOURCE.txt`. Two prompts were reworded against border cropping before any paint: the UFO with a short cone just under it, and the ridge with clear space on both sides.
- `git merge-base --is-ancestor origin/spike/p3d-toon HEAD`: true.
- No FFmpeg and no torch were run locally. No Flux calls.
