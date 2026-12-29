# Shorts Pipeline: Architecture

The full system diagram (Workflows A, B, C) is in PLAN.md section 2. This file covers how the code is put together, starting with Phase 1. The build harness is described in HARNESS.md.

Planned, not built (owner, 2026-12-27): voice from Gemini TTS in place of Kokoro, and the signature tune
(`assets/music/signature.py`, cued from the word timings) mixed under it at render time.

## 1. Shape of the system (Phase 1)

```mermaid
flowchart LR
    J[script JSON] --> S[schema.validate]
    S --> V[voice.kokoro]
    V --> W[voice.wav]
    W --> A[voice.align<br/>stable-ts]
    S --> A
    A --> T[word timings]
    T --> C[render.captions_ass]
    C --> ASS[captions.ass]
    W --> F[render.compose<br/>FFmpeg]
    ASS --> F
    F --> M[final.mp4]
    M --> Q[render.qa]
    T --> Q
    Q --> R[qa.json + exit code]
```

Everything runs in one GitHub Actions job (`.github/workflows/render.yml`), started by hand. `pipeline/render_one.py` wires the steps; each step is a module with no knowledge of the others. Before the voice step it runs `script.validate.problems` and exits 2 with the messages if the script is not publishable, so a bad script never costs a render. The golden frames (every 10 s from 1 s to 60 s plus one 0.5 s before the end) come from `tests/media.py::extract_golden_frames`, used by both render.yml and the heavy test; they are for visual review, not pixel comparison.

## 1a. Workflow A (Phase 2)

```mermaid
flowchart LR
    SRC[sources/*.yaml] --> PICK[script.sources<br/>unused sources]
    Q[queue/**/*.json] --> PICK
    PICK --> GEN[script.generate<br/>writer model]
    GEN --> VAL[script.validate]
    VAL --> EX[factcheck.exact]
    VAL --> SEM[factcheck.semantic<br/>checker model]
    EX --> FIX{line fails?}
    SEM --> FIX
    FIX -->|once| GEN
    FIX -->|still fails| FLAG[flag in PR body]
    FIX -->|passes| OUT[queue/approved/id.json]
    FLAG --> OUT
    OUT --> PR[open-pr job<br/>branch scripts/date + PR]
```

`.github/workflows/weekly_scripts.yml` has three core jobs. `generate` holds the Gemini key and a read-only token, installs only hash-checked packages, runs `python -m pipeline.script.batch` and uploads the scripts and `pr_body.md` as an artifact. No run may change an approved script: a file that differs from the one on `main` fails the copy step. A `repaint` input skips `generate` and `validate`: the keyless `repaint-list` job lists the missing and key-failing sprites of the approved scripts, `paint` paints only those, `key-check` keys every approved script, and `open-pr` commits only `queue/images/<script id>/<cast id>.jpg` to a `scripts/repaint-<day>-<run id>` branch, and nothing unless `paint` succeeded. `validate` holds no secret, copies only the new script files from the artifact (extracted to the runner temp folder, never over the checkout) and runs `tests/test_queue_scripts.py`. `open-pr` holds no secret, gets `contents` and `pull-requests` write, commits the copied scripts to a `scripts/<date>` branch and opens the PR; it needs `validate`. Merging that PR is the approval. `script/gemini.py` is the only module that talks to Gemini; every other step reaches it through the module, so tests replace it with a fake.

## 1b. Visuals (Phase 3c)

Phase 3i (planned 2026-12-26, `.harness/handoffs/p3i-plan.md`, look `docs/DESIGN.md`) replaces every renderer described below. The order is: `weekly_scripts.yml` loses its shot jobs and paints only in `repaint` mode (p3i-weekly-text), the shot library and toon scenes go (p3i-retire-flat), then the paintings and diagrams (p3i-retire-painted), and only then is the new renderer finished, so in between `render_one` ends with an error. Kept for the whiteboard: `shots/draw.py` and `types.py`, `toon/sprites.py`, `globe.py` and `types.py`, `compose.compose_toon`, `paint`, the key check, and the frame pool, which moves to `board/frames.py`. In the new look `visuals/board/` draws one world per video from the director's plan. Library functions (figure, calendar, globe, counts, scenery, traced paintings) return `Mark`s, vector shapes in world px; `layout` places them and lays the camera path; `checks` reads the marks and stops a render that breaks an owner rule; `ink` is the only code that turns marks into pixels, seen through one `View` a frame, and paints to every edge, caption rows included (the renderer lays the outlined caption over the finished frame). Built so far: `trace`, `ink` and `camera`, and the library (figure, props, globe, scenery). Contracts for the rest (p3i-scene-contracts): the director writes a `BoardPlan` (`Script.board`: per beat a scenery set and up to 3 things named in words, no positions), `validate.board_problems` checks it against the beat's words, and `board.build` loads only the drawn cast images, traces them, calls `layout.layout` (one `Scene` of `Thing`s and camera keys in `board/types.py`, stations in two rows so the loop returns within the camera step limits, copies thinned with `trace.thin`) and refuses the scene when `checks.problems` finds any. `board.render` draws frames through `board/frames.py` with a picklable frame function (`frame_at`), writes `captions_ass.build_board_ass` captions and calls `compose.compose_toon`, the video length being the voice wav's (`compose._wav_seconds`); `render_one` refuses a script with no board before any step, and `python -m pipeline.visuals.board` renders one script by hand (`--dry` with a silent voice). Checks judge the loop at `scene.duration`, not the last whole frame.

Since p3i-retire-flat (PR #464) the flat shot library (`visuals.shots` renderer), the toon scene modules (`toon.render`, `layout`, `scene`, `effects`, `layer`, `checks`), `spike/` and `spike_director.yml` are deleted: the two paragraphs below and the toon renderer section are history. `render_one` sends every script to `board.render`, which fails until p3i-render.

Since p3i-retire-painted (PR #466) the painted compose path, `visuals.router`, `sets`, `overlays`, `diagram` and `script.respec` are deleted too; `compose.py` keeps `compose_toon`. The painted flow diagram and text below are history.

Phase 3h (planned 2026-12-19, `.harness/handoffs/p3h-contracts.md`): a script with `shots` renders through `visuals.shots` instead. Frames are drawn by a process pool and travel in temporary files, because a worker killed while sending a large result hangs the pool on Linux; critic frames carry the shot dates and numbers but not the captions. Until p3i-workflow, Workflow A writes and checks scripts only. The shot jobs removed by p3i-weekly-text were `direct` (Gemini key, `script.director` picks one shot per beat) -> `frames` (no secret, decodes sprites, one critic frame per beat) -> `critic` (key, sends frame bytes, one redo through the director) -> `frames-final` -> `critic-final` -> `open-pr`; a fail leaves the script out, so the critic blocks publishing and Workflow B stays keyless. Render: `shots.windows` (beats from `validate.beats`, loop line on beat 0's shot) -> per frame the kind's drawer in `shots.posed`, `shots.moving` or `shots.act` -> `shots.look.compose` (gradient, hard shadow, vignette, grain, no glow) -> `compose.compose_toon` with an empty under layer, text (years, numbers) in over.ass, captions. This path and the ToonScene path below go with p3i-retire-flat; the director, critic and `shots_job` stay until p3i-director rewrites them.

A script with `shots` is rendered by `visuals.shots` (`render_one` calls `shots.render`); one with a `cast` but no shots by `visuals.toon` (`toon.render`), and the key-check job dry-builds each such script whose sprites key. The diagram below is the older path, kept for scripts without a cast until p3i-retire-painted.

```mermaid
flowchart LR
    NEW[missing sprites, repaint only] --> PAINT[visuals.paint<br/>paint job, Workflow A]
    PAINT --> FLUX[visuals.flux_cf<br/>Cloudflare Workers AI]
    FLUX --> IMG[queue/images/id/n.jpg or cast.jpg<br/>in the repaint PR]
    J[script JSON] --> R[visuals.router]
    IMG --> R
    T[word timings] --> R
    R --> SH[shots: painting, camera,<br/>motion layer, reveals]
    R --> SA[scenes.ass: overlays, diagrams,<br/>statements or the flat set]
    SH --> C[render.compose<br/>FFmpeg]
    SA --> C
    CAP[captions.ass] --> C
```

Paintings are made in Workflow A, not at render time, and only by a `repaint` dispatch. The `paint` job of `weekly_scripts.yml` runs after `repaint-list` reports something to paint, alone holds `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` (in one step's env, with a read-only token), paints only the listed sprites and uploads `queue/images/` with a paint report. `open-pr` commits them, so the owner reviews each one before merging, and opens nothing if `paint` failed. A weekly run paints nothing. `visuals/flux_cf.py` is the only module that talks to Cloudflare, and `paint.py` calls it through the module so tests replace it.

At render time `render_one.py` asks `router.plan_shots` for the shots of a "story" or "map" script: one shot per scene whose `image/<n>.jpg` exists, a scene without one keeping the painting before it, and no picture change closer than `SHOT_MIN_S`. `router.build_scenes_ass` writes `scenes.ass`: art overlays on a painted video, the D3 diagrams and statement lines on a "chart" or "steps" script, or the flat set for a painted script with no painting at all (paintings and sets never mix). `compose` crops each painting to 9:16 (F1), runs Ken Burns, zoom transitions, motion layers and the percent fog reveal as FFmpeg filters, and burns `scenes.ass` under the captions. The render job holds no secret and calls no API.

Toon renderer (contracts merged in p3g-contracts-render, built by waves 7 to 11): `pipeline/visuals/toon/` holds `types`, `sprites`, `globe`, `layout`, `effects`, `scene`, `checks`, `layer` and `preflight`. `render_one.py` sends a script with a `cast` and no `shots` to `toon.render`; one without a cast keeps the path above until p3g-retire. The `key-check` job runs after `paint` (so only in a repaint run) with no secret: it keys the sprites and dry-builds each script whose sprites are clean, and its report goes in the PR body under "## Sprite keys".

## 2. Layers and boundaries

| Layer | Files | Owns | Must not |
|---|---|---|---|
| Contracts | `schema.py`, `constants.py` | Data shapes and every number from spec.md section 4 | Import other pipeline code; do IO |
| Adapters | `voice/*.py`, `render/*.py`, `script/gemini.py`, `visuals/flux_cf.py` | One external tool each (Kokoro, stable-ts, FFmpeg, Gemini, Cloudflare Workers AI) | Import each other; hardcode numbers |
| Domain | `factcheck/*.py`, `script/validate.py`, `script/sources.py`, `script/generate.py`, `visuals/router.py`, `diagram.py`, `overlays.py`, `sets.py`, `ass_kit.py`, `art.py` | Fact-check rules, publishable-field rules, prompts, source selection, shot planning and libass scene events | Do network IO except through `script/gemini.py` or `visuals/flux_cf.py` |
| Wiring | `render_one.py`, `script/batch.py`, `visuals/paint.py` | Order of steps, file names, flags, exit code | Contain logic that belongs in a module |
| Runner | `.github/workflows/*.yml` | Install, cache, run, upload artifact | Contain pipeline logic |

Wiring imports the modules and contracts, and every module imports contracts. A few edges run between modules: `render/compose.py` imports the `Shot` and `Reveal` types from `visuals/router.py`, and `visuals/ass_kit.py`, `diagram.py` and `overlays.py` use `render/captions_ass.escape_ass_text`, so ASS text is escaped in one place. `voice/kokoro.py` imports `sentence_pauses` from `script/validate.py` (adapter to domain), so the voice and the length check share one sentence rule. Inside `visuals/`, imports only point down this order: router, diagram, overlays and sets, `ass_kit`, `art`.

## 3. Key flows

**Render one script.** Validate the JSON, synthesise voice, align the known text, build captions, compose, run QA, write `qa.json`, exit 0 only on QA pass.

**Voice failure.** Kokoro raises, the run stops with a non-zero exit and the reason. No retry, since a local model fails the same way twice. Phase 4 adds the alert.

**QA failure.** The MP4 is still written and uploaded as an artifact for debugging, `qa.json` lists each failed check, and the exit code is non-zero. Phase 4 turns this into "skip, alert, try the next script".

## 4. Decisions and reasons

- **Forced alignment, not transcription.** The words come from the script, so captions can never misspell. Rejected: Whisper transcription, which invents spellings.
- **Solid background in Phase 1.** Proves the render path without the template router. Rejected: building a placeholder router now (YAGNI, Phase 3 owns it).
- **Contracts in two locked files plus signature stubs.** Implementers can't change shapes or numbers to make tests pass, and the locked tests pin each module's signatures. Rejected: Protocols, since each step has one implementation.
- **Kokoro only.** One CPU voice with pinned weights, no unofficial endpoint. Rejected: edge-tts with Kokoro fallback (owner decision 2026-11-15).
- **PyTorch `kokoro` package with misaki, weights pinned by revision and sha256.** Best pronunciation for English names and numbers, which the owner's quality bar requires. Rejected: `kokoro-onnx`, lighter but likely relies on a more generic pronunciation engine; reconsidered only after a side-by-side listen. Caption timing does not depend on this choice, since captions come from forced alignment on the actual audio.
- **Orchestrated Stage 0.** An orchestrating Claude session launches each task as a fresh session with `LOOM_TASK` set, in a visible PowerShell window that closes when the session exits, then verifies the gates itself, runs read-only reviewer sessions and opens the PR. Rejected: the owner launching sessions by hand (the owner wants hands-off) and building Loom early (HARNESS.md stages it for Phase 2, after Stage 0 evidence).
- **Docs kept in sync by the harness.** Every handoff lists its doc changes, the reviewer blocks on docs the diff makes false, a Haiku Scribe applies the mechanical updates at each task close-out, and `tests/docs_check.py` fails CI when status, task ids or the criterion map disagree, when a done task's handoff has no Docs section, when a lessons.md entry leaves a field empty, or when a heading those checks read is renamed. Rejected: a `/loop` (dies with the session) and a scheduled cloud agent (spends usage on every run).
- **Task-aware conftest.** Locked tests for unbuilt tasks are skipped until the task is in `.harness/status.yaml`, so main and CI stay green. Rejected: gate commands that list test files per task, which every runner would have to repeat.
- **FFmpeg via argument lists.** No shell, so no injection through titles or paths. Rejected: shell command strings.
- **Phase 2: merge is approval** (proposed, owner decision D2). Workflow A writes scripts straight into `queue/approved/` on its PR branch. Rejected: `queue/pending/` plus an `on_merge_approve.yml` move, which adds a workflow with write access for no extra safety.
- **Phase 2: the queue is the ledger** (proposed, D3). A source counts as used when any of its fact ids appears in a script under `queue/`. Rejected: `data/used_facts.json`, written on a PR branch by Workflow A and on main by Workflow B, so a week-old PR would conflict.
- **Phase 2: hand-curated sources only** (proposed, D4). Rejected for now: RSS and news ingest, which adds untrusted internet text (prompt injection) and stale news to an evergreen niche.
- **Phase 2: Gemini over the standard library.** One small `urllib` client. Rejected: the Google SDK, a new dependency for one POST.
- **Phase 2: two jobs in Workflow A.** The Gemini key and the write token never share a job (CSO P1-6). Rejected: one job with both.
- **Phase 3c: paintings made in Workflow A and committed** (owner gate G4, option a). The owner sees every painting in the scripts PR before it can be published, which is the only $0 control for odd outputs and text in images, and Workflow B gains no new secret. Rejected: painting in Workflow B (option b), where nobody sees an image before it is published and the publishing workflow holds a third-party secret.
- **Phase 3c: diagrams as libass events.** "chart" and "steps" scripts are drawn in `scenes.ass` (look D3, gate G6), with no Flux call. Rejected: a drawing package, a new dependency for a look libass already gives (p3-plan D3, p3c-replan-animation).
- **Phase 3c: centre crop and Ken Burns.** The square painting is centre-cropped to 9:16 and moved with a chained zoom, zoom transitions and a motion layer picked by the writer (gates G2 and G2b). Rejected: a blurred fill around the square (F1 chosen at G2).
- **Phase 3c: paintings replace the character** (owner, after the M1 review of 2026-11-28). The flat sets stay only as the fallback for a painted script with no painting. Rejected: the recurring character with an intro and outro (owner decision of 2026-11-26, superseded).
- **Phase 3i: unknown objects are traced from Flux line art.** The paint job already makes them for free, and the traced rings are detailed, sharp at any zoom and can be drawn on (measured on 49 sprites). Rejected: strokes written by Gemini (crude, more requests on a tight limit, untrusted geometry), an open icon set (lacks the objects, mixed styles), hand-drawing each one (not unattended).
- **Current task from `LOOM_TASK` env var.** Set at launch, so the agent can't rewrite it from inside the session. Rejected: a `.harness/current_task` file.

## 5. Error handling

- Adapters raise specific exceptions with the tool's stderr tail. They never return an empty file as success.
- Adapters catch only their tool's own errors (subprocess, HTTP, model load) and re-raise them as their specific exception. Only the wiring (`render_one.py`, `script/batch.py`) catches those, `render_one.py` to turn them into an exit code with a message, `batch.py` to leave one script out and list it in the PR body.
- Fact-check results are data (verdicts and flags), never exceptions. Workflow A never stops on one; it stops only when no script could be written.
- QA problems are data (a failed `QAReport`), not exceptions.
- Nothing is swallowed. Every caught error is logged with its cause.

## 6. Testing map

| Layer | Test kind | Purpose |
|---|---|---|
| Contracts | Unit | Schema accepts the sample, rejects bad fields |
| Adapters | Unit with fakes or fixtures | Argument building, escaping, edge cases, error paths |
| Adapters | `heavy` integration (ffmpeg, torch) | The real tool on the committed fixture wav |
| Wiring | `heavy` acceptance | Sample script to a QA-passing `final.mp4` |
| Render output | Golden render (`heavy`) plus visual-qa review of extracted frames | The video is the frontend: readability, safe zones, glitches |
| Captions | hypothesis property tests | Timing invariants hold for any word list, not just examples |
| Whole codebase | bandit, semgrep, gitleaks, pip-audit, actionlint in CI | Security basics on every task, free |
| Test suite | mutmut at phase end, read by the QA Lead | Shows which bugs the tests would miss |
| Runner | Structure test plus manual run | Workflow shape; owner judges the artifact |
| Harness | `.harness/tests/` | Lock hook and outcome logger |
| Fact-check (Phase 2) | Unit plus hypothesis, with an independent number-to-words oracle | Every standard form of a number agrees |
| Gemini callers (Phase 2) | Unit with a fake `gemini.generate_json` or a fake `OpenerDirector.open`; redirects against two local HTTP servers | Prompts, retries, budgets, key never logged; no network in tests |
| Workflows | One safety test over every file in `.github/workflows/` (Phase 2) | Pinned actions, no `pull_request_target`, write permissions and secrets only where allowlisted |

Phase 1 task tests were written and locked by p1-contracts before implementation. Phase 2 tests come from the Architect (p2-factcheck-exact, on the plan branch) and p2-contracts.

## 7. Known weak points

Threat model and open security items: `docs/threat-model.md`.

- The lock hook only watches Edit, Write, MultiEdit and NotebookEdit. A Bash command can still write a file. The control that holds is CI's scope check on `task/<id>` branches (diff against `paths_allowed`, `locks.yaml` and the admin files), added by p1-contracts.
- The hook matches globs with `fnmatch`, where `*` also crosses `/`. Patterns are slightly more permissive than they look.
- The hook blocks Windows aliasing forms (UNC and device paths in any slash mix, 8.3 names, trailing dots or spaces, `:` streams) and resolves symlinks and junctions. A legitimate file name containing `~` is blocked too; rename it.
- Claude Code files that run code or change configuration (hooks, settings, agents, commands, skills, plugins, `.claude.json`, `.mcp.json`, managed settings), anywhere on disk, need a session launched with `LOOM_ADMIN=1`. That includes retrospective sessions that add skills.
- Outside the repo, planning sessions may only write Claude's memory (`~/.claude/projects/*/memory/`) and job scratch (`~/.claude/jobs/*/tmp/`); tasks may not write outside at all. A new legitimate outside location needs an `OUTSIDE_ALLOWED` entry.
- The hook is a best-effort local guard. Bash, and anything not routed through the edit tools, bypasses it. The CI scope check and PR review are the controls that hold. The private repo on a free plan has no branch protection, so nothing server-side stops a direct push to `main`; the owner reviews every PR diff.
- If `python` itself is missing from PATH, the hook cannot start and Claude Code allows the edit. A missing PyYAML is handled: the hook blocks.
- A new or changed `.claude/settings.json` is picked up only at session start (or after opening `/hooks`).
- Stage 0 relies on the owner launching each implementer with `LOOM_TASK` set. Without it, only locks are enforced, not `paths_allowed`.
- Kokoro is the only voice. If it breaks, nothing renders until it's fixed.
- Heavy tests run only in CI, so every fix round on a heavy task waits for a CI run.
- Phase 3c: FFmpeg pixel format conversions at the 1080 px frame width can lose edge columns. `_ripples` pads to an aligned width (1120 px, `_GBRP_ALIGN` 32) before gbrp and crops back; a new filter that converts format or displaces pixels needs the same care and an edge pixel test.
- Whiteboard stations are 1080 x 1920 world px, but the scenery kit was tuned on 1500-high columns. A set's ground sits under the caption, so lower-row figure beats need a zoom of about 1.47; upper-row views hang into the lower row, so the seam between rows can show under the caption. Judge both at the p3i-render visual QA render. The camera step limits (`BOARD_STEP_MAX`, `BOARD_ZOOM_STEP_MAX`) are estimates, not measured on a render.
- Toon renderer: a render-time toon failure leaves no record, so the next daily run picks the same script again (dry timings can pass where real timings fail). The picker must move on before go-live (PLAN.md section 7 step 7).
- The task-aware conftest trusts `.harness/status.yaml`. Marking a task done by mistake turns on tests that may fail on main.
- torch makes the install heavy. Without caching, a run may exceed the 15-minute target.
- The compose, qa, Kokoro and align heavy-only paths now have fast fake-based tests (p1-qa-tests). The ffprobe, silencedetect and loudnorm fakes use real FFmpeg output in `tests/fixtures/ffmpeg/`; the heavy guard `tests/render/test_ffmpeg_fixtures.py` flags drift when FFmpeg changes.
- FFmpeg's `subtitles=` filter path escaping differs between Windows and Linux.
- Outcome records are logged by hand in Stage 0, so they can be missed.
- Phase 3 flat sets: libass scales `\p1` drawings about their `\pos` point, not `\org`, so any zoom anchor must be set through `\move` and checked on a rendered frame.
- Phase 2: repo secrets reach a workflow on any pushed branch, and GitHub Free gives private repos no environment secrets or branch rules (CSO P1-1, PRD.md section 7). The Gemini key's damage is capped at its free quota, so D1 took option (c): the key is a repo secret (2026-11-18). Publishing tokens in Phase 4 need a stronger answer.
- Phase 2: p2-weekly-hardening (CSO P2-1, P2-2, P2-4, P2-6) is merged: the key job installs hash-checked packages only, `open-pr` adds only new id-named script files, the `validate` job re-runs the queue tests before the PR opens, and runs never overlap. Workflow A is now active on its Wednesday and Saturday schedule.
- Phase 2: the URL check fails closed on legitimate text. The bare-domain rule rejects file names ("report.pdf"), "Amazon.com" and "Node.js". Unassigned code points (Cn) are rejected too, so an emoji newer than the runtime's Unicode tables is refused with the "control or invisible character" message (Python 3.11 locally is Unicode 14.0, 3.12 in CI is 15.0). Such a script is regenerated or edited, never published with a link.
- Phase 2: the exact check reads proper nouns from capital letters, so a name at the start of a sentence is not checked, and number words below ten are ignored. Both miss rather than false-flag; the meaning check and the owner's review cover the rest.
- Phase 2: the scripts PR opened with `GITHUB_TOKEN` starts no CI run; the batch validates before opening it, and the owner's edit commits do run CI.
- Phase 2: the hook and loop line are now exact-checked against the facts; there is no meaning check on them, and title and description are not checked, so a made-up number there gets no flag. The owner reads the PR.
- Phase 2: the exact layer reads only ASCII digits (`normalise.py`); `validate` now refuses non-ASCII digits and symbols that fold to them. Spelled ordinals ("fifteenth") and a lone zero to nine ("seven seconds") are never checked by the exact layer; only the meaning layer catches them.
- Phase 2: sources run out. 14 seeded sources last three and a half runs of 4 (two runs a week since 2026-12-04); after that the batch writes fewer scripts ("N of 4: sources exhausted") and then fails with no PR. A refill plan (another research session, or the owner, optionally helped by NotebookLM by hand) is needed before Phase 4 goes live.
- Phase 2: Gemini model ids retire (for example `gemini-3.1-flash-lite` on 2027-05-07). A retired id gives HTTP 404 and the batch fails loudly, but someone should check the Gemini deprecations page every few months and update `constants.py`. `generation_config.temperature` is documented only in the overview, so the first live run confirms it.
- Phase 2: the batch reserves the worst case for scripts still to come (`SCRIPT_ATTEMPTS` writer calls and one checker call each), so early rewrites are more conservative than the totals need. The caps count logical calls; with the client's one retry a call can be two HTTP requests, so real requests can reach twice the cap.
- Phase 2: a Gemini 429 naming a per-day limit is sent once and never retried, and it stops the batch, as do `GEMINI_MAX_CONSECUTIVE_ERRORS` scripts in a row left out by a Gemini error. Written scripts still go in the PR and the PR body says "Stopped early". The client retry (one per call) is not in the 8-call caps, so real requests can reach twice the cap; the run logs the real count ("<N> Gemini requests"). A batch of 4 needs 4 to 16 writer requests against 20 a day on the free tier, so it fits, but a 503 storm can still use the whole day.
- Phase 4e: a Workflow A run picks unused sources from `main` only. If the previous run's scripts PR is still open, the next run picks the same sources and opens a PR with the same script ids, which conflicts on merge. With two runs a week the owner has about 3 days to merge or close each scripts PR (runbook section 5). A guard that refuses to run while a scripts PR is open is possible but needs a read token in a new job (owner decision, p4e-batch-split-plan).
- Phase 4 gap: upload, then commit. If a publish run uploads a video and dies before committing, the next run uploads it again. Workflow B must commit the platform video id and the move to `queue/published/` right after each upload, and skip any script that already has a video id.
- Workflow safety rules (`tests/workflow_rules.py`, p2-entry-ci reviewer notes, non-blocking): the `actions/checkout@` match is case-sensitive (`tests/workflow_rules.py:83`), so a differently cased `uses:` would skip the persist-credentials rule (GitHub resolves action names case-insensitively); local `./` actions are not checked; the bare word "secrets" anywhere (even a step name) fails closed; `shell:` and `defaults.run` are not checked; and `tests/docs_check.py`'s task-id matching (`TASK_ID`) leaves a loophole for rows that avoid naming a task id.
- Phase 3c: the length check predicts seconds from syllables (`SPEECH_SYLLABLES_PER_MIN`; the voice inserts a pause after each sentence (`SPEECH_SENTENCE_PAUSE_S`, or `SPEECH_QUESTION_PAUSE_S` after ? or !) and the length model counts the same pauses), and the fit is off by up to 3.34 s per text. `sample-65s` speaks 3.34 s faster than predicted, so a script predicted just above the 62 s floor may run under it and fail QA after rendering. Revisit with real runs; a per-word cost term may be missing.
