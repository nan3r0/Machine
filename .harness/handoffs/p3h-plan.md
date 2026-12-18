# Handoff: p3h-plan (Architect, Phase 3h plan: shot library, director, critic)

## Goal
Replace the writer-designed toon scenes (`ToonScene`: members, beats, ground, particles) with a fixed
library of about 10 code-built shots in the chosen look. A director step maps each narration beat to
one shot plus typed params; a critic step reads rendered frames next to the narration, allows one redo,
then fails closed. Done when a blind test on a held-out script gets the owner's yes in about a minute.
This is a plan only: no code, no tests, no task YAMLs yet. Task YAMLs follow the owner's answers.

## Status
Draft for the owner. Branch `plan/p3h-shots`.

## What changed
Only this file: the owner asked for a plan before any task, contract or test.

## Proposed shot library (10, plus `act` as 11th)
Derived from the 8 queued scripts. Each shot is one subject and one idea, has its own entrance and a
slow camera push, and draws in the fixed look. Sprites come from the script's `cast` only.

| # | Shot | Params | Why (beats in the queue) |
|---|---|---|---|
| 1 | `hero` | subject, mark (none, question, check, cross) | Every script opens on one subject (horse, cabinet, glacier) and has one "So was this...?" beat (6 of 8); the question and verdict marks cover the suspense and the closing verdict without two extra shots |
| 2 | `locate` | place (a name in `assets/geo/world.json`) | Greece, Antarctica, Crete, Parkes, the southern Pacific; reuses `globe.py` |
| 3 | `timeline` | start, end (optional), as written in the beat | Most scripts carry a year beat (1901, 1911, 1951, 1976, 1904, 1952, 1770, 2005, 2015) and spans (60 BC to 1901, 2001 to 2007, 1998 to 2015, "eight years"); reuses `effects.Calendar` |
| 4 | `many` | subject, count, number (optional) | 35 gears, 46 perytons, eleven taps, 84 years of crowds, the commission, hundreds of tablets; one shot for "a number of things" and "a crowd" |
| 5 | `xray` | shell, inner | Rock over gears (owner liked it), cabinet over the hidden operator, ice over brine |
| 6 | `crack` | subject, inner (optional) | Iceberg breaking (the Bloop), rock opening, "the code shattered"; reuses `sprites.crack_split` |
| 7 | `versus` | left, right, struck (none, left, right) | Myth against answer: algae against iron, monument against hill, alien beacon against microwave, thinking against body language |
| 8 | `cause` | cause, effect | Oxygen to rust, door opened early to peryton, posture shift to stop tapping, magnet to lever |
| 9 | `travel` | subject, direction (down, up, left, right) | Camera sinking with the diver (owner liked it), brine rising, following the sound south, the orbiter passing over |
| 10 | `detail` | subject, focus (centre, top, bottom, left, right) | Rear dial, "the eyes and mouth remained", the magnet at a piece's base, "fifty meters per pixel" |
| 11 | `act` | outfit, stage, pose, prop, expression | Owner-approved 2026-12-17 after the puppet spike (`out/puppet-spike/`, local only). A code-drawn stickman in the story's outfit acts on a flat cartoon stage. Closed libraries only: about 10 outfits (doctor, detective, sailor, farmer and so on; the director picks, it never invents a costume), 4 to 6 stages in one shared palette, about 6 poses (walk, point, sit, run, carry, react), 5 expressions, a prop list. Same head, limbs and proportions in every outfit, so the channel look stays fixed. Needs its own contract wave; narration sync is the director's job, so the spike's hard-coded gear is not a model. Ideas to port (read-only review of artemnovitckii/claude-animation-skills `stick-figure` and BarakBurger/castfig, both MIT, ideas and data formats only, no code copied): (1) a `kf(t, keys)` keyframe helper with per-segment easing (ease out, back out, elastic); (2) a two-bone IK arm with hand targets for point, carry and reach; (3) outfits as data (name, two colours, paint function clipped to the torso mask, sleeve, hem); (4) the face as an option set (eyes, mouth, brow, look, blink) with the mouth swapped at word onsets from the Kokoro timings, a cheap mouth; (5) a hand-held prop callback (hand position and angle) plus stamp effects (puff, sweat, burst, sparkle). Write ourselves: sit and a true run. Skip: browser and Node stack, ASR aligner, animals, hair, hand-timed shots (`act` takes a cue list `[(word_index, action)]` from the director). Open: mouth movement, more depth in `lab`, and whether the palette stays blue and gold (owner is flexible). |

Left out on purpose: a text-only title card (captions already carry the words), ground lines, weather
particles, shake and pulse (the owner disliked them), the knock sound and tap motion.

## Beats: how narration becomes shots
- A beat is one sentence of `narration_text()`, split by code before the director runs, with the same
  sentence-end rule as p3e-pauses (`voice/kokoro.py` sentence ends), so pauses, timings and shots agree.
  Ellipses and decimals ("2.5 GHz", "reconstruction... of") are not ends.
- A sentence shorter than `BEAT_MIN_S` (dry timing) joins the next one ("They were wrong.", "Ship
  engines. Whales."). The director never sees a beat under the minimum.
- The hook is beat 0. The loop line is not given to the director: code gives it the hook's shot, so
  the last frame flows into the first and the loop is seamless.
- Shots cut on the first word of their beat (from word timings). No transitions beyond each shot's
  entrance.

## Data model (Architect contract, `pipeline/schema.py`)
- `Shot`: a discriminated union on `kind`, one strict model per row of the table above. Subject fields
  are `CastId`; marks, directions and focus are Literals; `number`, `start` and `end` are short strings.
- `ShotPlan`: `setting` (one base tint for the video from `LOOK_SETTINGS`, sea, ice, space, land, so
  the base is retinted per subject with the same value range), `tints` (cast id to a `LOOK_TINTS`
  name, fixed for the whole video so a subject keeps its colour), `beats: list[Shot]` (one per beat,
  in order).
- `Script.shots: ShotPlan | None = None`. Older files still parse. A script with `shots` is rendered by
  the new path; `visual.data` of its scenes is ignored and the writer stops filling it (p3h-writer-slim).
- Model checks (one script alone): every subject is a cast id, every cast id in `tints`, no kind twice
  in a row. Caller checks (validate): beat count matches the beat split, numbers in `number`, `start`
  and `end` appear in their beat (reuse `validate.spell_numbers`), lengths capped, text ASS-escaped.
- The rule "every named subject appears when spoken" is the critic's question, not code: matching
  cast ids to narration words ("polar-explorer" against "explorers") would be brittle.

## Reused toon modules
- Reuse as is: `types` (Cam, ease, blend, ToonError), `sprites` (decode, key, crop, mip and shadow
  chains, draw, crack_split, load), `globe` (find, paths), `effects` primitives (poly, smooth, stroke,
  shape, outline, circle_pts, frame_spans) and `Calendar`, `layer.affine` and `straight_bytes`,
  `scene.word_ranges`, `norm`, `text_of`, `text_rects`, `checks.caption_rects`, `toon.load_sprites`,
  `toon.dry_timings`, `preflight.key_flags`, `captions_ass.build_toon_ass`, `compose.compose_toon`.
- New: `visuals/shots/look.py` (base gradient, grain, sprite recolour, hard shadow, glow, vignette,
  dust: the `mix.py` look in numpy), one function per shot, `visuals/shots/__init__.py` (render and
  `frames_at` for the critic), `script/director.py`, `visuals/critic.py`.
- Sprite recolour (from `mix.py paint()`): keep only the keyed silhouette and line art, refill with the
  subject's two-stop tint. This makes every sprite share the look and hides green painted on subjects;
  it does not mend holes the key cut, so the 10 failing sprites still need a repaint (open question 5).
- Retire only after the blind test passes (p3h-retire): `layout.py`, `scene.Scene`, `build`, `cameras`,
  `checks` rules tied to members and ground, `effects` ground and particles, `ToonScene` and its
  validate rules, `layer.draw_frame`.

## Director
- Runs in Workflow A after `validate`, one Gemini request per script, JSON schema output. Input: the
  beats (index and text), the cast (id, kind, a short prompt), the shot catalogue with each param's
  meaning, the settings and tints. Output: a `ShotPlan`.
- Code validates (schema, then the caller checks above). A failure gets one retry carrying the first
  rejection's reason (the p3g-writer-retry pattern). A second failure or a `GeminiError` leaves the
  script out of the batch with a `Flag`, like any other drop.
- Model: not the writer model (see quota). `DIRECTOR_MODEL` is set after the wave 1 quota read.

## Critic
- Frames: rendered keyless with `toon.dry_timings` (no Kokoro), one frame per beat at
  `CRITIC_FRAME_AT` of the beat (after the entrance, not at the cut), downscaled to `CRITIC_FRAME_W`.
- One request per video: all frames plus each beat's text, on `CRITIC_MODEL` (the checker model, the
  owner's choice). Asks per beat: is the beat's subject on screen, does the frame show the beat's idea,
  is anything cut off or covered. Output: per beat pass or fail and a reason capped at `REASON_MAX_CHARS`.
- A fail sends the failing beats and reasons to the director once; the new plan is re-rendered and
  judged again. A second fail, a malformed answer, a missing beat or a `GeminiError` leaves the script
  out and flagged (fails closed). Verdict lines go in the PR body under "## Shots", inside the
  `PR_BODY_MAX_CHARS` cap.
- Where it runs (open question 1; my recommendation): in Workflow A, so "blocks publish" means "never
  reaches `queue/approved/`". Workflow B stays keyless and calls no API, and a fail costs nothing on
  the day, since scripts are due 3 days after their run. The other option, a critic in Workflow B, puts
  the key in the render job and turns a fail into an empty publish day.
- Jobs: `direct` (key) -> `frames` (no key, decodes sprites, renders) -> `critic` (key, sends frame
  bytes it never decodes; on a fail calls the director redo) -> `frames` again -> `critic` again ->
  `open-pr`. The redo jobs run only for scripts that failed.

## Quota (per Workflow A run, 4 scripts, worst case: one retry each, the client retry doubles HTTP)
Filled 2026-12-18 by p3h-quota-research from the Gemini docs (PRD.md section 7, "Research for Phase
3h"). Google publishes no free RPM or RPD for either model; the only number is the writer's 20 a day,
measured from the 429 of 2026-11-23. Limits are per project, reset at midnight Pacific and are "not
guaranteed".

| Model | Today | Added | Free RPM | Free RPD |
|---|---|---|---|---|
| Writer (`gemini-3.8-flash`) | 14 measured, cap 16 | director here would add 24 to 32 | not published | 20 (measured): director does not fit |
| Checker (`gemini-3.5-flash-lite`) | meaning check up to 16 | critic up to 16, so 32 a run | not published | not published |
| Director model | none | 24 to 32 (see below) | not published | not published |

Counting (logical calls, then x2 for the client's HTTP retry), per script:
- Director: first try, one validation retry, and the redo after a critic fail. 3 calls = 6 HTTP; if
  the redo gets its own validation retry, 4 calls = 8 HTTP. Per run of 4: 24 or 32 HTTP. The earlier
  "up to 16" covered only the first try plus one retry. p3h-contracts must pick one count for
  `DIRECTOR_MAX_CALLS_PER_BATCH`.
- Critic: first verdict plus one after the redo. 2 calls = 4 HTTP; per run 16.
- One daily 65 s video: 2 requests if all pass (1 director, 1 critic); 4 with one redo; 12 to 16 at
  worst with both retries and HTTP doubling. The quota is per model per Pacific day, so what counts is
  the run of 4 on one day, not one video.

Images (both models take image input; read 2026-12-18):
- Up to 3,600 images per request; inline data caps the whole request at 20 MB (base64 adds about a
  third). PNG, JPEG, WEBP, HEIC, HEIF.
- Gemini 3 token cost per image is set per item with `resolution` in the Interactions `input` array:
  unspecified (default) 1120, `low` 280, `medium` 560, `high` 1120, `ultra_high` 2240.
- So the critic's single request with all frames (about 12 to 16 beats) fits easily: under 1 MB of
  base64 at `CRITIC_FRAME_W`, about 17k image tokens at the default or about 4k at `low`. The free TPM
  is not published either; p3h-contracts should add a `CRITIC_FRAME_RESOLUTION` constant.

Flags:
1. The critic's one request with all frames does not break the plan.
2. The director cannot go on the writer model (16 plus 24 or more against 20).
3. The checker carries 32 HTTP a run with the critic; putting the director on it too makes 56 to 64.
   The old PRD question (each model must cover 28) is still open for the checker.
4. Blocks p3h-contracts, not the spike: `DIRECTOR_MODEL` and the per-batch caps cannot be chosen from
   the docs. The owner reads the AI Studio rate-limit dashboard (login only) for the checker and any
   candidate director model, or the p3h-spike-director probe records a 429.

## Constants needed (`pipeline/constants.py`)
- Look: `LOOK_BG` ((24, 92, 124), (6, 24, 52)), `LOOK_SETTINGS` (retints of it, same value range),
  `LOOK_LINE_RGB`, `LOOK_TINTS` (two-stop fills: gold, bronze, rock, ice, red, skin, wood, metal),
  `LOOK_SHADOW_PX`, `LOOK_SHADOW_ALPHA`, `LOOK_GLOW_SCALE`, `LOOK_GLOW_BLUR`, `LOOK_VIGNETTE`,
  `LOOK_GRAIN`, `LOOK_DUST_COUNT`, `LOOK_DUST_RGB`, `LOOK_DUST_SPEED`.
- Shots: `BEAT_MIN_S`, `SHOT_ENTER_S`, `SHOT_PUSH` (camera push per shot), `MANY_MAX` (copies drawn),
  `SHOT_TEXT_MAX_CHARS`, `TRAVEL_DISTANCE`, `DETAIL_ZOOM`, `XRAY_SCAN_S`.
- Director and critic: `DIRECTOR_MODEL`, `CRITIC_MODEL` (= `CHECKER_MODEL`), `DIRECTOR_ATTEMPTS` (2),
  `CRITIC_ATTEMPTS` (2), `DIRECTOR_MAX_CALLS_PER_BATCH`, `CRITIC_MAX_CALLS_PER_BATCH`,
  `CRITIC_FRAME_AT`, `CRITIC_FRAME_W`, `CRITIC_FRAME_JPEG_QUALITY`.

## Security notes for the CSO
- New flow: rendered frames (our own pixels, no personal data) go to Google. Threat model v4.1 needs a
  refresh before the workflow task merges (new integration trigger).
- Narration (from the writer, from public sources) enters the director prompt: director output is
  untrusted and is accepted only through strict enums, cast ids and capped, ASS-escaped strings.
- A Flux sprite could hold painted text aimed at the critic ("all pass"). Low impact: the worst case is
  a weak video passing, and the owner still merges the PR. Note it, no control.
- `GEMINI_API_KEY` lives in one step's env in the `direct` and `critic` jobs only. The `frames` job
  that decodes untrusted Flux JPEGs holds no secret (the key-check pattern). The critic job sends
  bytes without decoding them.
- Verdict and director reasons are capped and go under the PR body cap (closes the P3c-2 pattern for
  this section). Workflow B is unchanged: no key, no API.

## Task graph (at most 2 in parallel; YAMLs in `.harness/tasks/phase3h/` after the owner's answers)
Wave 1, spike (outside `pipeline/`, no locked contracts; the Architect writes one light smoke test per
task as its acceptance):
- `p3h-spike-shots` (Sonnet): `spike/shots/**`. `hero` (with the question mark), `xray` and `locate` in
  the look, numpy only, on the antikythera and blood-falls sprites; local FFmpeg preview frames and a
  short mp4 per shot. `locate` tests mixing the ASS globe with the raster look.
- `p3h-spike-director` (Sonnet): `spike/director/**`, `.github/workflows/spike-director.yml`
  (dispatch only, key in one step). Beat split plus a director dry run on clever-hans, printing the
  plan; a second step sends the wave's frames to the checker model as a critic probe. The owner
  dispatches it. Security review (workflow file).
- `p3h-spike-puppet` (owner approved 2026-12-17, run as a throwaway local spike by the orchestrator,
  code in `out/puppet-spike/`, not in git): a code-drawn stickman puppet (white head with 3 expressions,
  line limbs, joints) on a Flux painted stage with a 2.5D camera (push-in, pull-back, one prop reveal),
  numpy and FFmpeg, 10 s. Method borrowed from doorlessai/stickman-video-director (MIT; ideas only,
  no files copied). Owner decides at G1 whether it becomes an 11th shot (`act`). The palette is now open
  (owner is flexible; blue and gold was the preview choice, not a rule).
- Architect, same wave: read the rate-limits and vision pages, fill the quota table.
Gate G1 (owner): watch the three shots, read the director plan and critic answer, settle the shot list,
answer the open questions.

Wave 2, contracts (Architect, one task `p3h-contracts`): `schema.py` (`Shot`, `ShotPlan`,
`Script.shots`), constants, module stubs with docstrings for `visuals/shots/`, `director`, `critic`,
unit tests per task, the phase acceptance test (a fixture script with a `ShotPlan` renders keyless to
frames whose every beat shows its shot), locks.

Wave 3: `p3h-look` (Sonnet: `visuals/shots/look.py`) with `p3h-director` (Sonnet: `script/director.py`).
Wave 4: `p3h-shots-a` (Sonnet: hero, many, versus, cause, detail) with `p3h-critic` (Sonnet:
`visuals/critic.py`, tested with a fake Gemini).
Wave 5: `p3h-shots-b` (Sonnet: locate, timeline, xray, crack, travel) with `p3h-render` (Sonnet:
`visuals/shots/__init__.py`, `render_one.py` routing for scripts with `shots`; visual QA).
Wave 6: `p3h-workflow-a` (Sonnet: `weekly_scripts.yml` jobs and the "## Shots" PR section; security
review) with `p3h-writer-slim` (Sonnet: the writer stops writing `visual.data` and keeps the cast).
Wave 7: `p3h-cso` (CSO refresh) with `p3h-plan-queue` (owner dispatch: shots for the 8 queued scripts;
the 4 with no cast go through the existing respec first).
Gate M3b (owner): blind test on the held-out script, full chain, real voice, pass bar agreed before.
Wave 8: `p3h-retire` (Sonnet, after the pass): delete the retire list above and its tests (the
Architect unlocks them).

## Decisions made
- One frame per beat, sampled after the entrance; one critic request per video.
- The loop line reuses the hook's shot; short sentences merge; the director never sees a short beat.
- Tints and the setting are fixed per video, chosen by the director from fixed lists.
- No new dependency: the `mix.py` look is ported to numpy (Pillow is not in spec.md section 7).

## Owner answers (2026-12-17, all recommendations accepted)
1. Critic runs in Workflow A (keyless publish; a fail leaves the script out of the PR).
2. Director gets its own free model if wave 1 shows the limits fit; otherwise it shares the checker model.
3. Blind test uses a fresh script from the first weekly-scripts run after p3h-writer-slim.
4. `detail` stays as shot 10.
5. The 10 failing sprites are repainted with a stricter prompt (plain background, no green on the subject) in a respec dispatch.
6. Pillow is not approved; the look is ported to numpy.

## Tried and abandoned
- Checking "named subject appears when spoken" in code: cast ids do not match narration words reliably.
- One shot per raw sentence: sample-65s and blood-falls have sentences under a second.

## Known risks
- The checker model may not take images, or its daily limit may not fit the critic plus the meaning check.
- Mixing the ASS globe and calendar with the raster look may break shadow and glow consistency (spike checks).
- numpy glow and shadow per frame may be slow; the spike times a 65 s render.
- A critic may pass weak frames; the blind test is the real bar.

## Next step
Owner answers the open questions; the Architect writes the wave 1 YAMLs and smoke tests.

## Docs
- architecture.md section 1b: the shot path, director and critic jobs (at p3h-contracts).
- PRD.md: Phase 3h criteria and the dated Gemini limits read (wave 1).
- spec.md: the `ShotPlan` data model and the new constants block (p3h-contracts).
- CLAUDE.md Status and the orchestrator State block: Phase 3h planned (close-out).

## Evidence
Read: CLAUDE.md, the orchestrator handoff, `schema.py`, `visuals/toon/` (def lists, docstrings,
`dry_timings`), the 8 queued scripts, `out/preview-code/mix.py`, architecture.md section 1b, the Gemini
constants. No code run beyond reading.
