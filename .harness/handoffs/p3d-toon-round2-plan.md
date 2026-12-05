# Handoff: p3d-toon-round2-plan (Architect)

## Goal
Answer the owner's round 1 review (`.harness/handoffs/p3d-toon-spike.md`, Results) with a second spike round on the same throwaway branch `spike/p3d-toon`: Flux-drawn line-art sprites animated by code, art that fills the frame, actions on the spoken word, short shots with camera moves on top of real subject motion, a globe locator, theory visuals, and fixes for review items 5 to 8. Generality is proved as in round 1: tune on paint-demo, freeze, render sample-65s with no code change. Task: `.harness/tasks/phase3d/02_toon_round2.yaml`.

## Status
done (plan only), committed on the branch, not pushed. The owner answers the questions at the end first.

## Method
- **Layers.** One spike-owned FFmpeg call (round 1 used `compose()`, which takes only a solid background or image shots): solid D1 background, then `under.ass` (ground, trails, waterline back), then the sprite layer as RGBA rawvideo on stdin through `overlay`, then `over.ass` (particles, counters, grid, globe, statement), then the dark captions. Audio reuses `compose.build_measure_args` and `parse_loudnorm_json`. The video input is bounded to round(voice_s x FPS) frames, which fixes round 1's sync overrun. `pipeline/` is never edited.
- **Sprite layer.** numpy draws each frame: every sprite under one camera transform (scale, translate, small rotation), bilinear sampling from a pre-scaled copy. ASS world items get the same camera per frame, as round 1's frame method.
- **Cost gate.** Under 0.5 of RENDER_BUDGET_S at 90 s of voice, so about 0.39 at 70 s. Round 1's 28 s does not carry over. Fallbacks, in order: the sprite layer at 540x960 scaled up in FFmpeg, then nearest sampling.
- **Sync.** Results use production's rule (`qa._duration_failure`: container against voice within DURATION_MATCH_TOLERANCE_S) and record the stream gap.

## Sprites (Flux)
- **One sprite per cast member per script.** It is reused across beats and scenes, never made per beat. The script carries a `cast` list (at most 8): an id and a subject prompt of at most 120 characters.
- **Style prompt.** A fixed style prefix lives in the spike code (frozen with it), for example: "Clean black ink line art, thick even outlines, flat white fill, no shading, no text, one isolated subject, whole subject in frame with margin, on a solid flat pure green #00FF00 background. Subject: ". The spike sets `constants.FLUX_STYLE_PREFIX` at run time (round 1 does the same for BACKGROUND_COLOR), so `flux_cf.generate_image` is reused unchanged: its caps, redaction, no-redirect opener and quota stop all apply. File name: sha256 of the sent prompt, so a sprite that exists is never painted again.
- **Keying (render job, no secret).** FFmpeg decodes the JPEG with `colorkey` and `despill` to RGBA rawvideo. Green is not in the D1 palette. numpy then:
  - erodes the alpha by 1 px against JPEG fringes;
  - posterises opaque pixels to line 1A1A1A and fill F4F1EA;
  - tints the fill of the actor the spec marks `accent` in E8501E, so code owns the accent, not Flux.
- **Key checks** per sprite: the border ring is fully transparent (subject not cropped), opaque share 3% to 75%, and green residue under 1%. A sprite that fails falls back to round 1's vector glyph. results.json counts real and fallback sprites separately (lessons.md 2026-11-29). There is no automatic re-roll; the Architect may reword a prompt once before the freeze and record it.
- **Limits.** The Cloudflare schema takes only prompt and steps: no seed, no img2img, no aspect. Motion is rigid (move, scale, rotate, split), so limb motion like the polar bear reference will not come from one still. Say so to the owner up front.

## Flux budget
- 57.6 neurons a call (1024x1024 at 4 steps, constants.py), which matches 19 calls at about 1,100 in p3c-motion-spike. 10,000 a day, so about 173 calls a day.
- Spike: paint-demo cast about 6 (rock, ice sheet, desert ridge, UFO, giant creature, time-lapse camera). sample-65s cast about 8 (ship, hydrophone, whale, submarine, giant squid, unknown creature, ice cliff, iceberg). That is 14 calls, about 810 neurons, capped at 16 calls (922) by the cast limit. A run paints only missing sprites and stops at 16 calls.
- Weekly batch on a go: 4 scripts x 6 to 8 = 24 to 32 calls, 1,380 to 1,840 neurons, the same as today's paintings and inside FLUX_MAX_IMAGES_PER_BATCH 32. Rerolls or a cast of 10 would need a higher cap, a contract decision at go time.
- **No repaint on a fix push.**
  - The paint job uses `actions/cache` with the key `toon-sprites-<hash of spec files>-<run_id>` and the restore prefix `toon-sprites-`. Every run saves what it holds, so a sprite a quota error left missing is painted once later and then kept.
  - The paint job never fails on a Flux error (flags, as `paint.py`), so the save always runs.
  - `render` takes the sprites from the paint job's artifact, not a second cache restore.
  - Changing the style prefix renames every sprite, so the whole cast repaints (about 6 to 8 calls). Zero Flux holds only while the prompts stay the same.
- **Push days.** No painting push on a Wednesday or Saturday UTC (weekly-scripts paints then), and at most one Flux-spending spike per UTC day (lessons.md 2026-11-29). Today, 2026-12-05, is a Saturday. A plain push of this plan commit re-runs round 1 with zero Flux, so it is harmless.

## Secrets
- A `paint` job in `spike_toon.yml` reads `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, in one step's env only. It has `contents: read`, `persist-credentials: false` and pinned actions, and uploads only the raw JPEGs.
- The `render` job holds no secret: it restores the sprites and decodes them, so no pixels are decoded in the job with the token, as threat model 4.12.
- This is the threat model's accepted P1-1 scenario: a non-main branch runs its own workflow with a repo secret. `spike_toon.yml` is not in `SECRET_JOBS` (`tests/workflow_rules.py`, locked). That is acceptable only because the branch is never merged and ci.yml does not run on it.
- p3c-motion-spike set the precedent. **The CSO must add a note to `docs/threat-model.md` before the first painting push.** The branch and its workflow are deleted when the spike ends.

## Spec v2 (`spike/toon/spec.schema.json`)
- **Script level:** `cast` (at most 8: `id`, `prompt`).
- **Scene level:**
  - `ground`, `particles`, counter and `grid` as in round 1 (the grid is kept, item 9);
  - `members` (at most 4: cast `id`, `place`, `count` 1 to 60, `accent`);
  - `beats` (at most 6: `cue`, `camera`, `subject`, `motion`, `frame`);
  - an optional `locate` (`place`, `cue`).
- **Enums:**
  - `place`: sky, horizon, ground, in_water, on_water;
  - `camera`: wide, detail, pull_out, follow;
  - `motion`: still, appear, slide, drift, bob, fall, rise, pulse, shake, sway, spread, crack;
  - `frame`: fact, theory.
- `top` is dropped: sprites are side views. The 60-rock scene becomes a wide shot with 60 small copies and trails.
- **Cues (item 3).** `cue` must be one word of the scene's narration, compared after lower-casing and stripping punctuation. A beat starts at that word's `WordTiming.start`: first occurrence after the previous beat. The counter starts on its own cue, so "100 m" counts up on "hundred". A cue that does not resolve fails the dry check.
- **Shots (item 6).** No shot runs longer than SHOT_MAX_S 3.5 s (a spike constant). Where beats are further apart, code inserts camera beats on the moving subject, cycling detail, pull_out and follow. Bloop scene 1 (12.6 s) gets at least 4 shots.
- **Camera.**
  - `detail` zooms 2 to 3x to a region of the subject (its top third, or the accent area);
  - `pull_out` eases from that region to the whole subject or set;
  - `follow` tracks the subject's world position with damping at about 1.6x;
  - moves are eased.
  A dry check fails any beat whose camera moves while no subject in view moves (world positions).
- **Fill (item 1).**
  - The art zone runs from under the statement (y 450) to the bottom edge, full width, and the ground bleeds to the edges.
  - Subjects are framed in a focus box of about y 470 to 1150, and a wide shot puts the main sprite at least 40% of the box's height.
  - Counters move to the top-left of the art zone.
  - Dark captions stay at CAPTION_POS_Y on an off-white box (ASS opaque box in the background colour), so the art can run behind them.
  - Recorded per settled frame: the non-background bounding box covers at least 90% of the width and spans y 500 to 1400.
- **Writer fit.** Compact spec JSON is estimated at 4,000 to 6,000 characters a script (round 1: 1,600), and the cast prompts replace today's scene image prompts (about 2,100 characters). That is about 1,000 to 1,500 more output tokens in the same single writer call, roughly 10 s on top of the observed 15 to 55 s, against GEMINI_TIMEOUT_S 120. The request count is unchanged.
- **Writer risks.**
  - Gemini schema size limits on the bigger nested enums.
  - A cue that fails the exact check costs one of the SCRIPT_ATTEMPTS.
  - The PR body cap (PR_BODY_MAX_CHARS 60,000) if specs are shown there.
  Round 2 records the spec sizes. A contract task would re-prove them on a go.

## Review fixes
- **Item 4, theory.** A `frame: theory` beat draws its subject ghosted (grey line, 60% alpha) with a fixed mono "THEORY" tag. The subject is gone before the next fact beat. A dry check fails a theory beat in the last scene. Paint-demo scene 3: "supernatural" shows a UFO beaming the rock, and "winds" shows wind on a rock that does not move. Bloop scene 3: submarine, whale, squid and creature, one on each cue word. PLAN.md section 4 (never present speculation as the answer) is met by the tag, the ghosting and the removal.
- **Item 5, layering.** Draw order follows `place`:
  1. sky;
  2. horizon;
  3. ground;
  4. `in_water` (cut at the waterline, the part under water tinted);
  5. the water surface;
  6. `on_water` (the ice sheet sprite, a thin flat sheet at a low angle).
  The accent goes to the rocks, not the ice.
- **Item 7, unknown creature.** A cast sprite with the theory frame replaces the rock-like glyph.
- **Item 8, icequake.** `crack` splits the sprite's alpha in numpy along a jagged line, seeded from the cast id. The crack line grows on its cue, then the piece tilts and drops below the waterline with splash particles. A camera shake is allowed while the piece moves.
- **Item 2, globe.**
  - Data: committed `spike/toon/geo/world.json`, built by `spike/toon/geo_build.py` from Natural Earth GeoJSON (public domain) at a pinned release tag of `nvkelso/natural-earth-vector`. Layers: admin-0 countries 1:110m, admin-1 1:50m (only some countries have states at that scale; the build lists them) and marine areas 1:110m (oceans). Coordinates rounded to 0.1 degrees, under about 600 KB. `geo/SOURCE.txt` records the URLs, tag, sha256 and the public domain terms.
  - No new dependency: stdlib `json` (no shapefiles, so no pyshp), and the orthographic projection is plain numpy math, with points behind the limb clamped to it.
  - Drawn as ASS vectors in the D1 look. On its cue: spin to the place (about 1.2 s), fill the country in the accent, then the state, then zoom in.
  - `place` must be an index name: "California", "Antarctica" or "South Pacific Ocean". Zoom stops at state level; Death Valley would need point coordinates (owner question 3).

## Steps (one Architect session, rotate by HARNESS.md 7a)
1. Sync fix, spec v2, sprites, keying, layering, camera, cues, globe; dry checks with fake timings.
2. Extend `preview.py` to composite real keyed sprites and write PNG (stdlib zlib), so tuning runs locally without FFmpeg.
3. Push A, on an allowed day after the CSO note: this paints the paint-demo cast and renders P (paint-demo, dark captions). Download the artifact, keyed sprites included, and tune locally. Fix pushes are cache hits with zero Flux. Then commit with "freeze" and update `freeze.sha`.
4. Write sample-65s's spec and cast with no change under `spike/toon/*.py`. Push B paints that cast and renders B. The freeze diff must be empty, and a missing primitive is reported, not added.
5. Record in results.json, per video:
   - compose s, budget share, sync under the production rule, events, spec chars;
   - Flux calls and neurons, real and fallback sprites, key-check numbers;
   - fill per settled frame, the longest shot, cue times against word starts, and the camera-only check.
   Evidence files: mp4, shots, strips.

## Owner questions (before push A)
1. Approve the Cloudflare secrets in the spike's `paint` job on `spike/p3d-toon` (CSO note first; branch deleted after)?
2. Approve committing Natural Earth derived data (public domain, under about 600 KB) on the spike branch?
3. Locator depth: stop at state level (recommended), or add a small committed gazetteer of point places (coordinates in a data file, never in the spec)?
4. Theory visuals: may the picture be more specific than the narration (a UFO for "supernatural")? Recommended: yes, only ghosted with the THEORY tag, never in the last scene.
5. Captions on an off-white box so the art can run behind them? Recommended: yes.
6. Accept rigid motion plus camera, since one Flux still per subject cannot give limb animation like the polar bear reference?

**Owner answers (2026-12-05):** all six recommendations accepted: (1) Cloudflare secrets in the spike `paint` job, after the CSO note; (2) commit the trimmed Natural Earth data; (3) the locator stops at state level; (4) theory visuals may go beyond the narration, ghosted with the THEORY tag and never in the last scene; (5) dark captions on an off-white box; (6) rigid motion plus camera moves is acceptable (no limb animation).

## Known risks
- Render cost is unmeasured on two fronts. The first is the sprite layer, with its fallback ladder in Method. The second is the ASS layers: under `follow` and `pull_out`, every world-anchored ground path and trail needs an event per frame, which could be several times round 1's 9,165 events. Record events per layer so the gate shows which one is slow.
- Flux may ignore the flat green background or crop the subject. The key checks catch it and fall back to vector glyphs, and the counts show it.
- Sprites from separate calls can differ in line weight. Posterising helps; the owner judges.
- For the orchestrator: production compose's solid-background path has the same open-ended `color` source cut by `-shortest` as round 1 (T1d ran 0.21 s over the voice, over DURATION_MATCH_TOLERANCE_S). Diagram scripts use that path. Worth a task.

## Tried and abandoned
- Flux full-scene backdrops: subjects cannot be placed against a horizon code does not know. Code draws the ground, and Flux draws subjects and horizon pieces.
- Keying on an off-white background: it would also cut the sprites' white fills.
- A re-roll in the paint job: it would mean decoding pixels in the job with the token.

## Docs
- Applied: this plan, the round 1 Results in `p3d-toon-spike.md`, and the task YAML.
- Owed before push A: a CSO note in `docs/threat-model.md`.
- Owed at close-out: CLAUDE.md Status and `orchestrator.md`, which should say round 2 is planned.
- Owed on a go only: as listed in `p3d-toon-plan.md`, plus a licences entry for Natural Earth.
