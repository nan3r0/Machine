# Threat Model

Version 5, 2026-12-26. Covers the pipeline with Phase 3h: a Gemini director and a Gemini critic in Workflow A, rendered frames sent to Google, the `repaint` and `shots` modes, artifacts bound by id, and the shot library render. It also takes in Phase 3g (cast sprites, the key check, respec), which version 4.1 only had notes on. Method: STRIDE per trust boundary (HARNESS.md section 6b). Versions 4.1 (2026-12-04, signed off), 4, 3.1, 3, 2 and 1 are in git history.

What this version checked:
- `weekly_scripts.yml` and `spike_director.yml` in full, on the p3h-workflow-a branch (PR #426) at 94a835f. The workflow is cited by job and step name, since its line numbers move often.
- `pipeline/script/shots_job.py` as built by p3h-shots-job. The file on the PR #426 branch is still a stub, so it is cited by function name.
- The line references in 4.1, 4.5 to 4.7 and 4.11 to 4.14, and `daily_publish.yml`.
- **Not re-checked:** references marked "as of 3.1", the `kokoro.py` ones, and every setting outside the repo (section 7). The new jobs have never run on GitHub; what is said about them comes from reading the code and its tests.

**Owner sign-off: pending.** Signing off version 5 replaces 4.1 as a go-live gate (PRD R18). Section 7 lists what to confirm.

Status values used below:
- **Mitigated**: a control exists in the repo today.
- **Owner setting**: the control is a setting outside the repo. It is unverified here and listed in section 7.
- **Gap P1-n / P2-n / P4-n / P4b-n / P3c-n**: found in an earlier review; details in that phase's CSO handoff.
- **Gap P3h-n**: found in this review; ranked in section 6.
- **Accepted**: a known risk the owner carries on purpose.

## 1. What the pipeline is now

Six workflows.
- `ci.yml` runs on pushes to `main` and `scripts/**`, on every pull request and by hand (`.github/workflows/ci.yml:3-17`).
- `render.yml` is started by hand, installs only from the hashed render locks (`render.yml:37-38`) and uploads a rendered MP4 as an artifact.
- `weekly_scripts.yml` (Workflow A) runs Wednesday and Saturday at 06:00 UTC and by hand. It has eleven jobs, below.
- `weekly_audit.yml` runs weekly, by hand and on PRs that touch the requirements. Read token, no secret.
- `daily_publish.yml` (Workflow B) is `render`, `claim`, `upload` (the `youtube` environment) and `record`. It holds no Gemini key and makes no image call. Disabled until go-live.
- `spike_director.yml`, dispatch only, still holds `GEMINI_API_KEY` in one step. Its work is done; p3h-retire deletes it (P3h-6).

Workflow A's jobs. No job holds a secret and a write token together, and no job that holds a secret decodes an image (`tests/workflow_rules.py:32-47`):

| Job | Holds | Does |
|---|---|---|
| `generate` | `GEMINI_API_KEY` | Writes new scripts, or respecs approved ones |
| `validate` | nothing | Runs the queue tests on the scripts |
| `repaint-list` | nothing, **decodes images** | Repaint mode: lists the sprites on `main` that are missing or fail the key check |
| `paint` | the two Cloudflare secrets | Paints this run's scripts, or the listed sprites |
| `key-check` | nothing, **decodes images** | Keys the sprites and writes the key report |
| `direct` | `GEMINI_API_KEY` | Asks Gemini for a shot plan per script |
| `frames` | nothing, **decodes images** | Draws one JPEG per narration beat |
| `critic` | `GEMINI_API_KEY` | Sends the JPEGs to Gemini, asks for one new plan per failed script |
| `frames-final` | nothing, **decodes images** | Draws the redone scripts again |
| `critic-final` | `GEMINI_API_KEY` | Judges the redone scripts; writes the only artifact plans are taken from |
| `open-pr` | the write token | The only writer. Commits the scripts and images it accepts and opens the PR; runs no pipeline code |

Four modes; repaint wins over shots, and shots over respec:
- **weekly** (the cron): new scripts, all jobs but `repaint-list`.
- **respec**: a cast for approved scripts that have none, then as weekly.
- **repaint**: `repaint-list`, `paint`, `key-check`, `open-pr`. Images only.
- **shots**: `direct` to `critic-final`, then `open-pr`, for approved scripts with a cast and no shots. Scripts only.

In weekly and respec mode a failed `paint`, `key-check` or critic job means **no PR**, and a script the director or critic leaves out is not in the PR. Before Phase 3h a failed `paint` still opened one.

The render (`pipeline/render_one.py:44-59`) validates the script again, makes the voice and timings, then draws a script with `shots` through the shot library, one with only a cast through the toon scenes, and any other through paintings or diagrams.

The repo has been **public** since 2026-11-21 (owner decision O1 option b). Code, handoffs, this threat model, the images, workflow logs and artifacts are readable by anyone.

## 2. Assets

| Asset | Why it matters | State now |
|---|---|---|
| Approval integrity | Workflow B publishes any approved script on `main` that is due and has no record on the ledger (`pipeline/publish/pick.py:47-52`). Anyone who can put a file in `queue/approved/` or `queue/images/` on `main` changes what the channel publishes | Live |
| The approval PR (body and diff) | The owner approves on what the PR shows. Public: anyone can read and comment | Exists (`pipeline/script/batch.py:389-460`; `open-pr`) |
| YouTube OAuth client id, client secret and refresh token | Together they post public videos on the channel. Scope `youtube.upload` only | Environment secrets on `youtube` (owner setting) |
| Derived access token | About an hour of the same upload power | Only inside the upload step; masked |
| `GEMINI_API_KEY` | Quota theft. Cost only if its Google project ever gets billing | Repo secret, read by five jobs: `generate`, `direct`, `critic`, `critic-final` and the spike's `probe` |
| The checker model's free daily quota | The fact check, the director and the critic share it. When it runs out, scripts are left out | Limit unknown (P3h-5) |
| `CLOUDFLARE_API_TOKEN` | Workers AI on the owner's account: quota theft, and images made under the owner's name. No bill while there is no payment method | Repo secret, `paint` only |
| `CLOUDFLARE_ACCOUNT_ID` | An identifier, not a credential. Kept as a secret so GitHub masks it | Repo secret, `paint` only |
| Workers AI free daily allocation | When it runs out, a script with a cast has missing sprites and is left out | Live |
| Images in `queue/images/<id>/` | They become the video's picture. Public as soon as `open-pr` pushes the branch | Live |
| The publish ledger (`ledger` branch) | The only record of what went out; it binds the script blob (shot plan included), not the images (P3c-5) | Live once the owner bootstraps the branch |
| Hand-curated sources (`sources/*.yaml`) | The only facts the writer sees | Owner-reviewed |
| The channel and its standing | A strike, a spam flag or an inauthentic-content review ends or demonetises the project | Live from the first upload |
| `main` branch | Every scheduled workflow runs main's code, and the `youtube` environment admits only `main` | Yes |
| Pinned model weights | Loaded through pickle | Yes (`pipeline/constants.py:21-27`) |

No payment method exists on any account (PLAN.md section 3), so a stolen key or token cannot create a bill.

## 3. Trust boundaries

1. **The owner.** Holds every account and every setting in section 7, and approves scripts PRs.
2. **Claude Code agent sessions** on the owner's PC. They use the owner's git and `gh` credentials. Since 2026-12-25 they also **merge green, reviewed PRs themselves**; that scripts PRs wait for the owner is a written rule, not a control (P3h-1).
3. **GitHub Actions runners.** Execute whatever workflow file is on the pushed or dispatched ref.
4. **Upstream code and data.** PyPI, the PyTorch CPU index, Hugging Face, the whisper and spaCy model URLs, the Ubuntu mirror, GitHub release downloads, Dependabot PRs.
5. **Source files into the writer.** Hand-curated and owner-reviewed.
6. **Model output.** Untrusted data: the scripts, the shot plans, the critic's verdicts and reasons, and the images Flux makes.
7. **The Workflow A artifacts.** `weekly-scripts`, `repaint-list`, `weekly-images`, `weekly-keys`, `weekly-directed`, `weekly-frames`, `weekly-judged`, `weekly-frames-final` and `weekly-final`. A job that decodes images is treated as hostile: it could replace or delete any artifact of the run and set its own outputs.
8. **External APIs.** Gemini (now with images); Google's OAuth token and YouTube upload endpoints; Cloudflare Workers AI.
9. **Workflow B job hand-overs.** As in version 3.1.
10. **The `ledger` branch into Workflow B.** As in version 3.1.
11. **The public.** Anyone can read the repo, logs and artifacts, comment on PRs and open fork PRs. Fork PR runs get a read token and no secrets.

## 4. STRIDE by boundary (as built)

### 4.1 Script JSON into the render (boundary 6, rendered side)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / EoP | Command injection: a script word or title containing shell metacharacters reaches a shell | Low / high | **Mitigated.** FFmpeg runs from argument lists, never a shell (`pipeline/render/compose.py:416`, `:475`; `pipeline/visuals/shots/__init__.py:133-141`; `pipeline/visuals/toon/sprites.py:74-76`). |
| Tampering | Filtergraph injection through the captions, scenes or fonts path | Low / medium | **Mitigated.** `compose.py:39-42` escapes for the option parser and quotes for the filtergraph; the critic frames use the same function (`shots/__init__.py:119-123`). Paths are built by the pipeline. |
| Tampering | ASS injection through override tags or a newline in captions | Medium / low (visual only) | **Mitigated.** `escape_ass_text` (`pipeline/render/captions_ass.py:29`); control characters are rejected before the voice step (`pipeline/script/validate.py:277-291`, `render_one.py:44-47`). Other drawn text: 4.14. |
| Tampering | Path traversal through `id` | Low / medium | **Mitigated.** `pipeline/schema.py:14` restricts `id` to `[a-z0-9-]`, `:30` does the same for a cast id; the image folder is `IMAGES_DIR/<id>` (`render_one.py:50`). |
| Denial of service | A very long script runs Kokoro and FFmpeg to the timeout | Medium / low | **Mitigated.** Caps checked before any step (`validate.py:294-325`); compose, the shot frames (`SHOTS_RENDER_TIMEOUT_S`) and the job have timeouts. |
| Information disclosure | The `render.yml` `script` input is any path; a non-JSON file's content can appear in the error | Low / low | **Accepted.** No secret on disk, only repo writers can dispatch. |

### 4.2 Upstream code and weights into the runner (boundary 4)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / EoP | A poisoned Kokoro checkpoint or voice file (pickle) | Low / high | **Mitigated.** Pinned revision and a sha256 per loaded file (`constants.py:21-27`), checked before anything loads it (`pipeline/voice/kokoro.py:62-63`, `:77-87`). |
| Tampering / EoP | A poisoned whisper `small.en` checkpoint | Low / high | **Mitigated by upstream behaviour only.** openai-whisper checks its own sha256 while pinned. |
| Tampering / EoP | Dependency confusion between the PyTorch index and PyPI | Low / high | **Mitigated.** torch installs alone with `--no-deps` from the CPU index, then everything else from PyPI only (`daily_publish.yml:52-53`, `render.yml:37-38`). |
| Tampering / EoP | A malicious transitive release in a job that holds a secret | Low / high | **Mitigated.** All seven jobs that hold a secret install only `requirements-generate.txt` with `--require-hashes`. Residual, accepted: a Dependabot PR that bumps a hashed pin brings the new hash with it. |
| Tampering / EoP | **P3h-4: a poisoned pip cache in a job with the Gemini key.** `generate` restores the pip cache (`cache: pip`), and so does the spike's `probe`. Scenario: a crafted sprite takes over FFmpeg in one of the four decoding jobs on `main`; that code saves a cache entry in the scope `generate` reads; a later run unpacks it before the key step. Phase 3g brought the first such job, Phase 3h three more | Very low / low (quota) | **Gap P3h-4.** `--require-hashes` checks what pip downloads, not files a cache archive puts elsewhere. How far the pinned setup-python action limits that was not verified. `paint` and the other keyed jobs restore no cache (`tests/test_weekly_modes.py:194-196`). |
| Tampering | **P1-4 heavy half: a malicious release in the render job's dependencies alters the published video** | Low / high | **Mitigated, with residuals (P4b-1).** The go-live gate stays until a green `render.yml` run is recorded as the Linux proof. |
| Tampering | The render job's pip cache is seeded by an unhashed install | Low / high | **Mitigated for wheels, residual in P4b-1.** As in 3.1. |
| Tampering | **P3h-14: the same poisoned cache in the daily render.** The `render` job of `daily_publish.yml` restores a pip cache (`:39-43`) and the model cache (`:55-59`) on `main`, the scope the four decoding jobs share. Code planted there could change the MP4 that `upload` then publishes | Very low / high | **Gap P3h-14.** The job holds no secret, and pip and the model loader check hashes, but not files an archive puts elsewhere (not verified, as in P3h-4). |
| Tampering | **P3h-10: unhashed pytest.** `validate`, `frames` and `frames-final` install `pytest==9.2.0` without hashes. A malicious pytest dependency could pass a bad script or forge frames | Low / low | **Gap P3h-10.** No secret, no write token. `open-pr` still compares scripts, and the render validates again. |
| Tampering | Compromised third-party Action | Low / high | **Mitigated.** Every `uses:` pinned to a full commit SHA (`tests/workflow_rules.py:95-97`). |
| Tampering | Compromised apt package (ffmpeg, espeak-ng) | Very low / high | **Accepted.** Signed Ubuntu mirror, not pinned. Not installed in any job with a secret. |
| Tampering | The weekly audit installs unhashed packages | Low / low | **Accepted.** Read token, no secret, no artifact. |

### 4.3 Actions runners and workflows (boundary 3)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| EoP | A step writes to the repo with the job token | Low / high | **Mitigated.** Workflow-level `contents: read`; write permissions only through `WRITE_JOBS` (`tests/workflow_rules.py:32-36`): `open-pr`, `claim` and `record`. |
| EoP / Information disclosure | A secret reaches a job that can write, or one that decodes images | Low / high | **Mitigated.** Secrets only through `SECRET_JOBS` (`tests/workflow_rules.py:37-47`), each in one step's env; no job is in both lists. The four decoding jobs are in neither. |
| Tampering | Expression injection through a branch name, input or job output | Low / high | **Mitigated.** No `${{ }}` inside `run:` (`tests/workflow_rules.py:99-100`). |
| Information disclosure / EoP | `pull_request_target` runs untrusted PR code with secrets | Low / high | **Mitigated.** Forbidden. |
| EoP | **P1-1: a pushed or dispatched branch runs its own workflow copy with a secret.** Scenario: an agent session pushes a branch whose `weekly_scripts.yml` posts a secret to an outside host, then dispatches it. CI flags it only after the run. `--ref <branch>` and re-running an old run open the same door | Medium / critical for YouTube, low for Gemini and Cloudflare | **YouTube: owner setting** (the `youtube` environment's main-only rule, section 7 item 5). **Gemini and Cloudflare: Accepted** as repo secrets (D1 option c; G3). |
| Denial of service | CI drains the minutes | | **Closed.** Public repos are unmetered; Workflow A never overlaps with itself. |
| Information disclosure | Workflow logs and artifacts are public | Low / low | **Accepted.** They now also hold plans, frames and reasons for scripts that were left out. All of it is made from public facts; artifacts last 3 days. |
| Tampering | **P3h-7: model text in a log as a workflow command.** The runner reads `##[name]` anywhere in a line. Scenario: a rejected writer answer holds `##[add-mask]1`, the log line quotes it, every "1" is masked and an artifact id output is dropped | Low / low (the run stops at an id check, or shows false notes) | **Partly mitigated.** `shots_job` breaks every "#[" in its report and error line; the three file name checks print `?` for odd characters. **Gap P3h-7** in six other places: `batch` and `respec` (in `generate`, beside the key), `paint` (quotes a Cloudflare error), the preflight, `pipeline.visuals.shots`, and pytest's output when a script fails the queue tests. No secret can leak this way. |
| Information disclosure | **P3h-8: a secret with a line break inside it reaches a log.** `gemini.py:108` and `flux_cf.py:97-101` strip only the ends. Python then raises a ValueError that quotes the header, and neither client catches it (`gemini.py:166`, `flux_cf.py:128`). In `generate` and `paint` that is a traceback; `shots_job` prints up to 120 characters of it | Very low / low (quota) | **Gap P3h-8.** Only a badly pasted secret does this, so it matters at the next rotation. GitHub's masking is then the only control; whether it hides the escaped form was not tested. |
| Information disclosure | Upload logs are public | Low / low | **Mitigated, with an accepted residual.** As in 3.1. |

### 4.4 Agent sessions and `main` (boundary 2)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| EoP / Tampering | **P1-2: anything pushed to `main` reaches the publishing token on the next scheduled run** | Medium / critical | **Repo half mitigated; the rulesets are an owner setting and a go-live gate** (section 7 item 6). The deny rules match command prefixes only, so they are a second line, not the control. |
| EoP / Tampering (approval bypass) | **P3h-1: an agent session merges what the owner should have seen.** The `main` ruleset asks for a PR and a green check, not for a person. Since 2026-12-25 the orchestrator merges green, reviewed PRs with the owner's `gh`: code, workflow files and repaint PRs (images). Scenario: a session misled by text in a log or PR comment merges a scripts PR, or a change to `daily_publish.yml`. On the next due day it runs with the YouTube tokens | Low / critical | **Gap P3h-1.** Earlier versions leaned on "the owner reviews and merges every PR" and "reads every workflow change line by line". Neither holds now. GitHub cannot tell the owner and an agent apart, since both use one account. |
| Tampering (approval bypass) | A file lands in `queue/approved/` or `queue/images/` on `main` by any path other than a merged scripts PR | Medium / critical | **Owner setting (P1-2).** Task branches touching `queue/` fail the scope check. |
| Tampering | An agent dispatches `daily-publish` or `weekly-scripts` with the owner's `gh`, or re-runs an old run | Low / medium | **Owner setting (deny rules).** A dispatch by file name or workflow id is not matched. |
| Tampering | A task branch edits `ci.yml` to drop the scope check | Low / high | **Was accepted because the owner reads every workflow change; now part of P3h-1.** |
| Spoofing | An owner message typed in a task window is misread as a decision | Medium / medium | **Mitigated** by process (lessons.md 2026-11-15). |
| Repudiation | Which session or run made which change | Low / low | **Mitigated for commits** (git history, handoffs, the outcome log). A merge by an agent shows as the owner's. |

### 4.5 Sources and model output into scripts (boundaries 5 and 6)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering | Prompt injection through a source fact | Low / high | **Mitigated, with residuals.** Facts in a delimited data block, `validate.problems`, exact and meaning fact checks (as of 3.1). |
| Tampering | A link that the URL check misses | Low / high | **Mitigated; P2-3 closed** (`validate.py:262-291`). The same rules cover image and cast prompts, overlay, diagram, cue and shot text. |
| Tampering | **The director's answer carries something the renderer should not draw** | Low / medium | **Mitigated.** Kinds, marks, directions, outfits, stages, poses, tints and settings are closed lists (`schema.py:118-247`), and unknown fields are refused. Subjects must be cast ids (`schema.py:293-300`). The only free text is `number`, `start` and `end`: at most 24 characters, no braces, no URL, and words the beat says (`validate.py:218-227`). A place must be a name in `assets/geo/world.json` (`:231-233`). A plan is used only if it passes all of this (`pipeline/script/director.py:126-149`), and the render checks it again. |
| Tampering (approval bypass) | **P3h-3: the PR body does not show the shot plan.** "## Shots" gives each script's id and how many beats passed, not what is shown. A place is checked against the map, not against its beat or the cited facts. Scenario: the director lights up Crete for a beat about Antarctica, the critic lets it pass, and the owner approves on a phone without opening the JSON diff | Medium / medium (a wrong fact on the channel) | **Gap P3h-3.** The critic's "does it show the idea" question is the only check. `versus` (which side is crossed out) has the same weakness. Toon scenes do check a place against the facts (`batch.py:228-234`, `:249`). |
| Tampering (approval bypass) | The PR shows less than what gets published, other fields | Medium / high | **Mitigated; P3c-1 closed.** The body shows every spoken and published text, the cast prompts, and the `Text:`, `Spec:`, overlay and diagram lines as code spans (`batch.py:389-411`). Statement numbers are checked against the facts. Residual, low: only digits are checked, not "half" or zero to nine in words. |
| Tampering | PR body injection (Markdown, HTML, mentions) through the batch body | Medium / medium | **Mitigated.** Model text sits in code spans or fences whose ticks outnumber any run inside (`batch.py:335-350`). The paint report (`pipeline/visuals/paint.py:196-204`) and the shots report (`shots_job.report`) do the same. The key report does not: P3h-2. |
| Tampering / Denial of service | **P3h-2: the key report goes into the weekly PR body raw and with no cap.** (a) Hostile code in `key-check` writes an open HTML comment or a fence, which hides "## Shots" after it, or writes a false "## Shots" of its own. That list is the only place that says which scripts were dropped, since the batch body still describes them. (b) Size: a full batch body (60,000), paint report (3,000), shots report (2,400) and headings leave about 90 characters under GitHub's 65,536; 32 sprite flags take about 4,500. `gh pr create` then fails after the push: no PR, and a leftover `scripts/<day>` branch blocks a rerun that day | Very low (a), low (b) / low | **Gap P3h-2.** Text from an honest run can only add formatting or a mention, since scripts hold no `<` and no URL. Repaint mode already shows the report as inert, capped text (`inert` in the last `open-pr` step). |
| Tampering | The artifact changes already-approved scripts | Low / high | **Mitigated; P2-2 closed.** The shared copy step (4.7). |
| Tampering (approval bypass) | The approval PR gets no CI before merge | Low / medium | **Mitigated; P2-4 closed.** `validate` runs the queue tests, `frames` and `frames-final` run them again on the plans, and `open-pr` accepts nothing after that but `shots` (4.7). |
| Spoofing | A source cites an HTTP or lookalike page | Low / medium | **Mitigated** (`schema.py:353`); lookalikes left to review. |

### 4.6 Gemini API (boundary 8)

What leaves for Google, all on the free tier, whose content Google may use to improve its products (PRD.md section 7, read 2026-11-16):
- From `generate`, as before: the source facts and the script text for the fact check.
- **New, from `direct`** and the redo in `critic`: each beat's text, the cast ids and prompts, the loop line, and in a redo the old plan and the critic's reasons.
- **New, from the critic jobs**: each beat's text and one JPEG per beat, 540 px wide, at most 200,000 bytes, with dates and numbers drawn in but not the captions.

None of it is personal data or a secret. It is made from public facts and our own drawings, and the artifacts holding it are public anyway. The orchestrator handoff records that the owner accepts sending frames; section 7 item 1 confirms it.

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Information disclosure | The key in a log, an error or a redirect | Low / low | **Mitigated.** Header only, redirects refused (`pipeline/script/gemini.py:39-46`), error bodies redacted before they are cut (`:205-223`), attempt logs hold counts only (`:184-186`). Exception: P3h-8. |
| EoP | The keyed critic jobs handle files from a job that decodes hostile images | Low / low | **Mitigated.** They never decode an image. A link, a non-file, a file over 200,000 bytes or any read error counts as a missing frame (`shots_job._frames`); the JPEG magic is checked before the request (`pipeline/visuals/critic.py:77-81`). Relies on safe extraction (4.7, P3h-11). |
| Tampering | Text drawn in a sprite, or in the narration, tells the critic to pass everything | Low / low | **Accepted.** The worst case is a weak video passing the critic; the owner still reviews the PR. |
| Tampering | A malformed or partial critic answer lets a script through | Low / low | **Mitigated, fails closed.** One verdict per beat, real booleans, no repeats (`critic.py:88-114`). Any error, missing frame or second fail leaves the script out. P3h-12: a broken character in a reason makes `critic.judge` raise pydantic's error instead of its own; `shots_job.critic` catches it, so it costs one script. |
| Denial of service | **P3h-5: the checker model's free daily limit is unknown.** Fact check, director and critic can now make up to 56 HTTP requests on it in one run (`constants.py:858-871`). A dispatch on the same Pacific day adds more | Medium / low (scripts left out) | **Gap P3h-5.** P2-6 was closed when only the fact check used this model. It fails closed: a daily-quota answer stops the calls, and call caps and timeouts bound the rest. |
| All | Billing appears on the key's project | Low / medium | **Owner setting** (section 7 item 8). |

### 4.7 The Workflow A artifacts (boundary 7)

**How artifacts are bound.** Every download names the artifact id its producer put out, and runs only when that producer succeeded. A job that replaces an artifact gives it a new id, so the old one is not found and the run stops. (That replacing gives a new id is the Architect's reading of the action's README at the pinned commit.) A hostile job could still set its own outputs, and an empty id or "1,2" would fetch several artifacts, so each job first checks that every id it uses is digits only.

**Why the id of another artifact is harmless.** Only the job that owns an output can set it, and of the decoding jobs only the target list, the key report and the two sets of frames come from one. A hostile job could have uploaded those same bytes itself, into the same folder, under the same checks. The worst case is a missing key report, or a script judged on wrong pictures. Scripts, paintings and the final plans come from jobs that decode nothing.

**What `open-pr` accepts.**
- Scripts: regular files with a plain name. In weekly mode new ones, and nothing that changes an approved script. In respec mode a cast and its visual data on a script that had none.
- Plans: from `weekly-final` only, for a script this run brought in (in shots mode, one on `main`), with no shots before. Nothing but `shots` may differ, compared with `jq`. A script missing from `weekly-final` goes back to what `main` has, images included.
- Images: `<id>/<1-99>.jpg` for a new script, `<id>/<cast id>.jpg` for a new or respecced one. In repaint mode only a cast id that main's copy of the script has, JPEG magic, and at most 4,000,000 bytes.

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering | An artifact lands on a checkout and replaces repo files or code | Low / high | **Mitigated.** Every download goes to `runner.temp`; only the filtered steps bring files in, and they refuse links and odd names. Git hooks are off in the steps that commit. |
| EoP | **P3h-11: extraction itself.** All these checks run after the action has unpacked the zip. If the pinned `download-artifact` allowed `../` paths or wrote through links, a hostile `frames` artifact could overwrite code in the checkout before `critic` runs with the key, and a hostile key report could do so in `open-pr`, beside the write token | Very low / high | **Assumption, not verified** (Gap P3h-11). This review had no way to read or test the pinned action. |
| Tampering | A decoding job replaces the scripts, images or plans of the run | Very low / high | **Mitigated** by the ids and the final comparison (`tests/test_weekly_shots.py:297-379`). This also closes the p3h-repaint residual, where `repaint-list` could have planted a `weekly-images` artifact. |
| Tampering | **P3h-9: `open-pr` checks that `shots` is an object, not that the plan is valid.** In shots mode it also does not check again that main's script has a cast | Very low / low | **Gap P3h-9.** A bad plan would have to come from `critic-final`, which decodes nothing, or from a fault in it. The director's check and `frames` come first, and the render refuses a bad script, which costs a publish day. |
| Tampering | The untrusted repaint list steers the paint job | Low / low | **Mitigated.** Regular file, bounded size, each line matched against the id patterns, unknown sprites get no call, errors never quote a line (`paint.py:98-116`). |
| Tampering | `paint` repaints or uploads images of earlier weeks | Low / medium | **Mitigated.** It deletes `queue/images` from its checkout first and paints only this run's scripts or the listed sprites. |
| Denial of service | **P3h-13: a crafted sprite exhausts a decoding job.** The JPEG header is checked before FFmpeg (`sprites.py:73`), but the number and size of decoded frames is not capped | Very low / low | **Gap P3h-13**, already owned by p3h-shots-polish. 60 s decode timeout, 15 minute jobs, no secret. |

### 4.8 Workflow B: publish path and YouTube API (boundaries 8 and 9)

Unchanged from version 3.1 (references as of 3.1). The images reach the video through the `render` job's own `main` checkout; see P3c-5 in 4.12. The sent description ends with a hashtag line built by `pipeline/script/hashtags.py` from the tags: `#` plus letters, marks and numbers only, so the no-URL and no-angle-bracket rule still holds.

### 4.9 The `ledger` branch (boundary 10)

Unchanged from version 3.1.

### 4.10 The public (boundary 11)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / EoP | A fork PR adds a script or an image, or edits a workflow | Medium / critical if merged | **Mitigated with an owner setting.** Fork runs get a read token and no secrets; approval for outside contributors' runs (section 7 item 9). Agent sessions must never merge a fork PR (P3h-1). |
| Spoofing | A stranger comments on a PR with a "correction" or link the owner, or an agent, adopts | Low / medium | **Accepted** for the owner. For agents, part of P3h-1. |
| Information disclosure | The public repo shows this threat model's open gaps and ties the code to the channel | Medium / medium | **Accepted** with O1 (b). The channel never links the repo (F3). |

### 4.11 The Cloudflare token and the `paint` job (boundaries 3 and 8)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Spoofing / EoP | **Token theft from the `paint` job** | Low / low (quota theft, images under the owner's account) | **Mitigated in the repo.** One step's env, read-only job, no checkout credentials, hashed packages, no cache (`tests/test_weekly_images.py:54-72`), no image decoding. The branch and `main` paths are P1-1 and P1-2. |
| EoP | The token carries more than Workers AI | Low / high if it does | **Owner setting** (section 7 item 8). Nothing in the repo can see the scope. |
| EoP | Repo secret or environment secret limited to `main`? | | **Optional (P3c-4, low).** It only stops P1-1, whose worst case here is a used-up allowance. Needs an Architect change to the locked `ENVIRONMENT_JOBS`, and would have to cover the Gemini jobs too. |
| Information disclosure | The token in a log, an exception or the PR body | Low / medium | **Mitigated.** Authorization header only (`pipeline/visuals/flux_cf.py:88-93`); errors re-raise with the exception type only (`:120-130`); error bodies are redacted, then clipped to 200 characters (`:143`, `:150`). Exception: P3h-8. |
| Tampering | The account id turns the request into another host or path | Very low / high | **Mitigated.** Fixed host (`constants.py:175-176`); the id must be 32 lowercase hex characters (`flux_cf.py:24`, `:81-82`). |
| Information disclosure | A redirect re-sends the token to another host | Very low / high | **Mitigated.** Every redirect is refused (`flux_cf.py:32-39`). |
| Denial of service | Cloudflare hangs, 429s or 5xxs; the daily allocation runs out | Medium / low (scripts left out) | **Mitigated, fails closed since Phase 3h.** Timeout, one retry, a quota answer stops the batch at once (`paint.py:58-68`), at most 32 images a run (`constants.py:193`). A quota stop ends the job green: a script with a missing sprite then gets no frames, so `critic` leaves it out, and with none left the run is red. A failed or timed-out `paint` opens no PR. |

The time-boxed exception for the `paint` job on `spike/p3d-toon` ended 2026-12-08. Rule kept: never push a ref with that name, since `spike_toon.yml` at the archived tag triggers on it and would run with the Cloudflare secrets.

### 4.12 Cloudflare answers, image prompts and images in the repo (boundaries 6, 8 and 11)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / DoS | Cloudflare returns a huge, malformed or non-JPEG answer | Low / medium | **Mitigated.** Body read at most one byte past the cap (`flux_cf.py:110-112`), strict base64 (`:165`), size, JPEG magic and side limits (`:172-206`). Only then is the file written (`paint.py:64-74`). Pixels are decoded only in jobs with no secret. |
| Information disclosure | Model-written image prompts go to a third party | Low / low | **Mitigated.** They come from public facts, pass the text rules and are capped (`validate.py:403-410`, `:470-483`); `flux_cf.py:86-87` caps the sent prompt again. |
| Tampering (approval bypass) | Scene image prompts are not in the PR body | Low / low | **Accepted.** The image is what gets published, and the diff shows it. Cast prompts are in the body. A prompt edited in the PR does not repaint (runbook section 8). |
| Tampering | **Text in an image that the URL rules cannot read**, such as a small sign with a site name | Low / medium | **Accepted, by review of the images.** Both style prefixes ask for no text (`constants.py:186-188`, `:323-328`). Repaint PRs may be merged by an agent, so nobody promises a human look there (P3h-1). |
| Information disclosure / reputation | Images are public before review and stay public in git history | Low / medium | **Accepted.** Runbook section 8: close the PR and ask GitHub Support if an image must go. |
| Denial of service | Repo growth; no pruning | Low / low | **Accepted.** Per-file cap 4 MB, at most 32 images a run. Revisit when the tree passes about 500 MB. |
| Repudiation / Tampering | **P3c-5: the ledger does not bind the images.** The claim stores `script_sha` only (`daily_publish.yml:145-148`). A change to `queue/images/<id>/` after approval, a repaint PR included, changes the published picture, and later nobody can tell which images went out | Low / medium | **Gap P3c-5, low.** Fix: `render` outputs the tree id of `queue/images/<id>`, `claim` stores it, `upload` checks it again. |

### 4.13 Image inputs in the render job

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / EoP | Image path injection into the FFmpeg command or filtergraph | Very low / high | **Mitigated.** Each painting is its own `-i` argument (`compose.py:262`); the graph names inputs by index only (`:219`). A sprite is decoded on its own (`sprites.py:74`). Paths come from validated ids. |
| Denial of service | A slow or huge compose | Low / low | **Mitigated.** At most 8 paintings per script (`validate.py:416-417`); fixed scale before zoompan (`compose.py:219`); timeouts with the partial log kept (`:472-479`). |
| Tampering / Information disclosure | **P3c-3: the render trusts files in `queue/images/<id>/`.** `plan_shots` accepts any `is_file()` path, symlinks included (`pipeline/visuals/router.py:82-83`), and FFmpeg picks its decoder by content. Scenario: a merged commit adds a symlink to a runner file; at worst a local file is read into the video | Very low / low | **Gap P3c-3, low.** Closed for non-JPEG sprites, since `sprites.decode` checks the header first (`sprites.py:73`); a link to a real JPEG still passes. Open for paintings. No secret in this job, and it needs a merge to `main`. Fix: refuse links, and run `flux_cf.image_size` on paintings too. |

### 4.14 Text drawn on screen (render and frames jobs, boundary 6)

Everything here is checked by `validate.problems` again at render (`render_one.py:44-47`).

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering | ASS override injection through an overlay, diagram, statement, counter or shot text | Medium / low (visual only) | **Mitigated.** Every model string goes through `escape_ass_text`: overlay label (`overlays.py:191`), diagram labels, steps and statement (`diagram.py:128`, `:218-220`, `:300`), toon counter label (`toon/scene.py:387`), and through `ass_kit.py:96` set text, a shot's number (`shots/posed.py:122-130`) and its dates (`shots/moving.py:190-209`). Control characters are rejected first; shot text may hold no brace or backslash either. |
| Tampering | **P3c-7: count-up numbers are written unescaped** (`overlays.py:97-114`, `:168`) | Low / low | **Mitigated only through validation** (`validate.py:77-83`, `:360-370`). Fix: escape the suffix in `_frames`. |
| Tampering / DoS | Unbounded visual data | Low / low | **Mitigated.** Allowed keys per template, item counts, text caps and value formats (`validate.py:328-457`); cast, members, beats and grid cells (`:470-525`); one shot per beat (`:201-202`), at most 12 drawn copies whatever the count. |
| Tampering | Asset files (set YAML) load code | Very low / medium | **Mitigated.** `yaml.safe_load` into a pydantic model (`pipeline/visuals/art.py:120`). |

## 5. Seeded threats for later phases

- **A new image, video or model provider** (image-to-video, Blender, a fallback to Flux): its own plan, CSO and Auditor pass; a one-step secret in a read-only job, a fixed host, no redirects, body and media caps, as in `flux_cf`. Video clips need format and size checks before FFmpeg and a forced demuxer.
- **Instagram, TikTok, alerts, automatic ingest:** environment secrets per token with minimum scopes, a single-repo secrets-only PAT with an expiry for the Instagram refresh, the webhook URL in Secrets, code spans and URL checks for ingest, per-platform ledger records with claim before upload and run binding.

## 6. Open gaps, ranked

No open gap blocks a first `shots` dispatch: that mode skips `generate`, `paint` and `key-check`, so there is no key report and no key beside a cache. Two things must be true first. `p3h-shots-job` must be on `main` before or together with p3h-workflow-a. And the first run of the new jobs may be the Wednesday or Saturday cron, not a dispatch, so "before the first weekly run" below means before the first cron after that merge.

| ID | Severity | Gap | Fix hint | Close before |
|---|---|---|---|---|
| P1-2 | **Critical** until on | The `main` and `ledger` rulesets are unconfirmed (4.4) | Section 7 item 6 | Go-live (R17) |
| P3h-1 | **High** | Agent sessions merge PRs with the owner's account, so no control forces a human look at scripts, images or workflow files (4.4) | Owner's choice, section 7 item 2: deny `gh pr merge` again, or give agents their own GitHub account and require the owner's review for `queue/**` and `.github/**` | Go-live |
| P1-1 | High, owner setting | The `youtube` environment's main-only rule is unverified (4.3) | Section 7 item 5 | Go-live |
| P1-4 | Medium | No recorded green Linux run of the render lock (4.2) | Record the id of a green `render.yml` run with QA passed; there have been candidates since version 4 | Go-live |
| P3h-3 | Medium | The PR body does not show the shot plan, and a place is not checked against its beat or facts (4.5) | Require the place in the beat (`_phrase_in`) or in a cited fact; add one short line per beat to the PR body, inside its cap | Go-live |
| P3h-4 | Low | Pip cache restored beside `GEMINI_API_KEY` in `generate`; the spike's `probe` too (4.2) | Drop `cache: pip` (and its path line) in `generate`; P3h-6 removes the other | First weekly run |
| P3h-14 | Low | The daily render restores caches that image-decoding jobs could have written (4.2) | Drop both caches in `daily_publish.yml` (a slower run, and the locked cache tests may need a change), or the owner accepts it | Go-live |
| P3h-2 | Low | The key report is raw and uncapped in the weekly PR body; replaces the open half of P3c-2, whose paint half is closed by the caps (4.5) | Use the existing `inert` for it with a small cap, lower another cap so the sum fits 65,536, and check the body size before `git push` | Go-live |
| P3h-11 | Low, unverified | Safe extraction by the pinned `download-artifact` is assumed (4.7) | Read the pinned source, or test one crafted zip in a scratch workflow with no secret, and record the result | Go-live |
| P3h-5 | Low | Daily limit of the checker model unknown; one run can use 56 requests (4.6) | The owner reads it in AI Studio; lower the call caps if it is under 56 | Go-live |
| P3h-6 | Low | `spike_director.yml` still holds the key (section 1) | Delete the workflow file now, or at p3h-retire; do not dispatch it meanwhile | Go-live |
| P3h-13 | Low | Sprite decoding has no pixel or frame cap (4.7) | In p3h-shots-polish: `-max_pixels` and `-frames:v 1` | With that task |
| P3h-9 | Low | `open-pr` checks only that `shots` is an object, and not the cast in shots mode (4.7) | Add the cast clause to `planned`; run the queue tests on `weekly-final` in a job with no secret | Later |
| P3h-7 | Low | "##[" reaches the log from `batch`, `respec`, `paint`, the preflight, `visuals.shots` and pytest (4.3) | One shared helper that breaks "#[", as `shots_job` does; filter pytest's output | Later |
| P3h-8 | Low | A line break inside a secret can reach a log (4.3) | Refuse a key or token that is not printable ASCII, naming the variable only, in both clients | Next key rotation |
| P3h-10 | Low | Unhashed pytest in three jobs with no secret (4.2) | A hashed lock with pytest | Later |
| P3h-12 | Low, contained | `critic.judge` raises the wrong error on a broken character (4.6) | Raise `CriticError`, with a regression test | Later |
| P3c-3 | Low | The render accepts links and non-JPEG paintings (4.13) | See 4.13 | Next router or compose change |
| P3c-4 | Low | Optional main-only environment for the Gemini and Cloudflare secrets (4.11) | | Owner's choice |
| P3c-5 | Low | The ledger does not bind the images (4.12) | See 4.12 | Owner's choice, after go-live |
| P3c-7 | Low | Count-up numbers unescaped (4.14) | See 4.14 | Next overlays change |
| P4b-1 | Low | openai-whisper and stable-ts build from sdist with an unhashed backend | As in version 3.1 | Next edit of the render locks |
| P3c-1 residual | Low | Number words, units and "half" are not checked in a statement line (4.5) | | Next batch or validate change |

Closed since 4.1: the paint half of P3c-2 and the p3h-repaint artifact residual. Closed earlier: P1-3, P1-5, P1-6, P2-1 to P2-5, P3c-1, P3c-6, P4-1, P4-2. P2-6 is reopened as P3h-5.

## 7. Owner sign-off checklist

New in version 5. These are decisions, please answer each:

1. **Google sees more.** Still pictures of every new video and its narration now go to Gemini's free tier, where Google may use them to improve its products. There is no personal data in them. Confirm you accept this.
2. **Who merges.** Agent sessions now merge PRs with your account. Nothing technical stops one from merging a scripts PR, new pictures, or a change to the workflow that holds the YouTube tokens. Before go-live, choose: (a) block `gh pr merge` for agents again and merge yourself; (b) give agents their own GitHub account, with your review required for the queue and the workflows; or (c) accept the risk in writing.
3. **What you approve.** In a scripts PR, read the "## Shots" list first: a script it calls left out is not in the PR, even though the text above still describes it. Until P3h-3 is fixed the body does not show what each scene draws, so open the script file to see it. Look at every image for lettering, faces and odd shapes.
4. **Gemini limit.** Read the daily limit of `gemini-3.5-flash-lite` at aistudio.google.com/rate-limit. One run can use 56 requests.

Settings only you can see, all needed before go-live:

5. The `youtube` environment holds the three `YOUTUBE_*` secrets, its deployment branch is `main` only, and no repo secret has those names.
6. Rulesets. `main`: no deletions, no force pushes, a pull request and the `check` status required, no bypass list. `ledger`: the branch exists, no deletions, no force pushes, no bypass, and not "restrict updates".
7. Claude Code deny rules. Version 4.1 recorded `gh pr merge` and `gh run rerun` as denied. The list this review session was given has neither; it does deny force pushes, pushes to `main` and `ledger`, and dispatching `daily-publish` and `weekly-scripts`. Confirm that this is what you want.
8. Accounts. No payment method on Google or Cloudflare, two-factor login on, the YouTube project separate from the Gemini one, the consent screen In production with only `youtube.upload`, and the Cloudflare token limited to Workers AI on the one account.
9. GitHub Actions: runs from outside contributors need approval, failure emails are on, and artifacts and logs are kept 30 days or less.
10. `daily-publish` stays disabled until go-live, and a green `render.yml` run is recorded first (P1-4).
11. Before making the repo private again, check GitHub's current docs: on the Free plan the main-only rule in item 5 may stop working.
