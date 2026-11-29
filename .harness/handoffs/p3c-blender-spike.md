# Handoff: p3c-blender-spike (Architect)

## Goal
Answer one question before Phase 3c commits further to paintings: can headless Blender on a free GitHub Actions runner, at $0, reach the look of the owner's TikTok reference ("Build a whale": one continuous CGI underwater scene, a camera flying through teal-to-navy water with particles, animals moving, a whale cutaway with lungs and ribs, a squid, one big white outlined caption word, a depth counter, a pointer arrow with a label, a stat badge with a speaker icon) for about 15 s, and what does it cost in runner time and asset effort?

## Status
done. Run 46194135699 on `spike/p3c-blender`: all three jobs green on the first try, no fix round. Results and the owner's decision (hybrid, 2026-11-29) are below. The spike code stays on the throwaway branch and never reaches main.

## What changed (spike branch only, never merged)
- `.harness/tasks/phase3c/01d_blender_spike.yaml`: the task. `paths_allowed` is `spike/blender/**` and `.github/workflows/spike_blender.yml`, which share nothing with the motion or i2v spikes.
- `spike/blender/scene.py`: a bpy script, run inside Blender's own Python (bpy and stdlib only). It builds the scene, writes the overlay track, renders frame by frame and times each frame.
  - World: a vertical gradient on the world shader, from teal overhead through a horizon blue to navy below. World, fog and sun strength dim to 30% over the clip, so the descent gets darker.
  - Fog: every material mixes its surface into a flat horizon-blue emission by camera distance (6 to 70 units). It costs nothing per frame and behaves the same in Eevee and Cycles. No volumetrics.
  - Particles: 3,000 small glowing icospheres in one mesh along the camera path, drifting up. The camera's motion gives the parallax.
  - Animals, procedural, no fetch attempted:
    - whale: a shaped UV sphere with a blunt head and a thin tail stock, flukes and flippers, a Solidify shell with a flesh-coloured rim, a Wave modifier for the swim, and a cutaway on the camera side showing seven rib arcs and two lungs;
    - squid: a cone mantle and eight tentacles (two long), with a Wave modifier.
  - Camera: four keyframes past the whale's cutaway side, then down to the squid, with a Track To constraint on a moving look target. Lens 26 mm.
  - `track.json`: per frame, the camera's height and the left lung's projected position in 1080x1920 overlay space (null when off screen).
  - `timings.json`: Blender version, engine, the GL renderer string, size, samples, step, seconds per frame, first frame, mean after the first, total, an estimate for the full 450 frames, peak RSS of the Blender process, and whether the 50-minute budget stopped it.
- `spike/blender/overlay.py`: builds `overlay.ass` with `pipeline.visuals.ass_kit` (`header`, `dialogue`, `text_event`, `ass_colour`) and burns it with FFmpeg and libass, Montserrat from `assets/fonts`.
  - Caption: one word at a time, 120 px white with a black outline and a small pop, at CAPTION_POS_Y. Timings are fixed (15 s over 35 words). No voice, so Kokoro and torch stay out of the job.
  - Depth counter at the top: a down arrow drawing, the number counting to "2,250 M" in 0.1 s steps from the camera's descent, and a small "DEEP" label.
  - Pointer from 2.5 to 7.5 s: a line and a dot on the lung, redrawn every 2 frames from `track.json`, with the "LUNGS" label up and right of it, clamped into the safe box above the caption band. It fades in and out by alpha.
  - Badge from 8.5 to 13.5 s: a speaker drawing, "230 dB" with a pop, "LOUDEST ANIMAL" in CARD_ACCENT_RGB. There is no box, because the owner rejected boxed cards at M1.
  - The arrow and speaker icons are ASS drawings, because Montserrat Bold may have no such glyphs and libass would fall back silently (lessons.md, 2026-11-15).
  - Every event is checked for control characters (lessons.md, 2026-11-26).
  - A 540p render is scaled up to 1080x1920 (lanczos) before the burn, so the overlays are the same in every variant and the softness of the upscale is visible.
  - Outputs: `clip.mp4`, `contact.png` (10 frames, 5x2), `still_1s.png`, `still_5s.png` and `still_11s.png` (counter, pointer, badge) at full size. Encode seconds, the job seconds for the clip, and `under_15_min` are added to timings.json.
  - `--dry` builds the .ass from a fake track and runs the checks, without FFmpeg.
- `.github/workflows/spike_blender.yml`: runs on a push to `spike/p3c-blender` only. `contents: read`, no secrets, `persist-credentials: false`, the same pinned action SHAs as spike-motion, `ubuntu-24.04`.
  - Blender 4.5.16 LTS, the official Linux tarball from download.blender.org. It is checked against the pinned sha256 `23432b06...b10c11` (taken from the release's .sha256 file on 2026-11-28) before extraction, on a cache hit too. The tarball is cached by version. 4.5.17 is 4 days old, under spec.md's two-week rule.
  - It installs apt `ffmpeg`, `xvfb` and Mesa software GL, plus the X libraries the tarball needs, and the light hashed `requirements-generate.txt` for ass_kit.
  - The matrix has one job per variant, each on its own runner, with fail-fast off:

| Variant | Engine | Render size | Samples | Frames | What it answers |
|---|---|---|---|---|---|
| eevee-540 | Eevee, Mesa llvmpipe under Xvfb | 540x960, upscaled | 16 | all 450 | the cheap path |
| eevee-1080 | Eevee | 1080x1920 | 16 | all 450 | full quality |
| cycles-540 | Cycles CPU, OIDN denoise, 4 bounces | 540x960 | 16 | every 15th (30) | the comparison, extrapolated and labelled as an estimate |

  - The render step stops after 50 minutes of rendering and still writes timings.json (step timeout 60, job 75). The artifact `blender-<variant>` excludes the raw frames.

## Success criteria (judged in Results)
1. **Time:** render plus encode of the 15 s clip under 15 minutes of the Actions job (`clip_job_s` and `under_15_min` in timings.json). For production, scale it: a 65 s video is about 4.3 times the frames.
2. **Look:** the owner judges from `contact.png`, the three stills and `clip.mp4` whether this direction is close enough to the reference to be worth more work.
3. **Asset effort per topic:** an estimate of the work to make a new topic's models (see below), checked against what this spike's whale and squid took.
4. **Writer output per scene:** what the script writer would have to emit for this to be automatic (see below).

## Decisions made
- **Push trigger, not workflow_dispatch.** The "Run workflow" button only shows for a workflow file on the default branch, `gh workflow run` is denied, and the spike branch is never merged. Spike-motion made the same call.
- **Procedural animals, no CC0 fetch.** A fetched model needs a hashed download, a licence row in assets/LICENSES.md and a new download source in the threat model, and it says nothing more about runner cost. The look question is about the whole scene. If the owner likes the direction, the asset question becomes its own spike: a CC0 rigged animal (for example from a CC0 low-poly pack), with part anchors for labels.
- **Distance fog in the materials, not a volume.** Volumetrics on a CPU (llvmpipe or Cycles) would probably dominate the frame time. The fake fog keeps the look and is free. If the owner wants light shafts, that is a volumetric follow-up with its own timing.
- **Frame-by-frame render loop.** Timing each `render()` call gives seconds per frame directly, and the budget check needs no handler.
- **The overlay track comes from Blender.** The lung's projected position per frame drives the pointer, which is what a production "label this part" overlay would need. The depth counter comes from the camera's height, not from a timer.
- **No voice.** Captions use fixed timings. Voice and alignment are already measured (p3c-voice-samples, p3c-render-spike) and would add torch to the job.
- **Facts are for the look only:** sperm whales diving to about 2,250 m, holding a breath for 90 minutes, and their clicks at about 230 dB. Nothing in the pipeline checked them.

## Tried and abandoned
- A separate 1-frame smoke step: dropped. The render loop renders frame 1 first, so a smoke step would only repeat Blender's start. In its place, frame 1 is loaded back and the run fails if the frame is black or flat (`assert_not_blank`). A broken GL context can render blank frames without a Python error, and those would otherwise pass as a fast render. The Render step also prints `glxinfo -B` under Xvfb (renderer and GL version), in case `gpu_renderer()` is unavailable in `-b` mode.
- Reading the engine names from `enum_items` to pick between `BLENDER_EEVEE_NEXT` and `BLENDER_EEVEE`: dropped before the run. The engine enum is dynamic, so the script tries the 4.x name and falls back on TypeError.

## Known risks
Written before the run. After run 46194135699: the first two and the contact-sheet risk are resolved (every job passed first try, Eevee ran on llvmpipe, the budget-stopped eevee-1080 job wrote a contact sheet). "Very slow" was confirmed. The loop-overhead and runner-variance risks stay open.
- **Nothing ran locally**, because Blender and FFmpeg are not installed (by rule). Only `overlay.py --dry`, `py_compile` and ruff ran. The bpy calls follow the 4.5 API from memory: node socket names ("Emission Color", "View Distance"), `bmesh.ops` arguments, the Wave and Solidify fields. Expect one fix round on the branch. A fix push reruns all three jobs, which costs nothing (public repo).
- **Eevee may not start on the runner.** Eevee Next needs OpenGL 4.3. Mesa llvmpipe on Ubuntu 24.04 should provide 4.5 under Xvfb, but Blender's GPU backend selection in `-b` mode is not proven here. `timings.json` records the renderer string. An Eevee failure is a result: Cycles then becomes the path, and its estimate decides the cost.
- **Eevee on llvmpipe may be very slow.** Shader compilation on the first frame is single-threaded, and every frame is rasterised on 4 CPU cores. The budget stop turns a slow run into a measured one.
- **The cutaway reads only from the -y side.** The camera stays on that side. Ribs and lungs do not follow the Wave modifier (up to 0.35 units off), which may show at close range.
- **Contact sheet on a budget-stopped run:** with fewer than 10 selected frames, FFmpeg's `tile` may write nothing. The mp4 and stills still exist.
- **The per-frame loop overstates the time.** Each `bpy.ops.render.render()` call sets the engine up again, which an animation render (`animation=True`) does not do. The Eevee seconds per frame are an upper bound: a pass is a real pass, but a near miss may be loop overhead and is worth one rerun with an animation render.
- **A free runner's speed varies** from run to run. One run is one sample. Treat a result within about 20% of the 15-minute line as undecided.

## What a script writer would need to emit per scene (if this graduates)
This replaces `image` (a Flux prompt) with a scene description that a fixed Blender builder reads. Proposed per scene:
- `set`: an environment preset from a closed list (for example `underwater`, `desert_playa`, `night_sky`). Each preset sets the world gradient, fog colour and distance, particles and light.
- `cast`: asset ids from a committed library, each with an `action` from that asset's list (`swim`, `idle`, `drift`).
- `camera`: a move preset from a closed list (`fly_past`, `descend`, `orbit`, `push_in`), a target asset id, and optional start and end depth.
- `labels`: zero to two `{anchor, text}` pairs. The anchor is a named empty inside the asset (for example `whale.lungs`), which the builder projects per frame as this spike does.
- `overlay`: the existing kinds, re-expressed as counter (`value`, `unit`, `label`, driven by the camera), badge (`value`, `label`, `icon` from a closed list) or none.
- The scene length still comes from the voice alignment.

Every field is a closed enum or an id checked against the library, so validate can reject a bad scene in code, as it does for `overlay_kind` today.

## Per-topic asset effort (estimate, to check against the run)
- The niche (PLAN.md section 4, solved internet and everyday mysteries) changes subject every video: sailing stones, the deep ocean, a lighthouse, a radio signal. A committed library covers few topics twice, so assets are a per-topic cost, unlike Flux, which paints any prompt.
- Procedural primitives, like this spike's whale and squid: about one agent session per hero subject, plus the owner's look. They read as stylised and blocky, and part anchors come for free.
- A CC0 rigged model: finding and licence-checking it, a hashed fetch, a licence row, adding anchors and a cutaway, and checking the rig plays headless, about one to two sessions per subject. Many subjects (a specific rock, a building, a machine) have no CC0 model at all.
- So a hybrid is the likely answer, if any: Blender for a few recurring "hero" topics (animals, ocean, space), paintings for the rest. Results should say whether the look justifies that split.

## If Blender graduates: what spec.md section 7 would need
- **Blender as a pinned, checksum-verified binary**, like gitleaks and actionlint under "CI binaries": the version, the sha256 of `blender-<v>-linux-x64.tar.xz`, and the rule that the hash is checked before extraction. The two-week age rule applies, which is why this spike pins 4.5.16.
- **System packages:** `xvfb`, `xauth`, Mesa software GL (`libgl1`, `libegl1`, `libgl1-mesa-dri`, `libegl-mesa0`) and the X libraries the tarball links (`libxi6`, `libxxf86vm1`, `libxfixes3`, `libxrender1`, `libxkbcommon0`, `libsm6`, `libice6`, `libx11-6`, `libxext6`). Not needed if only Cycles is used.
- **A licence note:** Blender is GPL-2.0-or-later, and the binary as distributed is GPL-3.0 because of its Apache-2.0 libraries. It runs on the runner and is never distributed. Rendered frames belong to whoever made them, and the repo would hold only our scripts. This is the same reasoning as the espeak-ng note.
- **Section 5 (security):** the render-job rule "installs only from hashed requirements files" needs a line for a hashed tarball from `download.blender.org`. That is a new download source, so the CSO updates docs/threat-model.md (supply chain, a new integration).
- **assets/LICENSES.md:** a row per 3D asset if any CC0 model is committed.
- **Bundled Python:** Blender brings its own Python 3.11. Scene scripts must use bpy and stdlib only, and cannot import `pipeline` (pydantic is not in it). The split here (bpy writes JSON, normal Python reads it) would become the rule.

## Results
Run 46194135699 on `spike/p3c-blender`, 2026-11-28. All three jobs green on the first try. Artifacts were read from `out/spike-blender/<variant>/timings.json`, with the contact sheets and stills viewed.

### Per variant
All three: Blender 4.5.16 LTS, 16 samples, build about 10 s, track 0.1 s.

| | eevee-540 | eevee-1080 | cycles-540 |
|---|---|---|---|
| Engine, GL | Eevee Next, Mesa llvmpipe (LLVM 20.1.2) under Xvfb | same | Cycles CPU, no GL used |
| Frames rendered | 450 of 450 | 341 of 450, budget stop | 30 (every 15th) |
| First frame | 12.4 s | 13.7 s | 4.9 s |
| Mean s per frame after the first | 6.47 | 8.80 (7.8 rising to 9.6) | 5.47 (4.1 to 7.0) |
| Render total | 2916 s, measured | 3006 s for 341; 3966 s estimated | 164 s for 30; 2462 s estimated |
| Encode | 15.5 s | 13.4 s (the 341 frames) | none, no mp4 |
| Clip job | 2943 s (49 min), measured | 3989 s, estimate | 2471 s, estimate |
| Peak RSS | 3.0 GB | 2.9 GB | 0.9 GB |

- Eevee does start on the runner: Blender's GPU backend picked Mesa llvmpipe under Xvfb in `-b` mode. The blank-frame check passed on every variant.
- The seconds per frame follow scene content (the close cutaway costs most), not drift. The Cycles estimate comes from a 30-frame subset across the clip, so it is an extrapolation with the same shape.
- Cycles was cheaper per frame than Eevee on llvmpipe at 540p, about 15% less, and needed a third of the memory and no GL stack. One run is one sample (runner speed varies about 20%), so this is a lead to check, not a finding.
- The per-frame loop overstates all numbers somewhat (render setup per call). An animation render would be faster, by an unmeasured amount.

### Criterion 1 (time): fail for every variant as a single job
- None is under 15 minutes for 15 s. Eevee 540p took 49 min measured; Eevee 1080p would take about 66 min; Cycles 540p about 41 min.
- A 65 s video is about 1,950 frames, 4.3 times the clip: about 3.5 h at Eevee 540p, 4.8 h at Eevee 1080p, 3.0 h at Cycles 540p. Each still fits the 6 h job limit, but one video would take an afternoon of runner time.
- It only works sharded: frames split by range across parallel matrix jobs, then joined and burned in one job. At Eevee 540p, about 15 shards of 130 frames bring the wall clock near 15 min plus about 2 min of Blender setup per shard. Public repos are not metered, so this is $0, but it uses a large share of the free plan's concurrent jobs for one video.

### Criterion 2 (look): the owner's verdict
From the owner's review of the frames. What works:
- The camera dive through the scene.
- Teal-to-navy water that darkens with depth.
- The depth counter, the pointer arrow with its "LUNGS" label, the "230 dB" badge, and one-word captions.

What does not:
- The models are crude procedural primitives.
- The particles are too dense and read as snow.
- The whale is small in the early frames.

Architect's own observations from the contact sheets and stills (not part of the owner's verdict): the 540p upscale is hard to tell from 1080p at phone size; in the Cycles subset the camera passes so close at about 10 s that the frame is nearly empty before the squid.

**Owner decision (2026-11-29): hybrid.** Paintings stay the default for every topic. Blender is used only for recurring subjects where one model set is reused (ocean, animals), as a later phase after Phase 3c. No Blender work enters Phase 3c.

### Criterion 3 (asset effort): estimate confirmed, with one change
- The procedural whale and squid took one session together, with a usable but crude result. The "about one session per hero subject" estimate holds for procedural models, and the look shows that procedural is not good enough for the reference.
- So the later phase needs real models: a CC0 rigged animal per subject, about one to two sessions each (finding and licence-checking it, a hashed fetch, a licence row, anchors, a cutaway, checking the rig plays headless). This is why the hybrid restricts Blender to recurring subjects: the effort only pays back when a model set is reused across many videos.
- Effort for the shared parts (environment presets, camera presets, the anchor projection, the overlay burn) is one-off and largely proven by this spike.

### Criterion 4 (writer output per scene): confirmed
The list under "What a script writer would need to emit per scene" stands: `set`, `cast` with an `action`, `camera` preset and target, zero to two `labels` on named anchors, and the existing overlay kinds. Every field is a closed enum or a library id. Two notes from the run:
- The anchor projection works as designed: the pointer lands on the lung in every sampled frame.
- The camera presets must keep the hero subject framed: a fixed fly-past can leave the frame empty, as seen at about 10 s. A builder check (subject's projected box inside the safe area on sampled frames) belongs in the later phase.

### Before a Blender phase starts (owner decision, conditions)
- Sharded rendering by frame range across parallel matrix jobs, then one join and burn job.
- A Blender entry in spec.md section 7: the pinned tarball and its sha256, checked before extraction, under the two-week age rule; plus the Xvfb and Mesa packages if Eevee is used.
- A GPL note in spec.md section 7 (runs on the runner, never distributed; same reasoning as espeak-ng).
- A threat-model update by the CSO for `download.blender.org` as a new download source (supply chain).
- assets/LICENSES.md rows for every committed 3D asset.
- Scene scripts run in Blender's bundled Python and cannot import `pipeline`. bpy writes JSON (track, timings), normal Python reads it.

### Not proven
- **Quality with real assets.** Every model here was procedural. Whether CC0 rigged animals, lit and fogged this way, reach the reference look is the open question for the later phase.
- The animation-render speedup over the per-frame loop, and whether Cycles really beats Eevee on llvmpipe (one run, a subset).
- Sharding in practice: per-shard setup cost, the join, and how many concurrent jobs the free plan gives at the time.
- Volumetric light shafts, rig playback headless, and voice-timed captions (fixed timings were used).

## Next step
1. Owner: merge `docs/p3c-blender-spike`.
2. After that merge, delete the spike branch: `git push origin --delete spike/p3c-blender` and `git branch -D spike/p3c-blender`. Nothing on it is needed again; this handoff holds the numbers and the build notes.
3. The Blender phase is planned only after Phase 3c closes, by an Architect session, starting from "Before a Blender phase starts" above.

## Docs
- Applied here: this handoff's Status, Results and Next step; the task YAML's result note; a decision line in `.harness/handoffs/p3c-plan.md`.
- Owed at close-out: the orchestrator State (Blender spike done, hybrid, later phase); a CLAUDE.md Status line (Blender spike done, owner chose hybrid, nothing in Phase 3c); a backlog row for the later Blender phase.
- Owed only when the Blender phase is planned: spec.md sections 5 and 7, docs/threat-model.md (CSO), PLAN.md sections 3 and 6, architecture.md (a second render path), assets/LICENSES.md.
- lessons.md: none. No mistake was found.

## Evidence
- `python -m spike.blender.overlay --dry`: 342 events built, no control characters, the `\t(` and `\p1` tags present, the Card style uses Montserrat.
- `python -m py_compile spike/blender/scene.py`: ok. `ruff check spike/blender`: clean.
- `pytest -q .harness/tests`: 90 passed.
- The workflow parses with `yaml.safe_load`: one job `render`, a push trigger on `spike/p3c-blender`. actionlint is not installed locally, so it was not run.
- The Blender tarball's sha256 comes from `https://download.blender.org/release/Blender4.5/blender-4.5.16.sha256`, fetched 2026-11-28. Release date 2026-11-10.
- Read: the motion spike's task YAML, its handoff and workflow (on `origin/spike/p3c-motion`), p3c-plan.md, lessons.md, spec.md sections 5 and 7, ass_kit.py, captions_ass.py and constants.py.
- Not run: Blender, FFmpeg (runner only).
- Results session (2026-11-29): read the three `timings.json` files from run 46194135699 (artifacts in `out/spike-blender/`; run created 2026-11-28 per `gh run view`); viewed `contact.png` for eevee-1080 and cycles-540, and `still_5s.png` for eevee-1080 and eevee-540. The shard count assumes about 2 min of setup per shard (install and Blender start), which was not measured.
