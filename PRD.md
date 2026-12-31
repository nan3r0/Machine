# Shorts Pipeline: Product Requirements

Checkable requirements, decisions and open questions for the pipeline described in `PLAN.md`. PLAN.md holds the full design; this file does not repeat it.

## 1. Summary

A $0, cloud-only pipeline that scripts, voices, renders and publishes faceless short-form videos to YouTube Shorts, Instagram Reels and TikTok, for one owner running a faceless channel. It runs on GitHub Actions with free APIs and open-source CPU tools. The owner's only regular job is reviewing and merging a weekly pull request of scripts (about 15 minutes). From the review flow (owner, 2026-12-29, R27) it is watching the private videos each batch uploads and publishing, scheduling or deleting them in YouTube Studio, plus refilling the sources. See PLAN.md sections 1 and 2.

## 2. Goals and non-goals

Goals:
- Publish daily with the owner's PC off, at $0 running cost.
- Every published fact traceable to a source, and every video watched by the owner before it is public (PLAN.md section 5; script approval until 2026-12-29).
- Videos varied enough to avoid YouTube's inauthentic-content enforcement (PLAN.md section 6).

Non-goals:
- No local compute (GPU, Raspberry Pi, Task Scheduler).
- No dashboard or web UI. The review is YouTube Studio (a GitHub PR of scripts until 2026-12-29).
- No script approval and no daily upload job (owner, 2026-12-29).
- No fully automatic TikTok posting. One tap per video is accepted.
- No paid APIs or paid tiers.

## 3. Phasing

Phases and their done-when lines are in PLAN.md section 11. Current phase: **Phase 4b, YouTube go-live**. Phase 1 closed 2026-11-16. Phase 2 closed 2026-12-05 (R13.5 met). The first Workflow A run by hand (R13.5), run 47417689664 on 2026-12-04, wrote nothing because every writer call timed out; after p4e-writer-timeout the rerun 47451416305 on 2026-12-05 wrote 3 of 4 scripts and opened scripts PR #286, approved by the owner. Phase 3 changed shape after the owner's M1 review (2026-11-28): slice 1's recurring character, flat sets and data cards were replaced by Phase 3c (`.harness/handoffs/p3c-plan.md`, `.harness/handoffs/p3c-replan-animation.md`). "story" and "map" scripts are Flux paintings with Ken Burns, zoom transitions, motion layers and art overlays; "chart" and "steps" scripts are libass diagram videos with no Flux call; the voice is `am_liam`. The flat sets stay only as the fallback for a painted script with no painting. The Phase 3c build and its phase-end reviews are done, and the milestones have passed: M0, M1 visual QA and M1b visual QA (re-renders of 2026-12-04) and M2 (run 47451416305, 2026-12-05). Phase 3 is not closed: the owner watched the M1 mp4s on 2026-12-05 (sample-65s run 47336044746, paint-demo run 47336099195), approved the voice and text, and rejected the motion because the paintings still read as static images (R22.2 not met). Phase 4 code is merged and the Phase 4b follow-ups are built. Go-live waits on the gates in R18 and the first live run (R17); `daily-publish` stays disabled until then. Phase 0 (admin: Google Cloud project, YouTube audit, Meta and TikTok apps, Cloudflare) runs in parallel and is done by the owner.

## 4. Functional requirements and acceptance criteria

### Phase 1: core render

Goal: a hand-written script JSON becomes a good 65 s MP4, inside GitHub Actions.

**R1. Script schema.** A script JSON in the PLAN.md section 7 shape is validated before any work.
- R1.1 A well-formed script JSON validates (tested on `queue/approved/sample-65s.json`; the 40 s sample was removed with the Retention format).
- R1.3 `queue/approved/sample-65s.json` validates, fits the 65 s format's word range and is the render workflow's default script.
- R1.2 A script with a missing or wrong-typed field is rejected with an error naming the field.

**R2. Voice.** Kokoro turns narration text into a mono wav.
- R2.1 The wav is non-empty and its duration fits the word count at roughly 148 wpm (voice `am_liam`, speed 0.75).
- R2.2 Model weights load from a cache directory given by the caller.
- R2.3 If Kokoro fails, the run fails with an error. It never continues with a silent or empty file.

> R2 holds until p3i-voice-wire merges; R26 replaces it then (owner, 2026-12-27; plan
> `.harness/handoffs/p3i-voice-plan.md`). R2.1's 148 wpm is out of date: the measured rate is in spec.md.

**R3. Alignment.** Word timings come from forced alignment of the known script text.
- R3.1 Exactly one timing per script word, same words, same order, punctuation and unicode intact.
- R3.2 Timings are monotonic and lie inside the audio duration. This replaces PLAN.md's "no word timing off by more than 150 ms vs expected speech rate" check.

**R4. Captions.** A word-by-word `.ass` file for 1080x1920.
- R4.1 Every script word appears in the file, in order, with its aligned timing.
- R4.2 All caption positions lie inside the safe zone set in `pipeline/constants.py`.
- R4.3 ASS control characters in words (`{`, `}`, `\`) are escaped, so they show as text.

**R5. Render.** FFmpeg produces `final.mp4`.
- R5.1 1080x1920, 30 fps, H.264 video, AAC audio.
- R5.2 Integrated loudness is -14 LUFS, within 1 LU.
- R5.3 Video duration equals voice duration within 0.2 s.

**R6. QA gate.** A QA report is produced for every render.
- R6.1 Fails a video with a silence longer than 1.5 s, a duration outside the format's range, or a missing word timing, and names each failed check.
- R6.2 Passes the rendered sample.
- R6.3 The render command exits non-zero when QA fails.

**R7. Runs in the cloud.**
- R7.1 A manual `workflow_dispatch` run on GitHub renders the sample and uploads `final.mp4` as an artifact.
- R7.2 Manual check: the owner watches the artifact and judges it a good 65 s video (clear voice, captions in sync by eye, nothing cut off).
- R7.3 Gate 1 (ruff, mypy, pytest) runs green in CI on every PR update and every push to main.
- R7.4 Main stays green while tasks are unbuilt: a task's tests run only once it is listed in `.harness/status.yaml` or is the current `LOOM_TASK`.
- R7.5 CI's `make check` also runs the docs check, bandit, semgrep, gitleaks, pip-audit and actionlint, with no high-severity findings.
- R7.6 Phase-end QA Lead, CSO and Auditor reviews are done, `docs/threat-model.md` exists, and the owner has approved the audit report.

### Phase 2: scripts and fact-check

Goal: Workflow A opens a real pull request of 7 fact-checked scripts, with flags readable on the GitHub mobile app (PLAN.md section 11). Kept minimal: no RSS ingest, no vacation-mode count, no fallback provider, no hook stats. The defaults below follow the owner decisions D1 to D8 proposed in `.harness/handoffs/architect-p2-plan.md`; a different answer changes the matching criterion before p2-contracts runs.

**R8. Sources.** Facts come from hand-curated files in `sources/`, one solved mystery per file.
- R8.1 Every `sources/*.yaml` validates as a source file: a topic and at least one fact, each fact with a unique integer id, its text and an https url. No two sources share a topic once case and punctuation are ignored, and every fact id a script in `queue/` cites resolves to one source file.
- R8.2 At least 14 sources are seeded, each following the PLAN.md section 4 content rules. Manual: the owner reviews the facts in the seeding PR.

**R9. Exact fact-check.** PLAN.md section 5, exact layer.
- R9.1 Every number and proper noun in a narration line must appear in the facts linked to that line; anything missing is reported.
- R9.2 Standard forms agree: `$45M`, `45 million dollars` and `45,000,000` are one number, and so are `2024` and `twenty twenty-four`.

**R10. Script generation.**
- R10.1 A generated script validates as a Script, its word count lies inside `TIKTOK_WORDS`, and its `source_fact_ids` come only from its own source.
- R10.2 Source facts reach the model inside a delimited data block that the prompt says is data, never instructions.
- R10.3 A source is used once: a source with any fact id in a script under `queue/` (`approved/` or `published/`) is not picked again. The queue files are the ledger; there is no `used_facts.json`.
- R10.4 Invalid model output is retried once, then the script is left out and listed in the PR body.
- R10.5 With fewer than `SCRIPTS_PER_BATCH` (4) unused sources the batch writes what it can and the PR body says "N of 4: sources exhausted". With none, it opens no PR and the run fails visibly.
- R10.6 (new scripts only, p4f-loop-line) The writer rejects a loop line that ends a sentence (".", "!", "?" or an ellipsis, also before closing quotes or brackets), so the batch asks once more and then leaves the script out. The prompt asks for a loop line that stops mid-sentence and that the hook's first words finish.
- R10.7 (new scripts only, p4f-loop-line) A hook over `HOOK_MAX_WORDS` (8) spoken words, numbers counted as voiced, gets a flag in the approval PR, never a rewrite or a Gemini call. The prompt asks for a hook of at most 8 spoken words with the strange part in the first 4, no date or place opening, one concrete picture and what is wrong with it, no mood adjective, one lever (a contradiction, a question, "you" or one number) and no hedge such as "supposedly". Scripts already in `queue/approved/` are not checked by R10.6 or R10.7.

> Review flow (owner, 2026-12-29, R27): from p3i-batch, R10.3 also counts scripts on the ledger's
> `data/scripts/`; R10.5's "N of 4" line moves to the run summary and "sources exhausted" fails the run red;
> R10.7's hook flag goes to the run summary; R11.2's kept-and-flagged script is left out instead (no video, its
> source used); R12.3 covers `queue/` on `main` only, and the batch validates every script before it is kept.

**R11. Meaning check and flags.**
- R11.1 One checker call per script, at temperature 0, returns one verdict per line; a missing or malformed verdict counts as UNSUPPORTED, never as a pass. A SUPPORTED or PARTIAL verdict must name a fact id linked to that line; one that names none counts as UNSUPPORTED.
- R11.2 A line that fails either layer is rewritten once and re-checked; if it still fails, the script stays in the batch with a flag naming the line and the reason. The run never stops on a fact-check result.
- R11.3 A batch never makes more model calls than the writer and checker budgets in `pipeline/constants.py`; when a budget is used up, lines are flagged instead of rewritten.

**R12. Publishable fields** (CSO P1-3, phase review N5).
- R12.1 A script is rejected if any spoken or published field contains a URL, a bare domain (a dot then a TLD of 2 or more letters, such as `example.com`), `www.`, `<` or `>`, a control, bidi or zero-width character, or any format, unassigned, private-use or surrogate character (newlines allowed in the description only), or exceeds the title, description, tag, scene-count or narration-length caps, or its narration's predicted length (syllables at the fitted rate plus the inserted sentence pauses, spec.md section 4) lies outside 62 to 90 s. The URL and angle-bracket checks run on text folded with NFKD and combining marks dropped, so full-width and look-alike forms are caught. A narration that contains a non-ASCII digit (any symbol that folds to an ASCII digit) is rejected too, so the exact fact-check never skips a number.
- R12.2 The render command exits 2 before the voice step for a script outside `TIKTOK_WORDS`.
- R12.3 Every JSON file under `queue/` passes R12.1 and the word bounds in CI, so a mobile edit of an approval PR is checked.

**R13. Approval pull request (Workflow A).** Superseded by R27 when p3i-batch merges: new scripts no longer reach a pull request. R13.2's schedule and job separation, R13.3 and R13.7 carry over to the batch.
- R13.1 The PR body lists every flag first, then per script the hook, each line's narration with its fact texts and urls, and the title, description and tags verbatim, plus the hashtag line that the upload appends to the description (R15.2). It stays under `PR_BODY_MAX_CHARS`; an over-long body fails the run instead of being cut. Every model-derived string (flag reasons, hook, narration, title, description, tags) sits inside a code block or span that its text cannot close, so no link, image, HTML or @mention from the model renders.
- R13.2 `weekly_scripts.yml` runs on Wednesday and Saturday 06:00 UTC and by hand (Sunday until 2026-12-04). The Gemini key is only in the job that calls Gemini, which has a read-only token; only the job that opens the PR has write permissions, and it holds no other secret. The Cloudflare secrets are only in the read-only paint job (Phase 3c).
- R13.3 Every file in `.github/workflows/` passes the safety rules, and any job-level write permission or secret must be on an explicit per-job allowlist (CSO P1-6).
- R13.4 CSO P1-1 is decided and recorded in section 7 before the Gemini key is added to the repo.
- R13.5 Manual: the owner runs Workflow A; a PR opens with `SCRIPTS_PER_BATCH` scripts (7 until 2026-12-04, now 4) attempted, at least one written, every script left out flagged with its reason in the PR body, and its flags read well on the GitHub mobile app.
- R13.6 Phase-end QA Lead, CSO and Auditor reviews are done, `docs/threat-model.md` covers Phase 2, and the owner has approved the audit report.
- R13.7 CSO P2-1 to P2-6 are closed before the first live run of Workflow A: the key job installs only hash-checked packages, the PR adds only new id-named scripts, a read-only job re-checks the queue before the PR opens, runs never overlap, published fields reject bare domains and look-alike URL forms, and the Gemini client refuses redirects.

### Phase 3: visual templates (slice 1)

> Superseded in part (owner, 2026-11-28): the host, the data cards and the flat sets below are being retired by Phase 3c (`.harness/handoffs/p3c-plan.md`): AI paintings with zoom transitions, art overlays and a deep male voice. R19 and R20 are rewritten when the p3c contract tasks land; until then do not build from them. R19 and R21 are replaced for painted scripts by R19c and R21c (Phase 3c below).

Goal: every video shows the recurring host, flat parallax sets and, where the script has numbers, data cards, so two videos on similar topics look clearly different (PLAN.md section 11). Planned 2026-11-25 (`.harness/handoffs/p3-plan.md`), method A from p3-spike. Painted sets (Flux, slice 2) and b-roll (D10) are out of this slice.

**R19. Scene data and fallbacks.**
- R19.1 `visual.data` holds only the optional keys `set` (one of `SET_IDS`; never `HOST_BACKDROP_SET`), `pose` (`POSES`), `camera` (`CAMERA_MOVES`) and `items` (1 to `VISUAL_ITEMS_MAX` `{label, value}` strings, only on chart, steps and map scenes). No schema change; Phase 2 scripts with `{}` stay valid. (2026-12-03: the host is retired, so `pose`, `POSES` and `HOST_BACKDROP_SET` no longer exist; R19c.1 and the diagram rules replace this criterion.)
- R19.2 Caps: label `VISUAL_LABEL_MAX_CHARS`, value `VISUAL_VALUE_MAX_CHARS`, at most `VISUAL_DATA_SCENES_MAX` data scenes and `VISUAL_TEXT_MAX_CHARS` of item text a script. Chart with 2 or more items needs plain-number values; steps values are all empty or all set; map has exactly one item. Every label and value passes the published-field text rules.
- R19.3 Fallbacks (Phase 3c): a story or map script with no painting, or a chart or steps script with no `diagram` key, renders on its template's flat set (`DEFAULT_SET`) for the whole video; a scene without `camera` gets `DEFAULT_CAMERA` (`push_in`).

**R20. Layers, layout and timing.**
- R20.1 One `scenes.ass` under the captions holds the overlays and, on the set fallback, the set layers, all libass; no new dependency, no FFmpeg drawtext. The paintings, motion layers and the O2 reveal are FFmpeg inputs and filters (Phase 3c, host and data cards retired).
- R20.2 (Phase 3c, host retired) No intro and no outro: one span per scene, the hook in the first and the loop line in the last, in order and contiguous from 0 to the last word. A painting shows from its scene's start (the first one from 0) until the next painting; a scene without its own painting keeps the one before, and no picture change leaves a shot shorter than `SHOT_MIN_S`. render_one reads the paintings from `IMAGES_DIR/<id>`.- R20.3 (Phase 3c, host retired) A painted video shows each painting as a shot: F1 crop, K1 Ken Burns, a T1 zoom transition at each picture change, and the C1 chained zoom from `CHAIN_OPEN_ZOOM` to `CHAIN_END_ZOOM` in every shot. A scene's motion layer drifts over its painting, an overlay is large type in the top zone (`OVERLAY_NUM_POS`), clear of the captions and the safe zone, and a percent also gets the O2 fog reveal. The video has exactly the voice's frame count.
- R20.4 A script with no paintings renders on the flat sets for the whole video: set layers drift by depth, capped at `SET_LAYER_MARGIN_PX` per scene, with a centred push-in and a fade at each scene start; overlays draw over the dimmed set.
- R20.6 (Phase 3c) The paint job makes at most `FLUX_MAX_IMAGES_PER_BATCH` Flux calls a batch, writes `IMAGES_DIR/<id>/<scene>.jpg`, stops at once on the daily quota and flags every prompt left without a painting. It runs in Workflow A's read-only `paint` job, after validate, which alone holds the Cloudflare secrets and paints only the batch's new scripts. The scripts PR carries `IMAGES_DIR/<id>/<n>.jpg` for each new script and the paint flags in its body, and still opens when the paint job fails. Exception (Phase 3h): a `repaint` dispatch paints only the missing or key-failing sprites of approved scripts, after `repaint-list` instead of validate; its PR carries images only and is not opened when the paint job fails.
- R20.5 The compose call stays under `RENDER_BUDGET_S` (half of `COMPOSE_TIMEOUT_S`) for sample-65s and paint-demo, rendered with their committed paintings.

**R21. Writer and PR body.**
- R21.1 The writer picks each scene's visual in the same single Gemini call; a broken visual falls back in code with no retry.
- R21.2 (Phase 3c) [Painted and diagram scripts only; R23.4 covers toon scripts, 2026-12-12.] The PR body shows each scene's camera and motion ("Shot:"), overlay ("Overlay:") and diagram with its items ("Diagram:") as same-line code spans and stays under `PR_BODY_MAX_CHARS` at every cap (R21c.4, R21d.3).
- R21.3 An item label or value that the scene's cited facts do not back is flagged and the scene becomes a story scene keeping its set (D4).

**R22. Manual milestones.**
- R22.1 M0: spike stills and the host still sheet approved by the owner (done 2026-11-25 and 2026-11-26).
- R22.2 M1: the owner dispatches `render.yml` for `sample-65s` and `tests/fixtures/scripts/paint-demo.json`, rendered with their committed paintings in `queue/images/`, visual QA reviews the frames, and the owner watches the mp4s. diagram-demo is M1b (R20d.4).
- R22.3 M2 (rewritten 2026-12-04): the first Workflow A run (R13.5) opens a scripts PR in which every story and map script has image prompts in its queue JSON (R19c.1) and a committed `queue/images/<id>/<n>.jpg` for each prompt (R20.6); every chart and steps script has at least one diagram, and the PR body shows its diagrams and each non-blank `on_screen_text` as a "Text:" line (R21d.3); and the owner reads the PR body, flags included, on a phone and finds it readable.

### Phase 3c: painted scenes (script side)

Rows locked by p3c-contracts-script (2026-12-01). Diagram videos ("chart" and "steps" scripts) get their rows from p3c-contracts-diagram-script.

**R19c. Painted scene data.**
- R19c.1 In a `PAINTED_TEMPLATES` script ("story", "map") `visual.data` holds only the optional keys `image` (a non-blank prompt of at most `IMAGE_PROMPT_MAX_CHARS`), `camera` (`CAMERA_MOVES`), `motion` (`MOTION_LAYERS`; absent means none) and `overlay` (`{kind, label, value}`, kind in `OVERLAY_KINDS`). `set`, `pose` and `items` are no longer allowed there, and `image`, `camera`, `motion` and `overlay` are not allowed in a "chart" or "steps" script. `{}` stays valid in every template.
- R19c.2 At most `IMAGES_PER_VIDEO[1]` prompts and `VISUAL_DATA_SCENES_MAX` overlays a script; scene 1 has a prompt whenever any scene has one. Fewer than `IMAGES_PER_VIDEO[0]` prompts is valid.
- R19c.3 Overlay values: counter is digits with optional thousands commas and decimals, an optional leading `$` and an optional unit of up to `OVERLAY_UNIT_MAX_CHARS` letters; timer is whole seconds from 1 to `OVERLAY_TIMER_MAX_S` (shown as m:ss); percent is an integer 0 to 100 followed by `%`. Label at most `VISUAL_LABEL_MAX_CHARS`, value at most `VISUAL_VALUE_MAX_CHARS`. Prompts, labels and values pass the published-field text rules.

**R21c. Writer and PR body.**
- R21c.1 [Superseded by R23.4, 2026-12-12: the writer no longer asks for these fields. The batch's checks for scripts with no cast stay until p3g-retire.] The writer asks for image prompts, camera, motion and an overlay in the same single Gemini call, as flat per-scene fields with no anyOf. A broken field is dropped in code with no retry; prompts and overlays past the caps are dropped in scene order. A "chart" or "steps" script keeps none of them.
- R21c.2 [Superseded by R23.4, 2026-12-12: the writer prompt no longer asks for this.] The writer prompt asks for one continuous journey through the story's places with a recurring setting and palette, no recurring character, no named or real person, no text or signs, people only as distant silhouettes, and clear space in the upper third for an overlay's number. The style prefix is added by flux_cf.
- R21c.3 Value matching: an overlay's label and value go through the exact check unchanged against the scene's cited facts, so "3219" matches "3,219" and "95%" matches "95 percent". A miss is a Flag and the overlay is dropped; the scene keeps its picture.
- R21c.4 [Painted scripts only; R23.4 covers toon scripts, 2026-12-12.] A painted script with fewer than `IMAGES_PER_VIDEO[0]` prompts gets a Flag. The PR body shows each scene's camera, motion and overlay as same-line code spans and stays under `PR_BODY_MAX_CHARS` at every cap. Image prompt text is not in the body; it is in the committed queue JSON in the same PR.

### Phase 3c: diagram scenes (script side)

Rows locked by p3c-contracts-diagram-script (2026-12-01), after owner gate G6.

**R19d. Diagram scene data.**
- R19d.1 In a `DIAGRAM_TEMPLATES` script ("chart", "steps") `visual.data` holds only `diagram` (one of `DIAGRAM_KINDS`: counter, percent, compare, steps) and `items`, always together, or nothing. Neither key is allowed in a painted script. Item counts come from `DIAGRAM_ITEMS`: counter 1, percent 1, compare 2, steps 2 to 4.
- R19d.2 Values use the overlay formats of R19c.3: counter the counter format, percent 0 to 100 followed by `%`, compare two counter-format values that share one unit (the same `$` prefix and the same letters after the number, exact case; owner, 2026-12-03), steps values optional but all empty or all set. Labels and values follow R19c.3's caps and the published-field text rules.
- R19d.3 Every label, value and `on_screen_text` of a diagram script sums to at most `DIAGRAM_TEXT_MAX_CHARS` (320; statements counted since 2026-12-03). `VISUAL_DATA_SCENES_MAX` does not apply, and there is no scene-1 rule.
- R19d.4 (2026-12-03, threat model P3c-1) Every scene's `on_screen_text`, any template, is at most `ON_SCREEN_TEXT_MAX_CHARS` (40) characters, and the writer is asked for that.

**R21d. Writer and PR body.**
- R21d.1 [Superseded by R23.4, 2026-12-12: the writer no longer asks for these fields.] The writer asks for a flat per-scene `diagram` enum (with "none") and an `items` array (at most 4 label and value strings) in the same single Gemini call. A chart or steps script is asked for diagrams built from the numbers in each scene's cited facts, with labels in sentence case; a story or map script is asked for image prompts. A broken diagram is dropped in code with no retry; diagrams past the text cap are dropped in scene order.
- R21d.2 The batch runs the exact check on every label and value against the scene's cited facts. A miss drops the scene's diagram, except a value miss on a steps diagram, which drops only that diagram's values. Every number of a scene's `on_screen_text` is checked against the same facts (2026-12-03); a miss keeps the text and is named in the flag. All misses of a script make one Flag. A diagram script without diagrams is not flagged (it falls back to the flat sets).
- R21d.3 [Diagram scripts only; R23.4 covers toon scripts, 2026-12-12.] The PR body shows each scene's kind and items as code spans, and each non-blank `on_screen_text` of a diagram script as a "Text:" code span (2026-12-03), and stays under `PR_BODY_MAX_CHARS` with 7 diagram scripts at every cap.

### Phase 3c: diagram scenes (render side)

Rows locked by p3c-contracts-diagram-render (2026-12-02), from G6 and the p3c-diagram-spike numbers.

**R20d. Diagram render.**
- R20d.1 A diagram scene is libass events only: palette D3 (`DIAGRAM_BG_RGB` background, cream lines and text, amber accent), everything inside `DIAGRAM_AREA` above the caption band, the settled diagram spanning at least `DIAGRAM_FILL_MIN` of the area's height. Above it, every scene with a diagram shows its `on_screen_text` as a statement line (owner, 2026-12-02; a scene without one shows it large instead, R20d.3): as written, last word in the accent, at most `DIAGRAM_STATEMENT_LINES` centred lines inside `DIAGRAM_STATEMENT_ZONE`, shrunk from `DIAGRAM_STATEMENT_FONT_SIZE` down to `DIAGRAM_STATEMENT_MIN_PX` before anything is cut, then cut at a word and ended with "...". Labels show as written, so units keep their case (owner, 2026-12-03; capitals before), fit their box by widths measured from the font, and never go under `DIAGRAM_LABEL_MIN_PX`. Model text never becomes an override tag.
- R20d.2 Counter: the number counts up (overlays' count-up, diagram palette) to the value while an accent fill rises. Percent: exactly round(value) of 100 cells light in order. Compare: one accent shape per item, area following the value, ratio capped at `DIAGRAM_COMPARE_MAX_RATIO`. Steps: 2 to 4 boxes slide in, in order, `DIAGRAM_STEP_S` apart, an arrow between each box and the next. Same input, same events.
- R20d.3 A `DIAGRAM_TEMPLATES` script with at least one diagram key renders as a diagram video: the background for the whole video; each diagram over its own scene's span only, with that scene's statement line; a scene with no key shows no diagram and its statement large and centred in `DIAGRAM_AREA` (up to `DIAGRAM_BIG_STATEMENT_LINES` lines from `DIAGRAM_BIG_STATEMENT_FONT_SIZE` down to `DIAGRAM_BIG_STATEMENT_MIN_PX`) instead of the top line (owner, 2026-12-03, replacing the hold rule); no set, no overlays, no paintings. With no key at all it takes the flat set fallback. Captions are unchanged.
- R20d.4 diagram-demo renders end to end with the real voice and passes QA; compose time scaled to a 90 s narration stays under `RENDER_BUDGET_S`; golden frames go to visual QA and the owner (M1b).

### Phase 3h: shot library, director and critic

Rows locked by p3h-contracts (2026-12-19), plan `.harness/handoffs/p3h-plan.md` (owner answers 2026-12-17, G1 2026-12-19).

**R24. Shots.**
- R24.1 A script may carry `shots`: one of 11 closed shot kinds per beat, a setting and per-cast tints; older files parse (`tests/test_schema_shots.py`).
- R24.2 Beats follow the voice's sentence split, short scene sentences join, every hook sentence is its own beat, the loop line reuses beat 0's shot (`tests/script/test_beats.py`).
- R24.3 The director (never the writer model) plans every new script; a rejected answer gets one retry with its reason, then the script is left out with a flag (`tests/script/test_director.py`).
- R24.4 Every shot draws in the one look: flat fills with outlines, hard shadow, vignette, grain 3, no glow, dust only on request behind the subject (`tests/visuals/shots/`).
- R24.5 The critic judges one frame per beat in one request, allows one redo and fails closed: a fail never reaches `queue/approved/` (`tests/visuals/test_critic.py`, `tests/script/test_shots_job.py`).
- R24.6 A script with shots renders keyless with every beat showing its shot (`tests/visuals/shots/test_render.py::test_acceptance`) within the render budget.
- R24.7 Dropped 2026-12-26: gate M3b on this look. Go-live waits for R25.6.

### Phase 3i: whiteboard look

The look is `docs/DESIGN.md`, plan `.harness/handoffs/p3i-plan.md` (owner, 2026-12-26). It replaces every older look: R19, R20, R21c, R23.2, R23.5, R24.4 and R24.6 describe code that p3i-weekly-text, p3i-retire-flat and p3i-retire-painted remove, and the shot jobs of R24.3 and R24.5 come back with p3i-workflow. Until p3i-render no video can be rendered (owner, 2026-12-26; nothing is published yet).

**R25. Whiteboard.**
- R25.1 Pen, lettering, paint and camera: lines draw on, every letter and digit exists, the camera eases with no jump, and the drawing fills the whole frame, caption rows included, with no band or fade (`tests/visuals/board/test_ink.py`).
- R25.2 A painted object becomes pen strokes that keep its drawing; one the pen cannot follow is refused with its measured match (`tests/visuals/board/test_trace.py`).
- R25.3 Figure, calendar, globe, counts and scenery follow `docs/DESIGN.md` (tests from p3i-library-contracts).
- R25.4 A plan that names things renders as one take, with every owner rule checked before the first frame (tests from p3i-scene-contracts). Gate G2: the owner's yes on antikythera-mechanism.
- R25.5 An object that fails its painting, key check, trace or critic is replaced from the library in the director's one redo; a second failure leaves the script out with a flag.
- R25.6 Done: a second, different script (clever-hans) planned by the director renders well with no hand edits (gate G3), then go-live (R17).
- R25.7 The channel's name (`CHANNEL_PRINT`) stands only on a large surface in the scene with room for all three words, at most two places a video, never on a figure, the calendar, the globe, a traced object, a real thing whose name matters to the story or a sign added to carry it, and legible there (whole, uncovered, at least `BOARD_NAME_MIN_PX` high on screen); it stands only where the camera can hold it within the step limits, so a video may carry none (`docs/DESIGN.md`, tests from p3i-scene-contracts). (Owner, 2026-12-27.)
- R25.8 Until the whiteboard director exists, `weekly-scripts` keeps its schedule, writes and fact-checks scripts and opens the scripts PR, with no shot plan and no painting. No dispatch gives an approved script an old-look plan (`tests/test_weekly_text_only.py`).
- R25.9 The older renderers are gone from `main`, approved scripts still parse, and the parts the whiteboard uses keep their tests: `draw`, sprites, globe, the frame pool, `compose_toon`, painting for tracing (tests from p3i-retire-tests).
- R25.10 (owner, 2026-12-31) Camera zoom and real photos: a zoom happens only on a thing the narration names, centred on it, at most `BOARD_ZOOM_MAX`, with the thing's lettering inside the frame. A story whose source file names a photo (link, licence, credit, crop) shows it on a drawn easel, filled in tile by tile, whole, held at least `BOARD_PHOTO_HOLD_S` from the first tile, and never before the reveal if it hints at the answer. A photo with no stated terms stops the render. Both rules are in `docs/DESIGN.md`; the checks come from the director and layout tasks (tests not written yet).

**R26. Gemini voice and signature tune** (owner, 2026-12-27; plan `.harness/handoffs/p3i-voice-plan.md`, tests from p3i-voice-contracts). Must hold before gate G2.
- R26.1 The narration is voiced by Gemini TTS, voice `Iapetus`, in one request a video, sped up 1.25x on the whole track, with a thinking pause after the hook, after each question and before the reveal; no pause is longer than `GAP_CAP_S`, and a pause is cut only inside measured silence.
- R26.2 A failed request, a daily-quota answer, a silent or empty wav, or a transcription that misses, adds or changes words past the tolerance fails the run with the reason. There is no fallback voice and nothing is published that day.
- R26.3 `GEMINI_API_KEY` is held only by the voice step of a `voice` job in `render.yml` and `daily_publish.yml`; the render job stays keyless and renders the voice.wav it is handed (R16.2 holds with this one added job).
- R26.4 Forced alignment still gives one timing per script word on the sped-up voice.
- R26.5 The writer marks the reveal (`Scene.reveal`, at most one a script, never the first scene). Spoken text has no ellipsis, `<` or `>`.
- R26.6 The signature tune (docs/DESIGN.md "Music") sounds the same as `assets/music/signature.py` did, runs under every video and dips under the voice; the build-up and the music cut with the vibraphone chord follow the reveal mark, and a script without one gets the tune without them.
- R26.7 QA checks silence on the voice track and loudness of the final video at `LOUDNESS_LUFS` within `LOUDNESS_TOLERANCE_LU`.
- R26.8 The script length model (predicted seconds, word and syllable bounds) is re-measured on the new voice; approved scripts it refuses are listed for the owner.
- R26.9 Kokoro is removed after gate G2 (p3i-retire-kokoro).

> Review flow (2026-12-29): in R26.2 "nothing is published that day" reads "that script gets no video"; in
> R26.3 the voice job is in `render.yml` (p3i-voice-wire) and in the batch (p3i-batch), not `daily_publish.yml`.

**R27. Review flow: twice-weekly batch to private videos** (owner, 2026-12-29; plan `.harness/handoffs/p3i-review-flow-plan.md`, tests from p3i-batch-contracts and p3i-tiktok-contracts). Replaces R13, R14 and R16 when p3i-batch merges.
- R27.1 One `weekly-scripts` run (Wednesday and Saturday 06:00 UTC, and by hand) writes up to `SCRIPTS_PER_BATCH` (4) scripts, checks and plans them, and for each script that passes makes voice, tune and video and uploads it to YouTube as private. No person approves a script; no scripts pull request is opened for new scripts.
- R27.2 A script with a fact-check line that still fails after its one rewrite is left out: no voice, no video. The run summary lists every video made and every script left out with its reason.
- R27.3 Each script's paintings reach its keyless render as a run artifact. Every validated script is committed to `data/scripts/<id>.json` on the `ledger` branch by a job with the write token and no other secret, so its source counts as used. Source choice reads `queue/` on `main` and that folder; validation refuses an id already in either.
- R27.4 Never uploaded twice: an upload is claimed on the ledger first, bound to the run id and attempt; the upload refuses a claim from another run or attempt; a record with a video id is never changed; an unknown outcome keeps the claim and fails the run. The batch uploads only scripts it wrote in that run. Nothing uploads from `queue/approved/`; `pick.py` and `daily_publish.yml` are gone.
- R27.5 Scripts are voiced one at a time, at least `TTS_REQUEST_GAP_S` apart, retries included, so a run sends at most 3 TTS requests a minute and 8 a day.
- R27.6 One failed video (voice, render, QA or upload) does not stop the others of the run; the run goes red and GitHub emails the owner. "Re-run failed jobs" resumes a script whose voice, render or QA failed (nothing was claimed), from artifacts named per script and kept 3 days. A run with no unused source fails red with "sources exhausted".
- R27.7 TikTok (when `TIKTOK_ENABLED` is 'true'): after every YouTube record of the run, each uploaded video is sent as an inbox draft by one job that refreshes the token once and sends the drafts in turn, at most 4 a run; a draft refused at the pending cap is skipped; a TikTok failure never changes a YouTube record.
- R27.8 No job holds both a secret and a write token; the voice job alone holds `GEMINI_API_KEY`, the upload job alone the `youtube` environment, and every workflow passes the safety rules (R13.3).
- R27.9 Manual: the owner watches a batch's videos in YouTube Studio on the phone and publishes, schedules or deletes each with no other step (R17).

### Phase 3g: toon port (script side)

Rows locked by p3g-contracts-spec (2026-12-09), plan `.harness/handoffs/p3g-toon-port-plan.md` (owner decisions 2026-12-08). Render rows wait for p3g-contracts-render.

**R23. Toon spec.**
- R23.1 A script may carry a `cast` (at most `CAST_MAX` members, unique ids that start with a letter, prompts capped by `CAST_PROMPT_MAX_CHARS`); its scenes' toon fields are read by nothing (`ToonScene` was removed by p3i-scene-contracts). Every queued script without a cast still parses and is judged by the old rules until p3g-retire.
- R23.2 Validate refuses a member outside the cast, a cue that is not a word of its scene's narration (the hook for scene 1, the loop line for the last scene), a place not in `assets/geo/world.json`, and anything past the toon caps in constants.py.
- R23.3 Paint draws one sprite per cast member, `<script id>/<cast id>.jpg`, with `SPRITE_STYLE_PREFIX`; sprites and paintings share the per-batch Flux cap; the paint report appended to the PR body is capped at `PAINT_REPORT_MAX_CHARS`. Workflow A's open-pr accepts sprite names for a script the PR adds.
- R23.4 The writer asks for the cast and the toon fields in the same single Gemini call and cleans bad parts in code, never with another call. (2026-12-12, p3g-writer-retry: the prompt gives a per-scene word budget of `SCENE_WORDS` (23, raised from 20 the same day) for `TARGET_SCENES` scenes, so 80% of it plus the hook and loop line clears the 137-word floor; a retry sends the first rejection's reason, never the same prompt again.) The batch runs the exact check on counter, grid and headline numbers and matches a locate place in a cited fact; a miss drops that part with one flag per scene. The PR body shows the cast and one spec line per scene and stays under `PR_BODY_MAX_CHARS` with 4 scripts at every cap.
- R23.5 A `respec` dispatch of Workflow A gives at most `SCRIPTS_PER_BATCH` approved scripts with no cast a toon spec, in name order (sample-65s is skipped), changing nothing but `cast` and scene `visual.data`, and opens a `respec/<day>-<run id>` PR with their sprites. It is refused on the writer's Pacific quota days (Tuesday, Wednesday, Friday and Saturday; `RESPEC_BLOCKED_WEEKDAYS` on the Pacific date, with `GEMINI_QUOTA_LAG_HOURS`), and a run that respecs nothing fails. (2026-12-12, p3g-respec-guard: the UTC weekday check is replaced by this guard.) A second run on a merged first touches only what it changes. (2026-12-12: "painted" removed; a script with no cast is respecced whatever its template.)

### Phase 4: publishing (YouTube first)

> Review flow (owner, 2026-12-29): R14 and R16 are superseded by R27 when p3i-batch merges (no pick, no due
> dates, no daily job). R15 stays except R15.2's privacy, which becomes private. R16.2 to R16.4 carry over to
> the batch's claim, upload and record per script. R17 and R18 are reworded below.

Goal: Workflow B publishes one approved script a day to YouTube with the owner's PC off, at $0. Planned 2026-11-21 (`.harness/handoffs/p4-plan.md`); Instagram and TikTok are deferred to a Phase 4b if the owner accepts O5. Kept minimal: no in-upload retry, no try-next on QA failure, no alert channel beyond GitHub's failed-run email.

**R14. Pick.**
- R14.1 The next script is the oldest in `queue/approved/` whose `publish_after` is on or before today (UTC) and that has no record on the `ledger` branch (`data/published/`).
- R14.2 With nothing due, the run fails with "queue empty" (owner decision O6).
- R14.3 A record with no video id (an unconfirmed upload) stops the run and names the script; nothing is uploaded that day.

**R15. YouTube upload.**
- R15.1 Uses YouTube Data API v3 `videos.insert` (resumable) with the `youtube.upload` scope only, over the standard library.
- R15.2 Title, description (plus the fixed credit line, O3, and then a hashtag line: `#Shorts` plus up to 3 hashtags built from the tags) and tags come from the committed script; the hashtag line is built at publish time. Privacy public, made-for-kids false and the synthetic-media flag (O2) are always sent.
- R15.3 Credentials come only from the environment of the upload job and never appear in a log, message, artifact or commit. Redirects are refused and the upload session URL must be https on the allowed host.
- R15.4 A failure says whether any video bytes were sent.

**R16. Workflow B (`daily_publish.yml`).**
- R16.1 Runs daily in the 14:00 UTC slot and by hand; runs never overlap.
- R16.2 Jobs render (no secret, read-only), claim (write, no secret), upload (YouTube secrets, read-only) and record (write, no secret). No job holds both a secret and a write token, and every workflow file passes the safety rules (R13.3).
- R16.3 The claim is committed to the bot-only `ledger` branch before the upload and names the run id and attempt; the upload refuses a claim from another run or attempt. After the upload the record holds the video id; the script stays in `queue/approved/` unchanged and is never picked again. A claim whose upload sent nothing is released. A record with a video id is never changed or deleted by the workflow. Nothing in Workflow B pushes to `main`.
- R16.4 The upload job reads only the mp4 from the render artifact, extracted outside the checkout.

**R17. Manual first live run.** The owner adds the secrets (after O1) and dispatches Workflow B once: the video is public on the channel, carries the expected disclosure, and the record is on the `ledger` branch. Reworded for the review flow (2026-12-29): the owner dispatches the batch (`weekly-scripts`) once, on a day that is not a batch day in Pacific time; each video it makes is private on the channel with the expected disclosure and a ledger record with its id, and the owner switches one to public or scheduled in YouTube Studio.

**R18. Go-live** (leaving the schedule on unattended): threat model v4.1 signed off (done 2026-12-04); the Phase 4 Auditor report approved; O1 implemented; the `main` and `ledger` rulesets and the agent deny rules in place (P1-2); the hashed render install (P1-4 heavy half), the run binding (P4-1), the paid placement flag (F1) and the weekly audit (F7) merged; artifact and log retention set to 30 days or less (F8); cadence decided (done: 7 a week from two Workflow A runs of 4, refill about 16 sources every two weeks). From the review flow, "leaving the schedule on" means the batch schedule; the threat model sign-offs of p3i-voice-cso and p3i-cso (which covers the batch) join the list.

### Later phases

Requirements are written when each phase starts, from PLAN.md sections 5, 7 and 11.

## 5. Non-functional requirements

- Cost: $0. Free tiers only; a run fits comfortably in GitHub Actions free minutes (PLAN.md section 3).
- Run time: one video renders in under 15 minutes on `ubuntu-latest`, including dependency install from cache.
- Security: secrets live only in GitHub Actions secrets and never appear in logs, code or commits.
- Licensing: fonts, music and SFX are open-licence, each logged in `assets/LICENSES.md`.

## 6. Risks and flags

The main list is PLAN.md section 10. Added during kickoff:
- Kokoro is the only voice, so a Kokoro break stops the pipeline until fixed. Accepted for a CPU model with pinned weights. (From p3i-voice-wire the voice is Gemini TTS: a network call on a free daily limit not yet read, so an outage or a used-up limit costs that day's video. Accepted by the owner's fail-on-error rule.)
- stable-ts and Kokoro pull in torch. Install size and time on Actions need caching or the 15-minute target fails.
- Heavy tests (ffmpeg, torch, Kokoro) run only in CI, so tasks that need them can't pass Gate 1 without a GitHub repo, and each fix round waits on a CI run.

## 7. Decisions

Confirmed by the owner:
- 2026-11-15: PLAN.md is the product and HARNESS.md is the build process. Both are the source of truth.
- 2026-11-15: Model routing per HARNESS.md section 3 (Opus plans, writes tests and reviews; Sonnet implements; Haiku formats).
- 2026-11-15: Phase 1 runs at Harness Stage 0: manual sessions, one fresh session per task.
- 2026-11-15: Phase 1 task graph approved.
- 2026-11-15: Kokoro is the only voice. edge-tts is dropped (overrides PLAN.md sections 3 and 7).
- 2026-11-15: Voice package is the PyTorch `kokoro` package with misaki pronunciation, not `kokoro-onnx`. Owner's bar: no loss in voice or timing quality, it must sound human and the captions must sit on the speech with no lag. `kokoro-onnx` is only reconsidered if a side-by-side listen proves it equal. Weights are pinned to a Hugging Face revision and sha256 hashes.
- 2026-11-15: The owner is hands-off for Stage 0. An orchestrating Claude session launches each task session (in a visible window the owner can watch and type into), runs the gates and reviews, pushes, opens PRs and logs outcomes. The owner approves the contracts PR and merges PRs.
- 2026-11-15: Docs must stay aligned with the project automatically, through the harness rather than loops or scheduled agents (owner: "extremely important"). Four parts: a required Docs section in every handoff; Gate 2 checklist item 8 "Docs aligned"; a Haiku Scribe doc-sync session at every task close-out, with lessons and decisions written by the orchestrator; and a free, model-free CI check `tests/docs_check.py` (task p1-docs-check). Rejected: `/loop`, which dies with the session, and a scheduled cloud agent, which spends usage even when nothing changed.
- 2026-11-15: QA's 150 ms speech-rate rule is replaced by alignment sanity checks (R3.2).
- 2026-11-15: Heavy tests run in CI only, never locally.
- 2026-11-15: Main stays green with a locked, task-aware `tests/conftest.py` driven by `.harness/status.yaml`.
- 2026-11-15: The deviations from HARNESS.md listed under "Assumed by Claude" below are accepted.
- 2026-11-15: PLAN.md updated for Kokoro-only voice, the alignment QA rule and the Phase 1 contract files.
- 2026-11-15: The "Office / dashboard" in HARNESS.md sections 6b and 10b is the owner's general-purpose tool, not part of this project. Nothing is built for it here.
- 2026-11-15: Code lives in the GitHub repo `nan3r0/Machine`, default branch `main`. It was private at first and is public for now (O1 option (b), 2026-11-21).
- 2026-11-15: Everything must be completely free. Free tiers only, and no payment method on any account (GitHub, Google Cloud, Meta, TikTok, Cloudflare), so nothing can ever bill.
- 2026-11-15: Platform research applied to PLAN.md. Sources: developers.google.com/youtube (v3 quota, videos.insert, revision history, Analytics metrics), support.google.com/cloud (OAuth testing and verification), aistudio.google.com/docs (Gemini pricing, rate limits, structured output), developers.facebook.com/docs/instagram-platform (content publishing, token refresh), developers.tiktok.com (Content Posting API, updated 2026-08-04), developers.cloudflare.com/workers-ai (pricing, updated 2026-11-12), docs.github.com (Actions billing), Pexels and Pixabay API docs and licences.
  - YouTube: no audit needed for public uploads since 2 Nov 2026; uploads use their own quota (1 unit each, 100/day). OAuth consent screen "In production" as a personal unverified app.
  - Gemini: strongest free model writes scripts, Flash-Lite runs the meaning check (one call per script), large batches spread over several days.
  - Instagram: Facebook Login for Business with resumable upload, so no public video hosting. Weekly scheduled token refresh (60-day tokens) writing back to GitHub Secrets with a fine-grained token.
  - TikTok: inbox upload needs only `video.upload` scope approval; one tap per video, at most 5 drafts pending.
  - Analytics: engaged views, average percentage viewed and retention for Shorts, pulled at days 3 and 7 (no swipe-away metric; 48–72 h lag).
  - Images: Flux output fitted to 9:16 over a blurred fill. Pexels clips credited in the description.
- 2026-11-16: Every video, on every platform, targets about 65 s once the pipeline is live (about 175 words, accepted 62 to 90 s, mandatory curiosity reset at about 25 to 30 s). The Retention format stays in code and tests but is not used by default. PLAN.md sections 4, 7, 11 and 12 updated. (Retention part superseded by the 2026-11-16 over-a-minute entry below.)
- 2026-11-16: Delivery is slower, darker and mysterious to build suspense, while videos stay about 65 s. Voice speed 0.9, about 150 wpm, so the 65 s format is about 160 words (accepted 156 to 225) and the Retention format 70 to 112 words (superseded below: 144 wpm, 149 to 216 words, Retention removed). A darker Kokoro voice and background music are deferred. Tone rules in PLAN.md section 4.
- 2026-11-16: Speech rate set to the measured 144 wpm (167 words in 69.5 s, render run 43873059742), so the 65 s format accepts 149 to 216 words (62 and 90 s at 144 wpm, rounded inwards). A 225-word script would have run about 94 s. The numbers private to compose.py and qa.py move to constants.py, and compose's FFmpeg calls get a 600 s timeout (task p1-constants-timeout).
- 2026-11-16: The only hard length rule is that every video runs over a minute; 65 s is a target, not a requirement. QA keeps the 62 to 90 s range (62 s lower bound, 90 s cap). The Retention format (25 to 45 s, 70 to 112 words) is removed from code, tests, PLAN.md and spec.md: it was unused, and QA's word-count switch let a short script pass against 25 to 45 s, breaking the over-a-minute rule. QA now checks every video against 62 to 90 s whatever its word count. The 40 s sample is deleted and the golden render uses the 65 s sample. This closes the open Retention word range question.
- 2026-11-16: Golden render frames cover the whole video: 1 to 60 s every 10 s (below the 62 s QA minimum, so they fit every passing video) plus one frame 0.5 s before the end, through one helper shared by the heavy test and render.yml (task p1-golden-65s). They are frames for visual review, not reference images: nothing is committed or pixel-compared, because ffmpeg, libass and x264 come unpinned from apt and CPU torch is not bit-exact, so a diff would be flaky.
- 2026-11-15: Niche is "Solved Internet & Everyday Mysteries", with the content rules in PLAN.md section 4 (sourced resolutions only, no private individuals, no graphic violence). Proposed by Claude, pending owner OK: the rules themselves.

- 2026-11-16: Phase 2 owner decisions (defaults from `.harness/handoffs/architect-p2-plan.md`):
  - D2: Workflow A writes into `queue/approved/` on its PR branch; merging is approval. No `queue/pending/`, no `on_merge_approve.yml`.
  - D3: The queue files are the ledger (approved and published). No `data/used_facts.json`. `queue/published/` is append-only.
  - D4: Hand-curated `sources/` only. NotebookLM or a Gemini notebook may be used by hand to help refill sources; no API and no task for it.
  - D5: Writer `gemini-3.8-flash`, checker `gemini-3.5-flash-lite` (different models; no `gemini-2.5-*` and no preview model). Ids live only in `pipeline/constants.py`. The checker runs at temperature 0 and every verdict names its supporting fact id. At most 14 writer and 14 checker calls per batch (8 and 8 since the 2026-12-04 batch split).
  - D6: No URLs in any published field; title 100 characters, description 1000, at most 10 tags of 30 characters and 500 in total. The 65 s sample keeps its NOAA credit by name only.
  - D7: Phase 2 runs at Stage 0; Loom is built later.
  - D8: Deferred: vacation-mode count, fallback text provider, `hook_stats.json` input, a `script/prompts/` folder.
  - D1 (CSO P1-1, where the Gemini key lives), decided 2026-11-18: option (c). `GEMINI_API_KEY` is a repo secret in this repo, added by the owner on 2026-11-18 from a new AI Studio project with no billing, the key restricted to the Gemini API. Accepted because the key's damage is capped at its free quota; option (a) or (b) is still decided before Phase 4 adds publishing tokens. Condition (CSO P2-1): the key must not reach an unpinned install, so Workflow A does not run, by hand or on its Sunday schedule, until p2-weekly-hardening has merged; the owner disables the workflow until then.
- 2026-11-18: The owner approved CSO P2-1 to P2-6 (`.harness/handoffs/p2-cso.md`). They become tasks p2-validate-urls, p2-gemini-redirects and p2-weekly-hardening, which run before the first live Workflow A run and before the phase-end reviews (R13.7). Gemini call caps count logical calls; each can make up to 2 HTTP requests (spec.md section 4).

Research for the Phase 2 plan, 2026-11-16 (Architect; facts, not decisions):
- GitHub, docs.github.com "Deployments and environments" (Actions reference): "If you are using GitHub Free, environment secrets are only available in public repositories"; deployment branch and tag rules in private repositories need GitHub Pro or Team; required reviewers and wait timers are public-repo only on Free, Pro and Team. So CSO P1-1 option (b), environment secrets with a `main`-only rule, is not available in this private repo at $0. The rulesets page names only Team and Enterprise for private repositories.
- GitHub, docs.github.com "GITHUB_TOKEN": pushes made with `GITHUB_TOKEN` start no new workflow runs, and `pull_request` runs on a PR it opens wait for a user with write access to approve them. So Workflow A must validate scripts before it opens the PR; CI runs only on the owner's own edit commits.
- Gemini, aistudio.google.com/docs (pricing, rate limits, structured output): REST endpoint `https://generativelanguage.googleapis.com/v1beta/interactions`, key in the `x-goog-api-key` header, JSON output through `response_format` (`mime_type: application/json` plus a JSON Schema). `minLength` and `maxLength` in that schema are ignored, so field caps are checked in code. `gemini-2.5-flash` and `gemini-2.5-pro` are marked deprecated, routing to other models on 2026-12-01. The rate-limit page lists free figures for one model only and points to the AI Studio dashboard for real values, so the writer and checker model ids and their daily limits come from the owner's dashboard (open question below). Free-tier content may be used to improve Google's products.
- Gemini Interactions API, aistudio.google.com/api-reference/interactions-api and docs/structured-output, read 2026-11-16 for p2-contracts: `response_format` is a top-level request field (`{"type": "text", "mime_type": "application/json", "schema": {...}}`); the structured-output curl examples send an `Api-Revision: 2026-05-20` header, which the reference page does not mention. The response holds `status` (`completed` when done) and `steps[]`; the model's text is in the `model_output` step's `content[]` parts of type `text`. Temperature is named only in the overview ("`generation_config` ... including `thinking_level`, `temperature`"); the reference's `GenerationConfig` block does not list it, so `generation_config.temperature` is unconfirmed until the first live call. No HTTP error body is documented.

Research for Phase 3h, 2026-12-18 (Architect, p3h-quota-research; facts, not decisions):
- Gemini rate limits, aistudio.google.com/docs/rate-limits (`ai.google.dev/gemini-api/docs/rate-limits` now 301s there; no last-updated date shown): limits are per project, not per key; RPD resets at midnight Pacific; "Specified rate limits are not guaranteed and actual capacity may vary"; real values are on the logged-in AI Studio dashboard (aistudio.google.com/rate-limit). The free table lists only Transcribe, Live and Decision models. It gives no free RPM, TPM or RPD for `gemini-3.8-flash` or `gemini-3.5-flash-lite`; both appear only in the Batch enqueued-token tables (paid tiers). The writer's 20 a day is still the only figure, measured from the 429 of 2026-11-23.
- Model pages, aistudio.google.com/docs/models/gemini-3.8-flash (updated September 2026) and /gemini-3.5-flash-lite (updated July 2026): both stable, input text, image, video, audio and PDF, output text, 1,048,576 input and 65,536 output tokens, structured outputs and thinking supported, standard input and output free of charge. 3.8 Flash takes thinking low, medium or high only.
- Image input, aistudio.google.com/docs/image-understanding: at most 3,600 images per request; inline data limits the whole request (text, system instructions, inline bytes) to 20 MB; PNG, JPEG, WEBP, HEIC, HEIF. In the Interactions API an image is an `input` item `{"type": "image", "data": <base64>, "mime_type": ...}` (or a `uri`). That page's older scheme (258 tokens up to 384 px, else 768 px tiles at 258 each) is replaced on Gemini 3 by media resolution.
- Media resolution, aistudio.google.com/docs/media-resolution: per item, field `resolution` in the Interactions examples. Gemini 3 caps per image: unspecified (default) 1120 tokens, `low` 280, `medium` 560, `high` 1120, `ultra_high` 2240 (per item only).
- Consequence for Phase 3h (detail in `.harness/handoffs/p3h-plan.md`, Quota): one critic request with all frames fits; the director does not fit on the writer model; the checker's and any director model's daily limits must come from the dashboard before p3h-contracts.

Assumed by Claude (owner can overrule):
- 2026-11-15: The hook learns the current task from the `LOOM_TASK` environment variable set at launch, not from a file the agent could edit.
- 2026-11-15: Phase 1 background is a solid colour. Visual templates wait for Phase 3.
- 2026-11-15: Contracts are two locked files, `pipeline/schema.py` and `pipeline/constants.py`, plus signature stubs that p1-contracts writes in each module. No Protocols, since each step has one implementation. `pipeline/render_one.py` is added as the entry point.
- 2026-11-15: HARNESS.md section 6b calls every specialist read-only, but the CSO must update `docs/threat-model.md`. The CSO agent gets Edit and Write, limited to that one file through its task's `paths_allowed`.
- 2026-11-15: The QA Lead stays read-only. It proposes missing tests in its handoff, and the Test Author writes them as a new locked-test task, instead of the QA Lead writing tests itself as section 6b suggests.
- 2026-11-15: semgrep, gitleaks, actionlint and mutmut run in CI only (no `make` or native Windows support locally), so Gate 1 is "free" but not "instant" for those tools.
- 2026-11-15: The weekly scheduled audit workflow (section 6b) is not built in Phase 1. The phase-end Auditor covers Phase 1. The weekly workflow was planned for Phase 4, before go-live, and is built in Phase 4b (`weekly_audit.yml`, decision F7, 2026-11-22).
- 2026-11-15: Usage-limit message fixtures (HARNESS.md section 10b) go in `.harness/tests/fixtures/limit_messages/`, not `tests/fixtures/`, because the parser is harness code and `tests/**` is locked.
- 2026-11-15: The contracts task also owns tooling (`pyproject.toml`, requirements, CI), so no implementer can change pins or gates.
- 2026-11-15: Tests needing ffmpeg or torch carry a `heavy` marker, skip locally when the tool is missing, and always run in CI.
- 2026-11-15: Code targets Python 3.11+ (owner's machine has 3.11); CI runs 3.12.
- 2026-11-16: The owner approved the Phase 1 Auditor report (R7.6). No Phase 1 blockers. A1 to A3 and CSO P1-2, P1-4, P1-5 are Phase 4 pre-go-live items; CSO P1-1, P1-3 and P1-6 are Phase 2 entry items. Phase 1 is closed once main CI is green.
- 2026-11-21: The owner approved the Phase 2 Auditor report (R13.6) and signed off threat model version 2. Still open: enable weekly-scripts and run it once by hand (R13.5).
- 2026-11-22: The owner approved the Phase 4 Auditor report (`.harness/handoffs/p4-audit.md`) and decided O1 to O8 as the Architect's defaults: O1 option (b) (repo public for now, YouTube tokens as environment secrets with a main-only rule), O2 `containsSyntheticMedia` true, O3 the default credit line, O4 to O8 their defaults (YouTube only, a red run is the alert, first video `sample-65s`, CI minutes by discipline).
- 2026-11-22: O3 consent recorded: the owner accepts the fixed credit line in every description. F4 rewording: the line reads "Sources: Wikipedia (CC BY-SA 4.0) or public records. Narrated with a synthetic voice." because some facts come from public records such as NOAA.
- 2026-11-22: F1 accepted. Every `videos.insert` sends `paidProductPlacementDetails.hasPaidProductPlacement = false` from a constant (`YOUTUBE_PAID_PRODUCT_PLACEMENT`), together with a check that the access token holds only printable ASCII characters before it is masked. Evidence, checked 2026-11-22: the [videos.insert reference](https://developers.google.com/youtube/v3/docs/videos/insert) lists `paidProductPlacementDetails` among the accepted `part` names but not in its list of settable properties. The [revision history](https://developers.google.com/youtube/v3/revision_history) entry of 2026-11-16 says `hasPaidProductPlacement` no longer defaults to false and must be set to `false` explicitly to declare no paid placement. R17 is the live confirmation.
- 2026-11-22: F3 accepted: the channel never links the repo. F6: `sources/cottingley-fairies.yaml` is dropped. F7: the weekly audit is built (`weekly_audit.yml`). F9 accepted: video ids stay in the ledger. F10 accepted: the project is a personal tool, so no public privacy policy is published.
- 2026-11-22: Cadence stays 7 videos a week (the Phase 4 review follow-ups T7 and N2 are dropped). The sources last about two weeks, so the owner adds about 14 new `sources/*.yaml` every second weekend (`docs/runbook.md`).
- 2026-11-22: Ledger branch decision (CSO P1-2): the claim and the record live on a bot-only orphan branch `ledger`, not on `main`. No ruleset bypass for `github-actions[bot]`, because a bypass would let any workflow with `contents: write` push code that reaches the YouTube token. Approved scripts therefore stay in `queue/approved/` and nothing moves to `queue/published/`. The `main` ruleset requires a pull request and the `check` status.
- 2026-11-22: The record job checks `run_id` only; the upload job checks `run_id` and `run_attempt`. If the upload succeeded and only the record job failed, a re-run of just that job can still finish the record, and the duplicate-upload risk sits in the upload job, which refuses another attempt. The upload guards still fail without writing `sent=false`.
- 2026-11-22: API facts, read on Google's and GitHub's pages: since 2026-11-02 YouTube needs no API audit for public uploads from an unverified project ([revision history](https://developers.google.com/youtube/v3/revision_history)); since 2026-11-16 `hasPaidProductPlacement` no longer defaults to false (same page). `github.run_id` does not change on a re-run and `github.run_attempt` starts at 1 and increments ([contexts reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)). Whether "re-run failed jobs" counts as a re-run is confirmed live the first time it happens; the runbook says not to do it on purpose.
- 2026-11-22: The P1-4 lock method adds no new tool: `pip download` plus `pip hash`, as `requirements-generate.txt` already does. `requirements-render-torch.txt` and `requirements-render.txt` serve the daily render job and `render.yml`; `ci.yml` keeps its unhashed install because it holds no secret and publishes nothing. Its `lock-resolve` job resolves the render and generate locks on every push and PR (a dry run; only torch is really installed).
- 2026-11-25: The owner approved the Phase 3 plan (`.harness/handoffs/p3-plan.md`) with its defaults: D1 (character and flat sets first, Flux later behind the same layer interface), D2 (captions in the lower half, the host above them), D3 (no new drawing package), D4 (an unbacked data value is flagged and the card becomes a story scene), D5 (`map` is a place card), D6 (hold the first Workflow A run until M2), D7 (go-live waits for slice 1, not Flux), D10 (b-roll deferred out of Phase 3), D11 (captions keep the script's case), D12 (one original host, poses talk, wave, point, surprised, think, shrug), D13 (sets night_street, desert_rail, lamp_room, shore_night, forest, archive). D8 and D9 wait for slice 2.
- 2026-11-25: Method A chosen after p3-spike: sets, host and cards are libass events in one `scenes.ass` (64 s render for 70 s of video against 140 s for PNG layers, and smoother).
- 2026-11-26: The owner approved the host still sheet (`assets/character/host.yaml`) and made the host the channel mascot: every video opens with the host saying the hook on one generic backdrop (no house set), fades into the story scenes, and ends with a short host outro. The intro and outro reuse the hook and loop line, so the schema does not change; a long hook or loop line keeps its words and the next story scene shows for the rest.
- 2026-11-28: The voice is the deep male `bm_lewis` at speed 0.9 (owner gate G1, p3c-voice-samples spike). Its measured 147 wpm makes the word range 152 to 220 and the target 159. Kokoro paces by syllables, so the length decision moves from the word count to the predicted seconds (syllables at 275.9 a minute plus 0.212 s per full stop) inside 62 to 90 s; the word range stays as a size cap (task p3c-contracts-voice, built by p3c-syllables). Supersedes the 144 wpm entry of 2026-11-16.
- 2026-12-01: The voice is the deep male `am_liam` (lang code `a`, American English) at speed 0.75 (owner gate G1b, p3c-voice-liam spike), replacing `bm_lewis`. Its measured 148 wpm makes the word range 153 to 222 and the target 160. Its fitted full-stop pause came out negative (-0.149 s), so the pause is locked at 0 and the predicted seconds are syllables at 253.5 a minute (largest residual 3.34 s); syllable guide 262 to 380, target 275 (task p3c-contracts-voice-liam). Supersedes the 2026-11-28 entry.
- 2026-11-28: Owner gate G2 (p3c-render-spike): Ken Burns K1 (upscale 4 times, then zoompan), F1 centre crop to 9:16, T1 xfade zoomin at 0.5 s, and `FLUX_STYLE_PREFIX` as worded. The ring overlay and boxed overlays are rejected.
- 2026-12-01: Owner gate G2b (p3c-motion-spike, run 46175815740): paintings with Ken Burns and zoom transitions are the painted baseline; C1 chained camera with surge easing and end zoom 1.25; motion layers M1 fog, M2 ripples (chosen per scene) and M3 particles (snow, dust, bubbles), picked per scene by the writer as `motion`; the overlay number in the top zone (O1, the prompt leaves "empty open sky filling the upper third of the picture"); the fog reveal for a percent (O2). Every painted script chains. Re-plan of the same day: "chart" and "steps" scripts become diagram videos and "story" and "map" stay painted, so sample-65s moves to "story". Locked in p3c-contracts-script (R19c, R21c).
- 2026-12-01, proposed by p3c-contracts-script, owner to confirm: image prompts are not shown in the weekly PR body. Seven scripts of eight 300-character prompts do not fit `PR_BODY_MAX_CHARS` on top of the Phase 2 worst case; the prompts stay reviewable in the committed queue JSON next to the paintings. Changes the p3c-plan "Script writer" line.
- 2026-12-01: Owner gate G6 (p3c-diagram-spike): palette D3 (dark teal, cream lines, amber accent), the current caption style, one look per video, no particles, and the "title" kind dropped, so the kinds are counter, percent, compare and steps. Consequences locked in p3c-contracts-diagram-script (R19d, R21d): with no title to fall back to, an exact-check miss drops the scene's diagram (a steps value miss drops only the values); the misses of a script make one Flag, because one per scene would overflow the PR body; labels are written in sentence case, because the exact check reads capitalised words as names; the summed diagram text cap is 280.
- 2026-12-02: Owner decision: diagram scenes show each scene's `on_screen_text` as a statement line across the top, as in the approved D3 frames. Locked in p3c-contracts-diagram-render (R20d.1, R20d.3): a separate `diagram.statement_events` per scene, so scene 1 and scenes holding the diagram before them show their own statement; `DIAGRAM_AREA` moves down to start at y 460 under the statement zone.
- 2026-12-03: Owner signed off threat model v4 (p3c-cso), which replaces the pending v3.1 sign-off as a go-live gate. P3c-1 (chart and steps `on_screen_text` drawn on screen but not shown in the PR body, not fact-checked, not capped) is fixed before go-live; P3c-2 to P3c-7 go to the backlog.
- 2026-12-03: Owner approved the p3c-audit report. The Cloudflare account has no payment method, so the Workers AI free plan errors at its daily limit instead of billing. The YouTube inauthentic-content risk is accepted for now: keep 3 to 4 videos a week until monetisation is approved, and after go-live rotate the painting style per video and mix scene types (backlog). Future paintings are recorded by one standing paragraph in `assets/LICENSES.md` (option a), not per-image rows.
- 2026-12-03: Owner decisions from the M1b visual QA of diagram-demo: (a) a diagram-script scene with no diagram shows its statement large and centred in `DIAGRAM_AREA`; (b) a scene with no diagram key clears the previous diagram instead of holding it (replaces the 2026-12-01 hold rule); (c) units and value suffixes keep their written case, labels are not upper-cased over them; (d) a compare diagram uses one unit across its items, and validate rejects mixed units.
- 2026-12-03: The P3c-1 fix and decisions (a) to (d) above are planned in `.harness/handoffs/p3c-diagram-fixes-plan.md`. The statement line is shown in the PR body, capped at `ON_SCREEN_TEXT_MAX_CHARS` (40), and shares `DIAGRAM_TEXT_MAX_CHARS` (raised to 320) with the labels and values. Its numbers get the exact check; its words are not checked, because a title-case line would read as names (p3c-statement-check). Decisions (a) to (d) are task p3c-diagram-scenes, except the one-unit compare rule, which is in p3c-statement-check. R19d.2 to R19d.4, R20d.1, R20d.3, R21d.2 and R21d.3 changed.
- 2026-12-04: Owner signed off threat model v4.1 (P3c-1 closed by p3c-statement-check, #270), which replaces the v4 sign-off as the go-live gate.
- 2026-12-04: Owner approved the rewrite of R22.3 (M2 pass line) after p3c-phase-review F2; R19.3, R21.2 and R22.2 updated to the painted and diagram paths.
- 2026-12-04: Owner set the cadence to one video a day, 7 a week, matching R18 (p3c-phase-review F1; `SCRIPTS_PER_BATCH` became 4 the same day, see below). This replaces the 2026-12-03 p3c-audit advice to keep 3 to 4 a week until monetisation; the YouTube inauthentic-content risk stays accepted, with painting style rotation and mixed scene types after go-live (backlog).
- 2026-12-04: Owner chose two Workflow A runs a week, 4 scripts each (Wednesday and Saturday 06:00 UTC, about 3 days ahead of use), to fit the writer's free limit of 20 requests a day; 8 scripts a week against 7 published builds a small buffer. Planned as p4e-batch-split (`.harness/handoffs/p4e-batch-split-plan.md`). Assumed by Claude (owner can overrule): a batch's first script is due 3 days after its run, and each scripts PR is merged or closed before the next run, since a run cannot see an unmerged PR's scripts.
- 2026-12-05: Owner accepted the M1 and M1b renders as the evidence for PLAN.md section 11's Phase 3 done-when line: sample-65s (run 47336044746), paint-demo (run 47336099195) and diagram-demo (run 47346241028).
- 2026-12-05: Owner reworded R13.5 and PLAN.md section 11's Phase 2 done-when line (Architect ruling): a batch writes up to `SCRIPTS_PER_BATCH` scripts and flags any it leaves out, so run 47451416305 (3 of 4, blc1 left out for short narration, scripts PR #286) meets the count. R13.5 still needs the owner to confirm PR #286's flags read well on the GitHub mobile app.
- 2026-12-05: Owner watched the M1 mp4s (sample-65s run 47336044746, paint-demo run 47336099195): voice and text approved, motion rejected because the paintings read as still images. Measured: the chained camera pushes 1.0 to 1.25 over shots of about 12 s, slowest mid-shot (about 6 px/s at the frame edge), and consecutive frames differ by 0.2 to 1.2 of 255. R22.2 is not met and Phase 3 stays open.
- 2026-12-05: Owner retired stock b-roll (Pexels and Pixabay), which D10 had deferred: real footage clashes with the painted look, paintings and diagrams cover every script type, and it would add an API key and a credit line per video. PLAN.md no longer lists it.
- 2026-12-05: Owner confirmed the flags of scripts PR #286 read well on the GitHub mobile app, so R13.5 is met under its reworded text (run 47451416305). Phase 2 is closed.
- 2026-12-05: Owner goal for Phase 6: use the daily shorts (TikTok and YouTube Shorts) to build an audience, then publish standalone long-form YouTube videos of 10 minutes or more, one story per video, written and animated as a deep dive, not compilations of shorts. To plan in Phase 6: a long video is about 9 times a short in voice, render time and Flux drawings and needs several writer calls, so the cadence (likely weekly) must fit the free limits.
- 2026-12-07: Owner approved sentence pauses: Kokoro ran a question straight into the next sentence, so the voice speaks each sentence on its own and adds 0.35 s of silence after it, 0.6 s after a `?` or `!`, none after the last (starting values; the owner picks by ear in p3e-pause-audition). The predicted length adds the same pauses (plan `.harness/handoffs/p3e-pauses-plan.md`).
- 2026-12-07: Owner gate P1: pause pair A, 0.25 s after a sentence and 0.45 s after a `?` or `!`, inserted in full as heard in the audition. Kokoro leaves up to 0.70 s of its own at a sentence end and about 1 to 1.09 s where it splits its output, so a pause on top of the latter reached QA's 1.5 s silence limit (blood-falls, 1.54 s). The owner approved a cap: the whole gap at a cut is cut back to 1.2 s (`GAP_CAP_S`), which in the audition touched only those 13 of 135 pauses. Re-measured: 132 wpm, words 137 to 198 with target 143, syllables at 249.6 a minute plus the pauses (largest error 4.7 s, 5.6 %), syllable guide 241 to 349, target 253 (task p3e-pause-numbers; code in p3e-pause-gap). Supersedes the 2026-12-01 rate numbers.
- 2026-12-08: Owner approved hook rules and the loop line into the hook (backlog item of 2026-12-07, widened 2026-12-08). New scripts only: the writer rejects a loop line that ends a sentence; a hook over 8 spoken words (`HOOK_MAX_WORDS`) is flagged in the approval PR, not dropped, because a drop spends writer calls under the free daily Gemini limit and loses a video over a judgement call the owner can fix in the PR. The hook states its claim flatly with no hedge ("supposedly"); the loop line can carry the framing ("Yet it all began when people believed that"), so the flat hook reads as the belief on replay. Hedges stay prompt guidance, not a word-list check. Plan `.harness/handoffs/p4f-loop-line-plan.md`.
- 2026-12-26: Owner chose the whiteboard style B9 (reference `spike/toon/b9/sample.py` on branch `spike/b9-sample`) for every video, in place of the flat cartoon shot library: one take with zooms and no hard cut, the cartoon figure always moving, a calendar that draws itself, a globe with no added marks, detailed scenery, numbers drawn in full, nothing over the caption, no hand edits. The channel's name, dailymysteriesexplained, is printed on the figure's shirt and on props, inside the scene and not as an overlay. The rules are in `docs/DESIGN.md`. Later the same day: scrap the old look now, do not wait for gate G3. `weekly-scripts` stays on and only writes and checks scripts; the old renderers go before the new one is built, so no video can be rendered in between.
- 2026-12-27: Owner chose the voice and the music, both on every video: Gemini TTS `Iapetus` sped up 1.25x with thinking pauses of about 1.2 s, and the signature tune made by `assets/music/signature.py` (docs/DESIGN.md "Voice and pacing", "Music"). A voice error fails the run; there is no fallback.
- 2026-12-28: Plan for that build (p3i-voice-plan): the writer marks only the reveal, and code adds the pauses after the hook and questions and before the reveal; the key sits in a separate `voice` job so the render keeps no secret; the spoken words are checked by transcription, since alignment hides a skipped word; the tune is mixed into the voice before compose, so the existing loudness passes measure the real mix; the length model is re-measured on the new voice; Kokoro goes after gate G2. Tasks p3i-voice-measure to p3i-retire-kokoro, R26.
- 2026-12-29: Owner: one review only, of the finished video, as hands off as possible. Twice a week the pipeline writes the scripts, runs its checks, makes voice, music and video for each and uploads them to YouTube as private (plus a TikTok inbox draft if TikTok works); the owner watches on the phone and publishes, schedules or deletes in YouTube Studio. No script approval, no daily upload job, no stored video backlog; the spare days are private videos on YouTube. This supersedes D2 (merging a scripts PR is the approval), the daily Workflow B (R14, R16), vacation mode and O-TT1 (a refused TikTok draft is skipped). Plan `.harness/handoffs/p3i-review-flow-plan.md`, tasks p3i-batch-contracts and p3i-batch, R27.
- 2026-12-29, proposed by p3i-review-flow-plan, owner can overrule: a fact-check line that still fails leaves its script out (it was kept with a flag for the owner); scripts are kept on the `ledger` branch, not `main`, because a bot cannot merge to `main` unattended; Instagram stays deferred, because its API publish is public at once; `SCRIPTS_PER_BATCH` stays 4, the most the free TTS limit (10 a day) and the writer limit (20 a day) allow with retries.

## 8. Open questions

- **[Decision needed]** Average view duration target for 65 s videos (PLAN.md section 12), to be set by the owner after the first 30 days of data.
- Decided 2026-11-22: `sources/` is refilled by hand every second weekend, about 14 new files by PR (`docs/runbook.md`). There are 14 seeded sources.
- To verify in Phase 4: one test upload confirms an unaudited YouTube project's uploads go public. Answered on paper 2026-11-21: the `videos.insert` reference says "Videos uploaded from unverified API projects are not restricted to private viewing mode"; R17 confirms it live. `publishAt` is not used in Phase 4.
- Decided 2026-11-21 and 2026-11-22: O1 to O8 in `.harness/handoffs/p4-plan.md` (see section 7).
- To verify in Phase 2: Gemini free-tier limits for the chosen models in the owner's AI Studio dashboard (published figures come from third parties). Each model's free daily limit must cover 28 requests, since a run can make up to 28 HTTP requests per model (CSO P2-6). Still open 2026-12-18: the docs publish no free limit for either model (section 7, "Research for Phase 3h"); Phase 3h adds the critic and a director model to the count.
- Answered 2026-12-29 (owner's screenshot): the TTS free limit is 3 requests a minute, 10,000 tokens a minute and 10 a day, reset at midnight Pacific.
- **[Owner]** Pause the `weekly-scripts` schedule until p3i-batch merges? Each run until then opens a scripts PR the new flow will not read (review flow plan, "Owner").
- **[Owner]** Yield: past runs wrote 3 of 4 and 2 of 4 scripts, before any director, critic or voice failure. At that rate two batches give about 5 videos a week, short of 7. Revisit after the first batches (review flow plan).
