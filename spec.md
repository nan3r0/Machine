# Shorts Pipeline: Technical Spec

Tool choices and their free limits are in PLAN.md section 3. This file holds what code needs to agree on.

## 1. Stack

- Python 3.11+ (CI runs 3.12 on `ubuntu-latest`).
- GitHub Actions for all scheduled and manual runs.
- FFmpeg (apt package on the runner) for render, probe, loudness and silence detection.
- pytest for tests, ruff for lint, mypy `--strict` for types on `pipeline/`.

## 2. Project layout

Follows PLAN.md section 9. Phase 1 adds:

```
pipeline/schema.py        # Pydantic models (locked contract)
pipeline/constants.py     # render and QA numbers (locked contract)
pipeline/render_one.py    # entry point: one script JSON to final.mp4
tests/conftest.py         # task-aware test selection (locked)
tests/                    # mirrors pipeline/, plus tests/fixtures/
.harness/status.yaml      # tasks that passed all gates; edited by the owner only
.harness/  .claude/       # build harness, see HARNESS.md section 11
```

Phase 2 adds (stubs with docstring contracts from p2-contracts; `factcheck/normalise.py` and `exact.py` done):

```
pipeline/factcheck/normalise.py, exact.py   # exact layer: numbers and proper nouns
pipeline/factcheck/semantic.py              # meaning layer: one checker call per script
pipeline/script/validate.py                 # publishable-field and word-count checks
pipeline/script/gemini.py                   # the only file that talks to Gemini
pipeline/script/sources.py, generate.py     # pick unused sources, write a script
pipeline/script/prompt_data.py              # shared untrusted-text cleaning and delimiters for prompts
pipeline/script/batch.py                    # entry point of Workflow A
sources/<slug>.yaml                         # hand-curated facts, one solved mystery each
.github/workflows/weekly_scripts.yml        # Workflow A
```

Phase 3 (built as Phase 3c) adds:

```
pipeline/visuals/sets.py, art.py            # flat set fallback layers and the set art loader
pipeline/visuals/ass_kit.py                 # shared libass drawing and text events
pipeline/visuals/flux_cf.py                 # the only file that talks to Cloudflare Workers AI
pipeline/visuals/paint.py                   # entry point of Workflow A's paint job
assets/sets/<id>.yaml                       # flat set art
pipeline/visuals/board/                     # whiteboard look (Phase 3i): types, ink, camera, trace, the library; layout, checks and render follow
queue/images/<script id>/<scene>.jpg        # committed paintings (IMAGES_DIR), scene 1-based
queue/images/<script id>/<cast id>.jpg      # committed cast sprites of a toon script (Phase 3g)
```

Phase 4 and 4b add:

```
pipeline/publish/pick.py                    # the next due approved script, using the records on the ledger branch
pipeline/publish/youtube.py                 # the only file that talks to YouTube (resumable videos.insert)
.github/workflows/daily_publish.yml         # Workflow B: render, claim, upload, record
.github/workflows/weekly_audit.yml          # pip-audit and licence check, read-only, no secret
requirements-render-torch.txt               # hashed torch and torchaudio for the render jobs
requirements-render.txt                     # hashed everything else the render jobs install
docs/runbook.md                             # owner runbook for Workflow B
```

Import rule: `schema` and `constants` import nothing from `pipeline`. Modules under `voice/` and `render/` import only those two and never each other; the one exception is `render/compose.py`, which takes the `Shot` and `Reveal` types from `visuals/router.py`. Modules under `visuals/` import the contracts, each other in one direction, and `render/captions_ass.py` for text escaping. `render_one.py` is the only file that wires the render steps together. Details in architecture.md section 2.

## 3. Data model

**Script** (one JSON file per video, PLAN.md section 7): `id`, `topic`, `template` (`chart | map | steps | story`), `hook`, `scenes[]`, `loop_line`, `title`, `description`, `tags[]`, `platforms[]`, `publish_after` (ISO date). Each scene has `narration`, `on_screen_text`, `visual` (`type`, `data`) and `source_fact_ids[]`. Phase 1 reads `hook`, the scene narrations and `loop_line`; visual fields are validated but not rendered yet. `cast[]` (Phase 3g, default empty) lists the subjects a toon script draws: each has an `id` and a `prompt`, and its sprite is `queue/images/<script id>/<cast id>.jpg`. A cast member's `kind` is `object`, `animal`, `person` or the older `character` (still parsed); only an object or animal is painted and drawn, a person is always the code-drawn figure. Cast ids are unique. Each scene's `visual.data` is read by nothing (`ToonScene` is gone). The writer returns the cast and each scene's fields in one call as flat enums and short strings (no `anyOf`); `generate.write_spec` changes only `cast` and `visual.data`.

Narration text for voice and alignment is `hook`, then each scene's `narration`, then `loop_line`, joined by single spaces.

**ShotPlan** (Phase 3h, `Script.shots`, optional so older files parse): `setting` (`sea | ice | space | land`, one background tint per video), `tints` (cast id to `gold | rock | ice | red | wood`, fixed per video), `beats[]` (one `Shot` per director beat, no kind twice in a row, except two `many` shots whose counts differ, so each stated number is drawn in full). A `Shot` is one of 11 kinds told apart by `kind`: `hero` (subject, mark, dust), `locate` (place), `timeline` (start, end, subject; a year ruler), `many` (subject, count, number), `xray` (shell, inner, dust), `crack` (subject, inner), `versus` (left, right, struck), `cause` (cause, effect), `travel` (subject, direction), `detail` (subject, focus), `act` (outfit, stage, pose, expression; closed lists). Every drawn or tinted cast id is in the cast and every drawn one has a tint. A beat is whole sentences of the hook and scenes (`validate.beats`, the voice's own sentence split), scene sentences joined while under `BEAT_MIN_S`, hook sentences never joined; the loop line is not a beat and reuses beat 0's shot. Numbers and years are written as in their beat (`validate.shot_problems`); a `many` count is at most `SHOT_MANY_MAX` and equals its number; `validate.timeline_years` turns the years into the digits shown. **BeatVerdict**: `beat`, `passed`, `reason` (the critic's answer per beat).

**BoardPlan** (Phase 3i, `Script.board`, optional beside `shots`): `beats[]`, one per `validate.beats` beat, each a `scenery` set (`sea | seabed | land | ice | street | room | sky`) and 1 to `BOARD_THINGS_MAX` (3) `things` in the order they are named, and `tints` (every drawn cast id to a `BOARD_PALETTE` name). A thing is one of five kinds told apart by `kind`: `date` (start, end: one calendar, a range when end is set), `place` (a world.json name, turned to on the beat's words `said`), `count` (number as written; copies of `subject`, or lettered with no subject or over `SHOT_MANY_MAX`), `object` (a painted cast member) and `figure` (outfit, action, face; closed lists). Nothing about position, size or time: `layout` places them. `validate.board_problems` (wired into `problems` by p3i-director) refuses a beat with two dates, a date, place or count not spoken in its beat (`spoken_at`), a count under 2 or a subject count over `SHOT_MANY_MAX`, and an unknown place or palette name. The director's `unusable` cast ids (no painting or failed trace) are never offered.

**WordTiming**: `word` (exact script token), `start`, `end` (seconds, float).

**QAReport**: `passed` (bool), `failures[]` of `{check, reason}`, `measured` (dict of the values checked).

**Source file** (Phase 2, `sources/<slug>.yaml`, `SourceFile` in `schema.py`): `topic`, `facts[]` of `{id, text, url}`. Fact ids are integers unique across all source files, urls are https. Topics are unique ignoring case and punctuation. The slug is a lowercase hyphenated name and becomes the script id. A script's `source_fact_ids` come from one source file. A source is "used" once any of its fact ids appears in a script under `queue/` (approved or published); the queue files are the ledger (owner decision D3, no `data/used_facts.json`). The Phase 1 sample cites facts 1 to 9, which the Bloop source holds; seeded sources use blocks of 100 from 101.

**Flag**: `script_id`, `scene` (index, or none for the whole script), `reason`. Flags go into the PR body, never into the script file. **LineVerdict**: `index`, `verdict` (`SUPPORTED | UNSUPPORTED | PARTIAL`), `reason`, `fact_ids`; SUPPORTED and PARTIAL must name at least one fact id.

**PublishRecord** (Phase 4, `data/published/<script_id>.json` on the `ledger` branch): `script_id`, `script_sha` (git blob SHA of the approved script), `claimed_at`, `youtube_video_id` and `published_at` (both null until the upload is recorded), `run_id` and `run_attempt` (the `GITHUB_RUN_ID` and `GITHUB_RUN_ATTEMPT` of the run that wrote the claim). Every field is required, nulls included.

Approved scripts stay in `queue/approved/` as plain files and are never edited or deleted once published, so their sources stay used. Nothing moves to `queue/published/` any more (it keeps what is already there). The `ledger` branch is an orphan, data-only branch that the publish workflow writes; its records, not a folder move, say what was published. Workflow A writes new scripts straight into `queue/approved/` on its PR branch, so merging the PR is the approval (owner decision D2; no `queue/pending/`, no `on_merge_approve.yml`). A schema change bumps a `schema_version` field and needs a contract change approved by the Architect.

## 4. Rules and numbers

All of these live in `pipeline/constants.py` and nowhere else.

| Rule | Value | Source |
|---|---|---|
| Resolution, frame rate | 1080x1920, 30 fps | PLAN.md section 2 |
| Shot look (Phase 3h) | `LOOK_*`: style 4a background (24, 92, 124) to (6, 24, 52) per `setting`, two-stop sprite tints, hard shadow (22, 32) px at 0.4, vignette 0.25, grain 3 equal in R, G, B seeded from the frame; no glow; dust off unless a hero or xray shot asks | Owner G1 2026-12-19, spike PALETTE and TUNE |
| Whiteboard look (Phase 3i) | `BOARD_*` (paper, ink, accent, line weight and wobble, caption row, size, colour and outline, camera focus, drawing-on shares, channel name and its smallest legible size, on at most `BOARD_NAME_MAX_SURFACES` (2) sets and only where the camera can hold it within the step limits) and `TRACE_*` (painting to strokes); built scene: `BOARD_THINGS_MAX` 3, `BOARD_SET_STATIONS_MAX` 3, a place that is its beat's only thing at least `BOARD_PLACE_MIN_PX` (40) in the critic frame, camera steps `BOARD_STEP_MAX` 0.15 and `BOARD_ZOOM_STEP_MAX` 1.08 a frame (estimates until G2), every set cued at 0; the rules are in `docs/DESIGN.md` | Owner 2026-12-26 and 2026-12-27 (full-screen drawing), spike b9-sample, p3i-plan, p3i-ink-fullscreen |
| Shots and render budget | `BEAT_MIN_S` 2.0 (scenes only), `SHOT_MANY_MAX` 40, `SHOT_*`, `ACT_*`; frames from 4 worker processes, compose allowed 1800 s, render jobs at least 60 min (spikes: 0.4 to 0.9 s a frame on one core) | p3h-contracts |
| Director and critic | Checker model for both until the owner reads the AI Studio limits; director 2 attempts plus one redo a script (up to 24 HTTP a run), critic 2 verdicts a script (up to 16 HTTP); critic frames 540 px JPEG at `low` media resolution, one per beat at 0.7 of it | p3h-contracts, PRD.md section 7 |
| Loudness | -14 LUFS integrated, tolerance 1 LU | PLAN.md section 2 |
| Speech rate | 132 wpm (`am_liam` at speed 0.75 with the 0.25 s and 0.45 s pauses capped at 1.2 s: the six approved scripts and demo-data, 1165 words in 528.51 s, p3e-pause-audition run 47934021942) | PLAN.md section 4 |
| Predicted length | syllables / 249.6 a minute (`SPEECH_SYLLABLES_PER_MIN`, a least-squares fit over the same seven texts with the pauses taken out, largest error 4.7 s, 5.6 %) plus the silence the voice inserts after each sentence but the last: 0.25 s (`SPEECH_SENTENCE_PAUSE_S`), 0.45 s after a `?` or `!` (`SPEECH_QUESTION_PAUSE_S`; owner gate P1), inside 62 to 90 s. The voice cuts a pause back where Kokoro's own gap plus the pause would pass 1.2 s (`GAP_CAP_S`); in the audition that trimmed 13 of 135 pauses, 1.61 s in all, so the predicted length ignores it. Syllables are `[aeiouy]+` groups per word after digits are spelled out; the counting rules are locked in `tests/script/test_validate_length.py`, the sentence rule in `tests/script/test_sentence_pauses.py` | PLAN.md section 4, R12.1 |
| 65 s format (the only format: every video is over a minute; `TIKTOK_*` in code) | Writer aim about 80 s at most and 177 words (`WRITER_AIM_WORDS`, owner 2026-12-12; `TARGET_WORDS` 143 stays as the 65 s speech-rate target); accepted 62 to 90 s of predicted length, with at most 137 to 198 words as a size cap (the seconds at 132 wpm, rounded inwards). Syllable size guide `TIKTOK_SYLLABLES` 241 to 349, target 253 (pauses included) | PLAN.md section 4 |
| Longest allowed silence | 1.5 s | PLAN.md section 7 |
| Caption safe zone | Nothing in the top 15%, bottom 25% or right 15% of the frame, plus a 5% left margin: x from 54 to 918 px, y from 288 to 1440 px | Platform UI overlap |
| File size range | 100 KB to 100 MB. Smaller means an empty or broken render; the top is far below every platform's upload limit | PLAN.md section 7 |
| Voice | Kokoro-82M, voice `am_liam` (lang code `a`, American English), speed 0.75, mono wav at 24 kHz; silent if the peak stays below 0.01 of full scale | Kokoro's native output |
| Target voice (owner, 2026-12-27, not built yet) | Gemini TTS `gemini-3.8-flash-tts`, voice `Iapetus`, `atempo` 1.25, style "a deep, captivating mystery narrator: curious and suspenseful, rising on questions, quiet and deliberate at the reveals", thinking pauses about 1.2 s (never over `GAP_CAP_S`), -14 LUFS. Numbers move to `pipeline/constants.py` with the voice task | Owner pick after listening to samples |
| Music (owner, 2026-12-27, not wired in yet) | `assets/music/signature.py`, mixed as in docs/DESIGN.md "Music" | Signature tune |
| Voice length check | Within 40% of the word count's duration at 132 wpm | R2.1 |
| Alignment slack | Word timings may end up to 0.05 s past the voice | Rounding |
| FFmpeg render | Audio 48 kHz, true peak -1 dBTP, 600 s timeout per FFmpeg call, last 20 stderr lines in errors | Player support, loudnorm linear mode, run 43873059742 |
| QA tools | fps tolerance 0.01, 300 s timeout per ffprobe or silencedetect call, last 5 stderr lines in errors | |

Phase 2 numbers (owner decisions D5 and D6):

| Rule | Value | Source |
|---|---|---|
| Scripts per batch | 4, two runs a week (Wednesday and Saturday 06:00 UTC); the first script of a batch is due 3 days after the run (`PUBLISH_LEAD_DAYS`), one a day after that | PLAN.md section 11, owner decision 2026-12-04 |
| Respec run | Gone with p3i-weekly-text: no workflow input runs it. The `RESPEC_*` constants go with the module | R23.5 |
| Word target | Writer aim 177 (`WRITER_AIM_WORDS`, about 80 s at 132 wpm) inside the 137 to 198 size cap; `TARGET_WORDS` 143 (65 s) stays for the speech-rate test | PLAN.md section 4 |
| Scene budget | `TARGET_SCENES` (7) scenes of `SCENE_WORDS` (23) words each, stated in the writer prompt, plus the hook (at most `HOOK_MAX_WORDS`, 8) and a loop line of `LOOP_LINE_WORDS` (8): 177 words, so a writer delivering 80% of the scene budget (run 49035646345) still clears the 137-word floor. A retry sends the first rejection's reason (`problem`, cut to `REASON_MAX_CHARS`, 120). Validate still enforces the 137-word minimum; the budget is a prompt rule only | p3g-writer-retry |
| Writer and checker models | Writer `gemini-3.8-flash`, checker `gemini-3.5-flash-lite` at temperature 0; never a `gemini-2.5-*` or preview model. Model ids retire: someone checks the Gemini deprecations page every few months | D5, PRD.md section 7 |
| Model calls per batch | At most 8 writer and 8 checker calls (4 scripts plus one retry or rewrite each), counted as made. The caps count logical calls: the client's one retry means each call can make 2 HTTP requests, so a run makes up to 16 HTTP requests per model, under the writer's free limit of 20 a day (`GEMINI_FREE_DAILY_REQUESTS`). The two weekly runs fall on different UTC days. Runs of `weekly_scripts.yml` never overlap (concurrency group `weekly-scripts`, CSO P2-6). 180 s timeout per socket operation (`GEMINI_TIMEOUT_S`, owner O2 2026-12-12; connect, each read; for the unstreamed answer, the wait for it); the generate job's `timeout-minutes` is 60 to fit 8 writer calls at 2 attempts each; the writer is sent `generation_config.thinking_level` "low" (`GEMINI_THINKING_LEVELS`; gemini-3.8-flash defaults to medium and refuses minimal), the checker keeps its default; every HTTP attempt logs one INFO line with the model, attempt number, outcome, elapsed seconds, request bytes and, on success, input, thought and output tokens; one retry after 10 s on HTTP 429, a 5xx or a timeout, except a 429 whose body names a per-day limit, which is sent once and stops the batch (so does `GEMINI_MAX_CONSECUTIVE_ERRORS` scripts in a row left out by a Gemini error); HTTP 404 (retired model) fails at once | PLAN.md section 3 |
| Published fields | Title up to 100 characters (YouTube's limit), description up to 1000, at most 10 tags of up to 30 characters, 500 in total; no URLs, `<` or `>` anywhere. The sent description adds a derived hashtag line after the credit line (`#Shorts` plus up to 3 from the tags, `pipeline/script/hashtags.py`) | CSO P1-3, D6 |
| Script and source size | At most 10 scenes and 1500 characters of narration; at most 10 facts per source, fact text up to 160 characters and url up to 100; reasons clipped to 120 | Keeps the PR body under its cap |
| Toon script | At most `CAST_MAX` (8) cast members with `CAST_PROMPT_MAX_CHARS` (160) per prompt; per scene at most `TOON_MEMBERS_MAX` (4) members, `TOON_BEATS_MAX` (6) beats and `TOON_GRID_CELLS_MAX` (100) grid cells; a member count of `TOON_COUNT` (1 to 60); a cue at most `TOON_CUE_MAX_CHARS` (24); a place at most `TOON_PLACE_MAX_CHARS` (40). Enums: `TOON_GROUNDS`, `TOON_PARTICLES`, `TOON_PLACES`, `TOON_CAMERAS`, `TOON_MOTIONS`, `TOON_FRAMES`, `TOON_COUNTER_KINDS` | Phase 3g, `.harness/handoffs/p3g-toon-port-plan.md` |
| Toon renderer | Layout, motion, camera shot, effect, scene, check, shadow, caption and knock numbers are the `TOON_*`, `SPRITE_*` and `GLOBE_*` blocks. `TOON_MOTIONS` holds 16 motions (`tap`, `spin` and `colour` added). `colour` stays accent in later segments after its cue, and a character with a colour segment anywhere is refused. Lines stop growing at `TOON_LINE_MAX_PX` under zoom and are cut at a full-width headline band | p3g-contracts-render, owner T3 (2026-12-11) |
| Paint report | At most `PAINT_REPORT_MAX_CHARS` (5000) characters, so a batch body with the report stays under the PR body cap | p3g-paint-sprites |
| PR body | Up to 60000 characters (GitHub caps a body at 65536). 4 scripts at every cap with every flag came to 59,148 characters with the cast and `Spec:` lines (measured in p3g-batch), so a new line per scene breaks the cap | R13.1, p3g-batch |

Never allowed: a render that continues after voice failure, an empty or silent wav, a caption word that differs from the script word.

## 5. Security and privacy design

- Secrets only in GitHub Actions encrypted secrets. Phase 1 needs none. Phase 2 needs one, `GEMINI_API_KEY`: a repo secret (D1 option (c), decided 2026-11-18, PRD.md section 7), from an AI Studio project with no billing. It reaches no unpinned install: Workflow A stays disabled until p2-weekly-hardening (CSO P2-1) has merged. It is read from the environment at call time, sent only in the `x-goog-api-key` header, and never logged or put in an exception. Only the `generate` job of `weekly_scripts.yml` gets it; that job has a read-only token. Restrict the key in Google Cloud to the Generative Language API.
- Phase 4 adds three secrets, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` and `YOUTUBE_REFRESH_TOKEN`. They are environment secrets of the `youtube` environment, whose deployment rule allows `main` only (O1 option (b)), and only the `upload` job of `daily_publish.yml` uses that environment. That job has a read-only token and installs only `requirements-generate.txt` with `--require-hashes` (the light set, no torch). It checks out `main` and verifies the run's claim on the `ledger` branch in a step before the one step that holds the secrets.
- Phase 3c adds two repo secrets (owner choice at gate G3), `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. Only the `paint` job of `weekly_scripts.yml` gets them, in one step's env. That job runs only in repaint mode, after `repaint-list`, has a read-only token, keeps no checkout credentials and installs only `requirements-generate.txt` with `--require-hashes`. The token lists only Workers AI permissions on this one account, and the account has no payment method, so the free daily allocation errors instead of billing. `visuals/flux_cf.py` sends the token only in the `Authorization` header, never logs it or puts it in an exception or the paint report, refuses every redirect, requires the account id to be 32 lowercase hex characters, and caps the response at `FLUX_RESPONSE_MAX_BYTES` and the decoded JPEG at `FLUX_IMAGE_MAX_BYTES` and `FLUX_IMAGE_SIDE_PX` before `paint.py` writes it. A daily-quota answer stops the batch at once, and a batch makes at most `FLUX_MAX_IMAGES_PER_BATCH` calls. Threat model section 4.11 has the detail. It writes a toon script's cast sprites to `queue/images/<script id>/<cast id>.jpg`, under the same caps.
- The render jobs (`daily_publish.yml` render and `render.yml`) hold no secret and install only from `requirements-render-torch.txt` and `requirements-render.txt` with `--require-hashes`. Regenerate both with `pip download` and `pip hash` after any bump in `requirements.txt` or `requirements-heavy.txt` (no new tool). `ci.yml` keeps its unhashed install because it holds no secret and publishes nothing. Its `lock-resolve` job resolves the render and generate locks on every push and PR (a dry run; only torch is really installed).
- Text from sources and from the model is untrusted: source facts go into prompts as delimited data, model output is parsed and validated before use, and branch names, PR titles and commit messages never come from model output.
- In the approval PR body every model-derived string (flag and left-out reasons, hook, narration, loop line, title, description, tags, and for a toon script the cast ids and prompts, the `Text:` lines and the `Spec:` line) sits inside a fenced code block or a same-line code span whose fence is longer than any backtick run in the text. No link, image, HTML tag or comment, and no @mention (GitHub notifies on a bare @name), can come from the model. Only fact texts and urls (owner-reviewed), script ids and fixed labels are plain Markdown. The fenced block of each script also shows the derived hashtag line that the upload will append.
- The Gemini client fails loudly: HTTP 404 (usually a retired model id) and a second 429 raise at once; there is never more than one retry.
- Subprocess calls (FFmpeg, ffprobe) take an argument list. `shell=True` is never used.
- Third-party GitHub Actions are pinned to a full commit SHA.
- Python dependencies are pinned to exact versions.
- No personal details in code, config, commits or logs.

## 6. Quality gates

Gate 1, before any review (HARNESS.md sections 6a and 6b), is `make check` in CI: ruff, `mypy --strict pipeline/`, `pytest --cov=pipeline`, the docs check (`tests/docs_check.py`), bandit, semgrep, gitleaks, pip-audit and actionlint. Any high-severity finding fails it. Locally (Windows, no make) run the light part:

```
ruff check .
mypy --strict pipeline/
pytest --cov=pipeline
```

Coverage must not drop. Harness tests run separately: `pytest .harness/tests`.

`tests/conftest.py` skips a task's tests until the task is in `.harness/status.yaml` or is the current `LOOM_TASK`. Tests marked `heavy` (ffmpeg, torch, Kokoro) run only in CI; locally they skip. So Gate 1 for a heavy task means a green CI run on its `task/<task-id>` branch.

## 7. Approved dependencies

Pinned by p1-contracts on 2026-11-15 to the newest stable release at least two weeks old. The pins live in four main files so the local install stays light (the two hashed render files are described under secrets in the security section):

- `requirements-generate.txt` (Workflow A's `generate` job): every direct pin from `requirements.txt` plus six transitive packages, each with a sha256 line, installed with `--require-hashes`. Regenerate it whenever `requirements.txt` changes; the pin test fails until then.
- `requirements.txt` (runtime, light): `pydantic` 2.14.2, `pyyaml` 6.0.3, `soundfile` 0.14.0, `numpy` 2.4.6 (2.5 needs Python 3.12).
- `requirements-dev.txt`: `pytest` 9.2.0, `pytest-cov` 7.1.0, `hypothesis` 6.170.15, `ruff` 0.17.5, `mypy` 2.4.1, `types-PyYAML` 6.0.12.20261030, `bandit` 1.9.4, `pip-audit` 2.10.1, `pip-licenses` 5.5.5, and on Linux only `semgrep` 1.186.0 and `mutmut` 3.8.1.
- `requirements-heavy.txt` (CI and the render workflow only, never local): `torch` and `torchaudio` 2.11.0 CPU builds (torchaudio's last release line, and the two must match), `stable-ts` 2.19.1, `openai-whisper` 20250625, `kokoro` 0.9.4, `misaki[en]` 0.9.4, plus pins for what kokoro leaves loose: `transformers` 5.22.1, `spacy` 3.8.18 and the `en_core_web_sm` 3.8.0 model (misaki would otherwise download it at runtime). torch's own dependencies, taken from the CPU wheel's metadata, are pinned too: `filelock` 4.2.10, `typing-extensions` 4.16.0, `setuptools` 81.0.0 (torch needs below 82), `sympy` 1.14.0 with `mpmath` 1.3.0 (sympy needs below 1.4), `networkx` 3.7, `jinja2` 3.1.6 with `markupsafe` 3.0.4, `fsspec` 2026.9.0. torchaudio declares no dependencies.
- CI binaries, checksum verified in `ci.yml`: `gitleaks` 8.30.1, `actionlint` 1.7.12.
- System: `ffmpeg` and `espeak-ng` (apt).
- Licence note, `espeakng-loader` 0.2.4 (pulled in by `misaki[en]`, checked 2026-11-22): the release has no licence. Its commit [`146599e`](https://github.com/thewh1teagle/espeakng-loader/tree/146599e29be31bf17d99f0bcb7dbb2f92aef3d95) has no LICENSE file and the wheel has no licence metadata. The author added an [MIT LICENSE](https://github.com/thewh1teagle/espeakng-loader/blob/main/LICENSE) later (commit `0ddc87a`, 2025-11-01), and 0.2.4 is still the latest release on PyPI. The manylinux x86_64 wheel bundles `libespeak-ng.so.1.52.0` and `espeak-ng-data/`, which are [GPL-3.0](https://github.com/espeak-ng/espeak-ng). No GPL files are tracked in the repo or distributed by it: the wheel is installed on the runner at run time and the repo, though public, holds none of its files. Nothing forbids commercial use, so this is a note, not a go-live blocker. Re-check if an image or artifact containing these files is ever distributed.

Voice package: `kokoro` (PyTorch, misaki G2P), by owner decision, for voice and timing quality. Weights come from the Hugging Face repo `hexgrad/Kokoro-82M` at commit `f3ff3571791e39611d31c381e3a41a3af07b4987` (`VOICE_REPO_REVISION`) into the cache folder the caller passes, and each loaded file (`config.json`, `kokoro-v1_0.pth`, `voices/am_liam.pt`) is checked against its sha256 in `VOICE_FILE_SHA256` before use. Alignment uses the whisper `small.en` model (`ALIGN_MODEL_NAME`), downloaded into the same cache folder; openai-whisper checks its sha256 itself.

Install order: CI installs `torch` and `torchaudio` from the PyTorch CPU index alone and without their dependencies (`--no-deps --index-url https://download.pytorch.org/whl/cpu`), then every requirements file from PyPI alone. No requirements file names an extra index, so no package can be resolved from both. Direct wheel URLs carry a `#sha256=` fragment.

Phase 2 adds no dependency: the Gemini client uses the standard library (`urllib.request`, `json`), and the fact-check is plain Python.

Phase 3 adds no dependency (p3-plan D3): the Cloudflare client uses the standard library and checks JPEG headers without an image package, and diagrams, overlays and sets are libass events drawn by the FFmpeg already installed.

Anything else needs owner approval first.
