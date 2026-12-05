# Handoff: p3d-toon-round2 (Architect)

## Goal
Round 2 of the throwaway toon spike, per `.harness/handoffs/p3d-toon-round2-plan.md`: Flux line-art sprites animated by code, cued on spoken words, camera beats, a globe locator, theory visuals, review fixes 5 to 8, the sync fix and frame fill. Task: `.harness/tasks/phase3d/02_toon_round2.yaml`.

## Status
partial: awaiting push A (Flux), not before Sunday 2026-12-06 UTC. Everything up to the first Flux-spending run is built and committed on local branch `spike/p3d-toon-r2`, not pushed. The freeze and the sample-65s spec come after push A's frames are seen.

Preconditions for push A:
1. The CSO note on the spike's Cloudflare secrets is in `docs/threat-model.md` (outside this task's paths_allowed; not written here).
2. The date is 2026-12-06 UTC or later. It must not be a Wednesday or Saturday, and no other Flux-spending spike may run that UTC day.

Push command (fast-forward; `origin/spike/p3d-toon` is an ancestor of this branch): `git push origin spike/p3d-toon-r2:spike/p3d-toon`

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
- **No freeze file means "not frozen yet".** That case is reported and is not a failure. A `freeze.sha` that is present must show an empty diff. `VIDEOS` already lists B, which is skipped while its spec is missing. Push B then needs no `.py` change, and the paint job picks up the sample-65s cast by itself.
- **Keying in numpy, not FFmpeg's colorkey and despill.** The plan named FFmpeg. The numpy version does the same job and runs locally on synthetic sprites. FFmpeg only decodes, and only in the render job.
- **Push A renders both P (full-size sprite layer) and Ph (half size, scaled up by FFmpeg) on one voice.** The cost gate cannot be judged locally (see Known risks). This gives the cost and the look of both in one Flux-free render, so the fallback choice needs no extra push.
- **Trails** are drawn for any member on the `ground` place while it slides (no schema field). Slides are horizontal, with a per-instance speed, and they stop at the frame margins.
- **A grid scene has exactly one member**, its cell icon. Its fill starts on `counter_cue`.
- **The camera-only rule is enforced two ways.** A spec beat with pull_out or follow on a subject that is not moving fails the check. The frame check fails any camera move when nothing has moved in the last 0.5 s. Spread rings count as motion.
- **The camera has no rotation**, only zoom and pan. The plan allowed a small rotation; it was left out because nothing needed it.

## Tried and abandoned
- 2D fancy-index bilinear for every draw ran at 130 ms a frame locally. Replaced by float32 maths, pre-padded mips and a separable path (no rotation): 57 ms.
- Admin-1 points kept at 0.1 degree gave 764 KB. A 0.3-degree minimum step for states gives 444 KB.
- Premultiplied RGBA with `overlay=alpha=premultiplied` on a yuv main stream: dropped before any run. A clear premultiplied pixel may convert to video black (Y 16) and leave a seam at y 450. Straight alpha is the common path. Evidence records `bg_step` (the median colour below y 450 minus the one above) to confirm.
- A full-frame unpremultiply cost 59 ms a frame. Converting only the soft-edge pixels costs 26 ms.

## Known risks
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
1. CSO note in `docs/threat-model.md` (owner or CSO session), then the owner pushes on 2026-12-06 UTC or later: `git push origin spike/p3d-toon-r2:spike/p3d-toon`.
2. Expected Flux on push A with a cold cache: 6 calls (the paint-demo cast), about 346 neurons. A re-push with unchanged prompts makes 0 calls.
3. After push A:
   - download `toon-sprites` and `spike-toon`, and read results.json (paint, sprites real and fallback, compose_s, sync, fill, edges);
   - view the strips;
   - tune locally with `python -m spike.toon.preview paint-demo.spec.json out/pv.png --keyed <artifact>/keyed T...`;
   - choose the layer divisor;
   - commit with "freeze" and write `freeze.sha`.
4. Write the sample-65s spec and cast with no `.py` change (push B).

## Docs
- Owed before push A: the CSO note in `docs/threat-model.md`.
- Owed at close-out and on a go: as in the plan handoff, plus a licences entry for Natural Earth (`geo/SOURCE.txt` holds the terms).

## Evidence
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
