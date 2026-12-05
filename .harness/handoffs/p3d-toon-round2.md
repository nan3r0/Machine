# Handoff: p3d-toon-round2 (Architect)

## Goal
Round 2 of the throwaway toon spike, per `.harness/handoffs/p3d-toon-round2-plan.md`: Flux line-art sprites animated by code, cued on spoken words, camera beats, a globe locator, theory visuals, review fixes 5 to 8, the sync fix and frame fill. Task: `.harness/tasks/phase3d/02_toon_round2.yaml`.

## Status
partial: awaiting push B. Push A2 ran (CI run 47543674706, 2026-12-05): 5 of 5 sprites real, sync ok, cues on time; the owner accepted P.mp4 except the creature. Round 2d is committed on local branch `spike/p3d-toon-r2d` (on top of `spike/p3d-toon-r2c`), not pushed: the creature is dropped from paint-demo, the code is frozen (`freeze.sha` 8816c013dc0460f3e623e46714b9bf3efe8e7385) and the sample-65s spec is written with no `.py` change.

Push command (fast-forward; `origin/spike/p3d-toon` is an ancestor of this branch): `git push origin spike/p3d-toon-r2d:spike/p3d-toon`

Allowed UTC day: Sunday 2026-12-06 or later, never a Wednesday or Saturday (weekly-scripts paints then), and no other Flux spend that UTC day.

Push B Flux: 8 calls, 460.8 neurons expected (the sample-65s cast; paint-demo's 4 remaining sprites are restored from push A2's cache by the `toon-sprites-` prefix). If that cache is gone (GitHub evicts after 7 days unused), the paint-demo 4 repaint too: 12 calls, 691.2 neurons, still under the 16-call cap. Counted with `paint_sprites`, the secrets unset and an empty folder: `calls 12, neurons 691.2`.

## Round 2d (owner decision after push A2, built 2026-12-05)
- paint-demo: the creature ("huge mysterious shaggy unknown beast") left the cast, scene 3's members and its "complex" beat. The narration never names a beast, and its `slide` dragged a sand groove (lessons.md 2026-12-05). Scene 3 is now: explanations (rock, fact), supernatural (UFO, theory), winds (ghost rock, theory). Flash cuts and crops were left as they are; the owner accepted the video.
- Freeze: commit 8816c01 ("freeze" in its message) holds the spec change; `spike/toon/freeze.sha` records it (commit f83c2e3). No `spike/toon/*.py` changed after d90c840.
- `spike/toon/sample-65s.spec.json` (v2), 8 cast, 7 scenes, 20 beats, two globes (South Pacific Ocean on "southern", Antarctica on "Antarctica"). Theory beats (scene 3 only), each against a theory the narration names:
  - "military" (from "Secret military exercises"): submarine, drift;
  - "Whales": whale, drift, follow;
  - "squid" ("A giant squid"): squid, rise;
  - "creature" ("a sea creature unknown to science"): creature, appear.
  "Ship engines" has no picture: a scene takes at most 4 members.
- No `slide` or `shove` anywhere in sample-65s: nothing in it is pushed along the ground, so no trails (`trail_px` all 0).
- Cast: ship, hydrophone, submarine, whale, squid, creature, iceberg, wave (the grid icon for "95 percent of the ocean"). Scene 6 cracks the iceberg on "cracking". The last scene is the 10x10 grid, 95 filled on "95", no theory.
- Missing primitive: none needed. Not depicted for lack of room rather than a primitive: "Ship engines" and a glacier behind the iceberg (the cast cap 8 went to the grid icon).

## Round 2c (owner items 1 to 3, built 2026-12-05)
1. Trail. Cause of the stub: the track ran from the rock's start centre to its current centre at 40 px/s, about 130 to 245 px, while the rock's half width is about 250 px, so it sat under the sprite. Now:
   - every slide goes left to right, and a sliding member keeps the right SLIDE_ROOM 0.3 of its span free;
   - its speed is set per scene so its instance nearest the right edge reaches the frame edge (less EDGE_PX 30) at the scene's end: the trail is as long as the room allows and the subject never stops early (the old fixed speed plus clamp could stop it before a pull_out beat);
   - the trail is a tapered sand groove (TRAIL_RGB, line edges) from the start foot's back edge to under the foot now, so its visible length is the distance slid. Foot width is the sprite's widest opaque extent in its bottom 10% of rows (`Sprite.foot_w`);
   - a follow shot on a ground slider leads toward the trail by 0.25 of the subject's width;
   - results.json `trail_px` per scene (dry: 335, 346, 203, 335, 328, 338).
2. Fallbacks. In a real run a member whose sprite fails is dropped with its beats (`drop_members`). Cues are resolved on the full beat list first, so the kept beats keep their times; `check_cues` runs on the kept beats only. results.json: `dropped` (scene, member, cues) and a `"dropped"` mark on each dropped cue in `cues`. A scene left with no member fails: "no member left: every sprite failed". The dry run keeps the glyphs. Coverage drops one member (scene 6, its middle beat) and runs `check_cues` on scenes 3 to 12. `preview.py --drop ID` renders as if ID failed.
3. Ice. Ground `ice` is now flat playa under a translucent cool pale sheet (ICE_RGB C9DDE6 at ASS alpha 60, line edges, white glints); each ground instance gets a shallow ice lens over its foot ("frozen in"). New motion `shove` (ice ground, subject on the ground only; `check_scene` enforces it): on the scene's first shove the cracks grow over CRACK_GROW_S between the ground instances (and spaced out to the frame edges), then each panel moves with the instances in it, the moving panels ride over the still ones, and the trails form in the gap. The crack phase counts as motion for the camera check. paint-demo scenes 4 and 6 use it: scene 4 cracks on "broke", scene 6 on "drifting".
   - The ice sprite is no longer needed: it left the cast, so push A2 paints 5 sprites, not 6. Water, in_water, on_water and the sprite `crack` stay as primitives (coverage).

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

Built in round 2c (see above) (owner feedback 2026-12-05, second message):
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
- `spike/toon/paint-demo.spec.json` (v2): 6 cast members (rock, ridge, ice, ufo, creature, camera), 6 scenes and 26 beats. Scene 1 locates California. Scene 3 is theory: the UFO on "supernatural", the creature on "complex", the ghost rock on "winds" (round 2d dropped the creature: 4 cast after the ice also left in 2c). Scene 4 has the ice on water, the rocks in water and the crack on "broke".
- Removed: `spike/toon/freeze.sha` (round 1) and the v1 `sample-65s.spec.json`.

## Decisions made
- **Round 2b: the style prefix changed** (6 repaints, 345.6 neurons) instead of the 1-call option (old prefix, only the rock reworded), because the caller asked for it and push B's cast inherits it. "frame" was dropped from the prefix, since it may have primed the frames.
- **Round 2b: `rim_ink` instead of a bounding-box fill check.** A box-fill limit failed a real outlined box subject (the camera glyph fills 100% of its box); an unkeyed card has no ink on its rim.
- **Round 2b: a beat under the globe is an error.** The spec moves the beat; the renderer never shifts it.
- **No freeze file means "not frozen yet".** That case is reported and is not a failure. A `freeze.sha` that is present must show an empty diff. `VIDEOS` already lists B, which is skipped while its spec is missing. Push B then needs no `.py` change, and the paint job picks up the sample-65s cast by itself.
- **Keying in numpy, not FFmpeg's colorkey and despill.** The plan named FFmpeg. The numpy version does the same job and runs locally on synthetic sprites. FFmpeg only decodes, and only in the render job.
- **Push A renders both P (full-size sprite layer) and Ph (half size, scaled up by FFmpeg) on one voice.** The cost gate cannot be judged locally (see Known risks). This gives the cost and the look of both in one Flux-free render, so the fallback choice needs no extra push.
- **Trails** are drawn for any member on the `ground` place that slides or is shoved (no schema field). Round 2c: slides go left to right at one speed per member, set so it uses its room by the scene's end.
- **Round 2c: shove is a motion, ice a ground kind.** The crack is keyed to a beat, so it lands on a spoken word like every other event. A failed sprite drops its member rather than drawing a glyph (owner's decision).
- **A grid scene has exactly one member**, its cell icon. Its fill starts on `counter_cue`.
- **The camera-only rule is enforced two ways.** A spec beat with pull_out or follow on a subject that is not moving fails the check. The frame check fails any camera move when nothing has moved in the last 0.5 s. Spread rings count as motion.
- **The camera has no rotation**, only zoom and pan. The plan allowed a small rotation; it was left out because nothing needed it.

## Tried and abandoned
- Round 2d, sample-65s: all four scene 3 theories in the water (in_water): each got a quarter of the width and came out small; the submarine and whale moved to on_water, two per place. A locate cue on "Pacific" was dropped: its first occurrence is in the hook, so the globe could not open early enough to light on it; it is cued on "southern". Beats after each globe were removed where the words that follow fall inside its 2.15 s after the cue ("hydrophones", "Following", "South").
- Round 2c, a trail drawn as one solid dark band: at the rock's base it merged with the outline and read as a thick bottom edge. Now a sand fill with thin line edges.
- Round 2c, a pre-drawn trail behind each slider from the scene start: dropped before building, since the owner asked for a trail that grows as the subject slides.
- Round 2b, a single-phase grow through any non-ink pixel: it walked into ink along shallow anti-aliased edges (small steps one at a time) and, through the white frame and pale card, into the creature's white fur. Fixed by blocking ink and growing white first, then coloured pixels only.
- Round 2b, sampling K only where the grown region meets the subject: with a hard white frame around a green card the growth stops at the frame, so K came out white. Fixed by taking a coloured band just inside a white K.
- Round 2b, RESIDUE_T 0.15 and a `box_fill` at most 0.92: see Decisions and What changed.
- 2D fancy-index bilinear for every draw ran at 130 ms a frame locally. Replaced by float32 maths, pre-padded mips and a separable path (no rotation): 57 ms.
- Admin-1 points kept at 0.1 degree gave 764 KB. A 0.3-degree minimum step for states gives 444 KB.
- Premultiplied RGBA with `overlay=alpha=premultiplied` on a yuv main stream: dropped before any run. A clear premultiplied pixel may convert to video black (Y 16) and leave a seam at y 450. Straight alpha is the common path. Evidence records `bg_step` (the median colour below y 450 minus the one above) to confirm.
- A full-frame unpremultiply cost 59 ms a frame. Converting only the soft-edge pixels costs 26 ms.

## Known risks
- **Round 2d globe margins (sample-65s, fake timings 0.42 s a word):** scene 1's "something" beat is 0.79 s after the South Pacific globe closes; scene 5's "moved" beat is 1.27 s before the Antarctica globe opens. A slower real voice could put a beat under a globe, and `check_cues` would then fail B rather than shift it. A fix is a spec edit only (move the cue), not a `.py` change.
- **Round 2d sprites:** the 8 sample-65s prompts are unpainted. A failed sprite drops its member and beats (results.json `dropped`); a scene left with no member fails B. Watch the hydrophone (scenes 1, 2, 4, 5) and the wave (the only member of the grid scene).
- **Round 2c sizes:** making room to slide shrinks sliding groups. In scene 4 (3 rocks plus room) the glyph rocks are about 100 px tall and their trails thin; real rocks with a narrower aspect come out taller. Tune SLIDE_ROOM and TRAIL_W on the push A2 sprites.
- **Round 2c speed:** a slider's speed is its room over its slide time, so a short slide is fast (dry scene 4: 335 px in 1.3 s; push A timings give about 4 s).
- **Round 2c ice look** is judged only in the local preview (alpha now blended there). libass draws the panel edges with `\bord` and alpha only on the fill; check the strips in push A2.
- **Sprite facing:** every slide is left to right; a walking creature drawn facing left slides backwards.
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
0. Push B, Sunday 2026-12-06 UTC or later (never Wednesday or Saturday, no other Flux spend that day): `git push origin spike/p3d-toon-r2d:spike/p3d-toon`. 8 calls, 460.8 neurons expected (12 calls, 691.2 if the cache is gone). Then read results.json for B (freeze ok with an empty diff, sprites real, `dropped`, sync, `cues`, compose s) and the owner watches B.mp4 and P.mp4. A spec-only fix push repaints nothing.
00. (Done.) Push A2, CI run 47543674706.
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
- Round 2d: none needed beyond this handoff. The creature lesson is already in lessons.md (2026-12-05). Owed at close-out: CLAUDE.md Status and `orchestrator.md` (round 2d frozen, push B pending).
- Owed at close-out (lessons.md is outside paths_allowed): the globe lights its place 1.6 s after it opens, and `shots_for` silently dropped beat cuts that fell under the globe, so the animation lagged the narration with no failing check. Rule: an event is timed by its visible moment, and a cue that cannot be shown on its word is an error, never a shift.
- Owed before push A: the CSO note in `docs/threat-model.md`.
- Owed at close-out and on a go: as in the plan handoff, plus a licences entry for Natural Earth (`geo/SOURCE.txt` holds the terms).

## Evidence
Round 2d:
- After the creature drop, before the freeze: `python -m spike.toon.render out/dry-r2d --dry` exit 0. P and Ph pass every check (4,715 under events, down from 4,924 with the creature's trail gone; 3,517 over; longest shot 3.4 s). Scene 3 cues: explanations 23.52, supernatural 25.2, winds 28.56; every other scene's cues match round 2c's dry run.
- After the freeze and the sample-65s spec: `python -m spike.toon.render out/dry-r2d-b --dry` exit 0. Freeze `{'sha': '8816c01...', 'diff': '', 'ok': True, 'frozen': True}`. B passes every check: 7 scenes, voice 70.64 s (fake), 382 under and 1,931 over events, longest shot 3.4 s, spec 4,005 characters, `trail_px` all 0, 8 fallback glyphs (dry). B cues (fake timings): Pacific 1.26 (hook), Researchers 4.2, locate southern 7.98, something 10.92; strange 12.6, powerful 13.86, 3,219 15.54, Bloop 19.74; military 22.26, Whales 23.94, squid 25.2, creature 26.88; answer 29.4, alive 33.6; Scientists 34.02, moved 38.22, locate Antarctica 40.74; found 44.1, icequake 46.62, cracking 47.88; ice 53.76, 95 58.38.
- `python -m spike.toon.preview sample-65s.spec.json out/pv_b.png 3.0 11.5 17.0 27.5 37.0 48.6 60.0`, viewed with fallback glyphs: ship on the water, spread rings on the hydrophones, ghosted theory subjects, the iceberg crack, the 10x10 grid filling.
- `env -u CLOUDFLARE_API_TOKEN -u CLOUDFLARE_ACCOUNT_ID python -m spike.toon.paint_sprites out/sprites-r2d` (empty folder): calls 12, neurons 691.2.
- `git diff --stat 8816c01 -- "spike/toon/*.py"`: empty.
- No FFmpeg, no torch, no Flux calls locally.

Round 2c:
- `python -m spike.toon.render out/dry-r2c --dry`: exit 0. P and Ph pass every check (4,924 under events, 3.15 MB; 3,517 over, 20.22 MB; longest shot 3.4 s; layer 57.4 ms a frame). Coverage: 13 scenes, 8,781 events, 27 synthetic sprites keyed, 8 fallbacks, 1 member dropped, a shove on ice reached. Scene 4 cues: tracked 34.02, winter 37.8, millimeters 40.74, broke 44.52 (fake timings).
- `python -m spike.toon.key_check`: every synthetic case as before.
- Preview frames viewed (`out/pv_trail2.png`, `out/pv_ice.png`, `out/pv_drop.png`): trails grow behind the sliders as sand grooves, long lines in the 60-rock scene; the ice sheet reads as ice, cracks grow on "broke", panels move with the rocks and open a bare gap with the trail; with `--drop creature` scene 3 builds and passes `check_cues`, and the rock takes the whole ground row. `--drop rock` fails with "no member left".
- `env -u CLOUDFLARE_API_TOKEN -u CLOUDFLARE_ACCOUNT_ID python -m spike.toon.paint_sprites out/sprites-r2c`: calls 5, neurons 288.0.
- `ruff format` and `ruff check spike/toon`: clean. `git merge-base --is-ancestor origin/spike/p3d-toon HEAD`: true.
- No FFmpeg, no torch, no Flux calls locally.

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
