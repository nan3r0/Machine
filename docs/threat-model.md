# Threat Model

Version 4.1, 2026-12-04. Covers the pipeline after Phase 3c on top of Phase 4b: the painted render path (Cloudflare Workers AI Flux paintings committed to the repo, Ken Burns compose with image inputs, art overlays, programmatic diagram scenes, the `am_liam` voice), Workflow A with its new `paint` job, Workflow B (daily render and YouTube upload) on the bot-only `ledger` branch, the hash-checked render installs and the weekly audit. Method: STRIDE per trust boundary (HARNESS.md section 6b). Versions 4 (2026-12-03), 3.1 (2026-11-23), 3 (2026-11-22), 2 (2026-11-18, signed off 2026-11-21) and 1 (2026-11-16) are in git history.

What was re-checked for version 4, against `main` at 5d6e019 on 2026-12-03:
- Every row of sections 4.11 to 4.15 (new), section 5 and section 6.
- In 4.1, 4.2 and 4.5: the `compose.py`, `captions_ass.py`, `render.yml` and `weekly_scripts.yml` references, which moved, and the `on_screen_text` statement, which is no longer true.
- Spot checks in `daily_publish.yml` (`:22`, `:52-53`, `:165`, `:189`, `:224` unchanged).
- Every other reference in 4.3, 4.4 and 4.6 to 4.10 is as of version 3.1 (checked at #140) and was **not re-checked** in this pass.

Version 4.1 is a small update after p3c-statement-check (#270) and p3c-diagram-scenes (#271): P3c-1 closed with its residuals, `big_statement_events` added to 4.14, and the `router.py`, `diagram.py` and `batch.py` references moved by those two PRs updated. Other `validate.py` references outside the rows changed here were not re-checked.

On 2026-12-05 P3c-6 was closed by `docs/runbook.md` section 8 (branch docs/p3-closeout). That is a docs change only; no control or code reference changed.

On 2026-12-08 (branch docs/cso-followups), docs only, no control on `main` changed: the `spike/p3d-toon` exception ended (4.11); P1-1 names two more routes (4.3); the owner's Claude Code deny rules are recorded for P1-2 with their residual (4.4, section 7 item 3); the retired Pexels and Pixabay seeds are marked retired.

On 2026-12-12 (branch docs/p3g-wave5-closeout), notes for the next CSO refresh, for the Phase 3g writer, batch and respec changes (PRs #339, #340, #342, #343). No version bump and no sign-off yet:
- Respec (boundary 7, 4.7): the copy step of `validate`, `paint` and `open-pr` accepts an edit to an approved script that has no cast when the only differences are `cast` and each scene's `visual.data`, compared with `jq`. `jq` comes from the runner image; the workflow does not install or pin it. `open-pr` pushes a `respec/<day>-<run id>` branch as well as `scripts/<day>`, and `paint` paints the respecced scripts too.
- New prompt shapes (boundary 6, 4.5): the writer and the respec call ask for cast members (an id and a prompt) and flat per-scene toon fields (enums and short strings), with a per-scene word budget. All of it is cleaned in code and checked by validate. Neither call adds a second model call.
- Batch PR body (4.5): cast ids and prompts, the `Text:` lines and the `Spec:` line of a toon script are model text. They sit in code spans like the rest of the body, and the body keeps its `PR_BODY_MAX_CHARS` cap, which fails closed.

**Owner sign-off: signed off 2026-12-04 (PRD section 7).** Signing off version 4.1 replaces the pending 3.1 sign-off as a go-live gate (PRD R18), where go-live means leaving the daily schedule on unattended (`.harness/handoffs/p4b-plan.md`). Several controls live in GitHub, Google, Cloudflare or Claude Code settings that this review cannot see from the repo. Section 7 lists them for the owner to confirm.

Status values used below:
- **Mitigated**: a control exists in the repo today (file:line given).
- **Owner setting**: the control is a setting outside the repo. It is unverified here and listed in section 7.
- **Gap P1-n / P2-n / P4-n / P4b-n**: found at the end of Phase 1, 2, 4 or 4b; details in `.harness/handoffs/p1-cso.md`, `p2-cso.md`, `p4-cso.md` or `p4b-cso.md`.
- **Gap P3c-n**: found in this review; a proposed task in `.harness/handoffs/p3c-cso.md`.
- **Accepted**: a known risk the owner carries on purpose.
- **Seeded (Phase n)**: does not exist yet; the phase that adds the feature must handle it.

## 1. What the pipeline is now

Five workflows.
- `ci.yml` runs on pushes to `main` and `scripts/**`, on every pull request and by hand, with one concurrency group per PR (`.github/workflows/ci.yml:3-17`).
- `render.yml` is started by hand, installs only from the hashed render locks (`render.yml:37-38`) and uploads a rendered MP4 as an artifact.
- `weekly_scripts.yml` (Workflow A) has four jobs, so no job holds a secret and a write token together (`tests/workflow_rules.py:32-41`):
  - `generate` holds `GEMINI_API_KEY` with a read token (`weekly_scripts.yml:19-48`).
  - `validate` re-runs the queue tests on the artifact, no secret (`:53-114`).
  - `paint` (new) needs `validate`, holds `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` in one step's env with a read token, paints only this batch's new scripts and uploads `queue/images/` and the paint report as the `weekly-images` artifact, kept 3 days (`:118-201`).
  - `open-pr` has the write token and no secret. It copies the new scripts and only `queue/images/<new id>/<n>.jpg` and `<cast id>.jpg` files from the artifacts, appends the paint report to the PR body and opens the PR (`:205-331`). A failed `paint` does not stop the PR (`:207-208`).
  It stays disabled until the owner's first manual run.
- `weekly_audit.yml` runs weekly, by hand and on PRs that touch `requirements*.txt`, the Makefile or itself. Read token, no secret.
- `daily_publish.yml` (Workflow B) is as in version 3.1: `render`, `claim`, `upload` (the `youtube` environment) and `record`. The `render` job now reads the paintings from its `main` checkout at `queue/images/<id>/` (`pipeline/render_one.py:53`); Workflow B gains no secret and no network call for images.

The render path (`pipeline/render_one.py:32-64`): validate the script again (`:41-43`), Kokoro voice, alignment, captions, then `router.plan_shots` picks the paintings (`pipeline/visuals/router.py:61-98`). A `story` or `map` script with paintings gets Ken Burns shots, motion layers and art overlays; one with none falls back to the flat libass sets. A `chart` or `steps` script gets programmatic diagram scenes with zero Flux calls (`router.py:134-135`, `:152-167`): a scene with a diagram draws it with its statement line across the top, a scene without one draws only its statement, large.

The repo has been **public** since 2026-11-21 (owner decision O1 option b). Code, handoffs, this threat model, the paintings, workflow logs and artifacts are readable by anyone.

## 2. Assets

| Asset | Why it matters | State now |
|---|---|---|
| Approval integrity | Workflow B publishes any approved script on `main` that is due and has no record on the ledger (`pipeline/publish/pick.py:47-52`). Anyone who can put a file in `queue/approved/` or `queue/images/` on `main` changes what the channel publishes | Live |
| The approval PR (body and diff) | The owner approves on what the PR shows: the body for text, the diff for paintings. Public: anyone can read and comment | Exists (`pipeline/script/batch.py:303-362`, `weekly_scripts.yml:321-331`) |
| YouTube OAuth client id, client secret and refresh token | Together they post public videos on the channel. Scope `youtube.upload` only | Environment secrets on `youtube` (owner setting, section 7) |
| Derived access token | About an hour of the same upload power | Only inside the upload step; masked |
| `GEMINI_API_KEY` | Quota theft. Cost only if its Google project ever gets billing | Repo secret (D1 option c), allowlisted for `generate` |
| `CLOUDFLARE_API_TOKEN` (new) | Runs Workers AI on the owner's Cloudflare account: quota theft (the 10,000 neurons a day), and images made under the owner's account that could breach Cloudflare's terms. No bill while the account has no payment method | Repo secret (owner choice at G3), allowlisted for `paint` (`tests/workflow_rules.py:39`) |
| `CLOUDFLARE_ACCOUNT_ID` (new) | An identifier, not a credential. Kept as a secret so GitHub masks it | Repo secret, `paint` only |
| Workers AI free daily allocation (new) | When it runs out, the rest of the batch gets no paintings and falls back to the flat sets | From the first live run |
| Paintings in `queue/images/<id>/` (new) | They become the published video's picture. Public as soon as `open-pr` pushes the branch, before the owner looks at them | About 6 MB a week by plan estimate |
| The publish ledger (`ledger` branch) | The only record of what went out; it binds the script blob, not the paintings (P3c-5) | Live once the owner bootstraps the branch |
| Hand-curated sources (`sources/*.yaml`) | The only input the writer sees | Owner-reviewed |
| The channel and its standing | A strike, a spam flag or an inauthentic-content review ends or demonetises the project | Live from the first upload |
| `main` branch | Every scheduled workflow runs main's code, and the `youtube` environment admits only `main` | Yes |
| Pinned model weights | Loaded through pickle. The voice is now `voices/am_liam.pt` | Yes (`pipeline/constants.py:21-27`) |
| Instagram and TikTok tokens, the IG refresh PAT | Not present (later work) | No |

No payment method exists on any account (PLAN.md section 3), so a stolen key or token cannot create a bill. That holds for each Google key while its project has no billing account, and for the Cloudflare token while the account has no payment method and stays on the free Workers plan.

## 3. Trust boundaries

1. **The owner.** Reviews and merges every PR, holds every account and every setting in section 7.
2. **Claude Code agent sessions** on the owner's PC. They run with the owner's git and `gh` credentials, so they can push branches, push to `main` and `ledger`, merge PRs, dispatch workflows and re-run failed jobs unless a deny rule or ruleset stops them.
3. **GitHub Actions runners.** Execute whatever workflow file is on the pushed or dispatched ref.
4. **Upstream code and data.** PyPI, the PyTorch CPU index, Hugging Face, the whisper and spaCy model URLs, the Ubuntu mirror, GitHub release downloads, Dependabot PRs.
5. **Source files into the writer.** Hand-curated and owner-reviewed.
6. **Model output (Gemini) into scripts and the PR body.** Untrusted data. Now also image prompts, overlay labels and values, diagram items and the `on_screen_text` statement line, all of which reach the screen or a third party.
7. **The Workflow A artifacts**: `weekly-scripts` from `generate` to `validate`, `paint` and `open-pr`; `weekly-images` from `paint` to `open-pr` (new).
8. **External APIs.** Gemini; Google's OAuth token endpoint and the YouTube upload endpoint; **Cloudflare Workers AI** (new: a model-written prompt goes out, a JPEG comes back).
9. **Workflow B job hand-overs.** As in version 3.1.
10. **The `ledger` branch into Workflow B.** As in version 3.1.
11. **The public.** Anyone can read the repo, the paintings, logs and artifacts, comment on PRs and open fork PRs. Fork PR runs get a read token and no secrets.

## 4. STRIDE by boundary (as built)

### 4.1 Script JSON into the render (boundary 6, rendered side)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / EoP | Command injection: a script word or title containing shell metacharacters reaches a shell | Low / high | **Mitigated.** FFmpeg runs from argument lists, never a shell (`pipeline/render/compose.py:304-305`, `pipeline/render/qa.py:94` as of 3.1). |
| Tampering | Filtergraph injection through the captions, scenes or fonts path | Low / medium | **Mitigated.** `pipeline/render/compose.py:36-39` escapes for the option parser and quotes for the filtergraph; used for every `.ass` layer and the fonts dir (`:237-239`). Paths are built by the pipeline. |
| Tampering | ASS injection through override tags or a newline in captions | Medium / low (visual only) | **Mitigated.** `pipeline/render/captions_ass.py:35` escapes `\`, `{`, `}`; control characters are rejected before the voice step (`pipeline/script/validate.py:145-159`, `pipeline/render_one.py:41-43`). Scene text: section 4.14. |
| Tampering | Path traversal through `id` | Low / medium | **Mitigated.** `pipeline/schema.py:14` restricts `id` to `[a-z0-9-]`; the paintings folder is `IMAGES_DIR/<id>` (`render_one.py:53`); every Workflow B job re-checks the id (as of 3.1). |
| Denial of service | A very long script runs Kokoro and FFmpeg to the timeout | Medium / low | **Mitigated.** Caps checked before any step (`validate.py:162-189`, `render_one.py:41-43`); compose has its own timeout (4.13). |
| Information disclosure | The `render.yml` `script` input is any path; a non-JSON file's content can appear in the error | Low / low | **Accepted.** No secret on disk, `persist-credentials: false`, only repo writers can dispatch. |

### 4.2 Upstream code and weights into the runner (boundary 4)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / EoP | A poisoned Kokoro checkpoint or voice file (pickle) | Low / high | **Mitigated, re-checked for the `am_liam` re-pin.** Pinned revision (`pipeline/constants.py:21`) and a sha256 per loaded file, `voices/am_liam.pt` included (`constants.py:23-27`); the hash equals the LFS oid the Architect read from the HF tree (`.harness/handoffs/p3c-plan.md:113`). A voice with no entry is refused (`pipeline/voice/kokoro.py:62-63`); each file is hashed before anything loads it (`kokoro.py:77-87`). |
| Tampering / EoP | A poisoned whisper `small.en` checkpoint | Low / high | **Mitigated by upstream behaviour only.** openai-whisper checks its own sha256 while pinned. |
| Tampering / EoP | Dependency confusion between the PyTorch index and PyPI | Low / high | **Mitigated.** torch installs alone with `--no-deps` from the CPU index, then everything else from PyPI only (`daily_publish.yml:52-53`, `render.yml:37-38`). |
| Tampering / EoP | A malicious transitive release in a job that holds a secret | Low / high | **Mitigated for all three secret jobs.** `generate`, `paint` and `upload` install only `requirements-generate.txt` with `--require-hashes` (`weekly_scripts.yml:34`, `:179`, `daily_publish.yml:189`); `paint` restores no pip cache (`tests/test_weekly_images.py:68-72`). Residual, accepted: a Dependabot PR that bumps a hashed pin brings the new hash with it. |
| Tampering | **P1-4 heavy half: a malicious release in the render job's dependencies alters the published video** | Low / high | **Mitigated, with residuals (P4b-1). Go-live gate stays until the Linux proof is recorded.** Unchanged from 3.1; install lines now `render.yml:37-38`. |
| Tampering | The render job's pip cache is seeded by an unhashed install | Low / high | **Mitigated for wheels, residual in P4b-1.** As in 3.1. |
| Tampering | Compromised third-party Action | Low / high | **Mitigated.** Every `uses:` pinned to a full commit SHA (`tests/workflow_rules.py` as of 3.1); the `paint` job's checkout, setup-python, download and upload actions are pinned (`weekly_scripts.yml:125`, `:134`, `:174`, `:194`). |
| Tampering | Compromised apt package (ffmpeg, espeak-ng) | Very low / high | **Accepted.** Signed Ubuntu mirror, not pinned. Not installed in any secret job. |
| Tampering | The weekly audit installs unhashed packages | Low / low | **Accepted.** Read token, no secret, no artifact. |

### 4.3 Actions runners and workflows (boundary 3)

References as of 3.1 unless noted.

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| EoP | A step writes to the repo with the job token | Low / high | **Mitigated.** Workflow-level `contents: read`; job write permissions only through `WRITE_JOBS` (`tests/workflow_rules.py:32-36`): `open-pr`, `claim` and `record`. `paint` is read-only (`weekly_scripts.yml:122-123`, `tests/test_weekly_images.py:58`). |
| EoP / Information disclosure | A secret reaches a job that can write | Low / high | **Mitigated.** Secrets only through `SECRET_JOBS` (`tests/workflow_rules.py:37-41`): `generate`, `paint` and `upload`; no job is in both lists. The two Cloudflare secrets sit in exactly one step's env of `paint`, never the job env (`weekly_scripts.yml:188-192`, `tests/test_weekly_images.py:60-63`). |
| Tampering | Expression injection through a branch name, input or job output | Low / high | **Mitigated.** No `${{ }}` inside `run:`; `paint` passes paths through `$RUNNER_TEMP` only (`weekly_scripts.yml:184-192`). |
| Information disclosure / EoP | `pull_request_target` runs untrusted PR code with secrets | Low / high | **Mitigated.** Forbidden. |
| EoP | **P1-1: a pushed or dispatched branch runs its own workflow copy with a secret.** Scenario: an agent session pushes a branch whose `weekly_scripts.yml` adds a step that posts `secrets.CLOUDFLARE_API_TOKEN` to an outside host, then dispatches it. `SECRET_JOBS` fails in CI on that branch, which is detection after the run. Two more routes run a non-main workflow copy the same way: dispatching with another ref (`gh workflow run <workflow> --ref <branch>`), and re-running an old run, which uses the workflow file at that run's commit, not today's `main` | Medium / critical for YouTube, low for Gemini and Cloudflare | **YouTube: owner setting** (the `youtube` environment's main-only rule, section 7 item 1). **Gemini and Cloudflare: Accepted** as repo secrets (D1 option c; G3). Worst case for the Cloudflare token is the daily allocation used up and images made under the owner's account. See 4.11 for whether an environment is worth it. |
| Denial of service | **P1-5: CI drains the minutes.** | | **Closed.** Workflow A never overlaps with itself (`weekly_scripts.yml:12-14`); public repos are unmetered. |
| Information disclosure | Workflow logs and artifacts are public | Low / low | **Accepted.** `weekly-scripts` and `weekly-images` (3 days, `weekly_scripts.yml:48`, `:201`) hold what the public PR shows anyway. |
| Information disclosure | **Upload logs are public.** | Low / low | **Mitigated, with an accepted residual.** As in 3.1. |
| Tampering | Workflow command injection through the access token | Very low / medium | **Mitigated.** As in 3.1. |

### 4.4 Agent sessions and `main` (boundary 2)

Unchanged from version 3.1 (references as of 3.1). One addition to P1-2: a push to `main` that replaces `queue/images/<id>/<n>.jpg` changes an approved video's picture without touching the script blob that `claim` and `upload` check, so the ruleset is also what protects the paintings (P3c-5). Since p3g-paint-sprites, the same applies to a toon script's `queue/images/<id>/<cast id>.jpg` sprites.

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| EoP / Tampering | **P1-2: anything pushed to `main` reaches the publishing token on the next scheduled run** | Medium / critical | **Repo half mitigated; deny rules on (2026-12-08); the rulesets are an owner setting and a go-live gate** (section 7, items 2 and 3). The deny rules match command prefixes only, so `git push` from a checkout on `main`, `git push origin HEAD:main` or `gh workflow run <id-number>` get through; the rulesets remain the real control. |
| Tampering (approval bypass) | A file lands in `queue/approved/` or `queue/images/` on `main` by any path other than a merged owner-reviewed PR | Medium / critical | **Owner setting (P1-2).** Task branches touching `queue/` fail the scope check (`ci.yml` as of 3.1). |
| Tampering | An agent dispatches `daily-publish` or `weekly-scripts` from `main` with the owner's `gh`, or re-runs it | Low / medium | **Owner setting, deny rules on (2026-12-08).** A `weekly-scripts` dispatch also spends the Cloudflare and Gemini daily allowances; deny rules (section 7, item 3). Residual: a dispatch by workflow id number or file name is not matched. |
| Tampering | A task branch edits `ci.yml` to drop the scope check | Low / high | **Accepted.** The owner reads every workflow change line by line. |
| Spoofing | An owner message typed in a task window is misread as a decision | Medium / medium | **Mitigated** by process (lessons.md 2026-11-15). |
| Repudiation | Which session or run made which change | Low / low | **Mitigated.** Git history, handoffs, the outcome log; bot commits with fixed messages (`weekly_scripts.yml:314-329`). |

### 4.5 Sources and model output into scripts (boundaries 5 and 6)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering | Prompt injection through a source fact | Low / high | **Mitigated, with residuals.** As in 3.1 (facts in a delimited data block, `validate.problems`, exact and meaning fact-checks). |
| Tampering | A link that the URL check misses | Low / high | **Mitigated; P2-3 closed.** `pipeline/script/validate.py:130-159`. The same rules now cover image prompts, overlay and diagram labels and values (`validate.py:228-236`, `:264-265`). |
| Tampering (approval bypass) | **The PR shows less than what gets published** | Medium / high | **Mitigated; P3c-1 closed** (p3c-statement-check, #270). The body shows every published text field and the overlays and diagram items as code spans (`batch.py:298-332`). A `chart` or `steps` script draws each scene's `on_screen_text` on screen (`router.py:164`, `:166`; `pipeline/visuals/diagram.py:171-223`), and now: the body shows it on a `Text:` code-span line under that scene's narration (`batch.py:322-323`); validate caps it at `ON_SCREEN_TEXT_MAX_CHARS` in every template (`validate.py:192-194`) and counts it toward `DIAGRAM_TEXT_MAX_CHARS` (`:294`, `:314-316`); its numbers get the exact check against the scene's cited facts and a miss joins the diagram flag (`batch.py:211-215`, `:235-238`). The scenario this closed: Gemini writes a statement line with a number no fact supports, or "Scientists still can't explain it" over a solved mystery, and the owner approves on a body that never showed it. Residuals, both low and in `.harness/backlog.md`: (1) only digits are checked, so number words zero to nine, units and words like "half" pass unchecked; the owner reads them on the `Text:` line. (2) Backticks in a drawn field make its code span longer than the compact arithmetic assumes, so a body can exceed `PR_BODY_MAX_CHARS`; that fails closed (no PR that week), see the oversized PR body row below. |
| Tampering | PR body injection (Markdown, HTML, mentions) | Medium / medium | **Mitigated.** Model text in code spans whose ticks outnumber any run inside (`batch.py:333-396`). The appended paint report is code-spanned the same way (`pipeline/visuals/paint.py:83-91`). |
| Denial of service | An oversized PR body | Low / low | **Mitigated for the batch body, fails closed** (`batch.py:452-453`). Backticks in drawn fields can push a body over the cap: no PR that week (P3c-1 residual, backlog). The paint report is appended after that check (`weekly_scripts.yml:323-326`), see P3c-2 in 4.12. |
| Tampering | The artifact changes already-approved scripts | Low / high | **Mitigated; P2-2 closed** (`weekly_scripts.yml:69-102`, `:139-172`, `:225-258`). |
| Tampering (approval bypass) | The approval PR gets no CI before merge | Low / medium | **Mitigated; P2-4 closed** (`weekly_scripts.yml:53-114`). |
| Spoofing | A source cites an HTTP or lookalike page | Low / medium | **Mitigated** (`pipeline/schema.py:105`); lookalikes left to review. |
| Tampering | Gemini output tells the checker to pass every line | Low / medium | **Mitigated** (as of 3.1). |

### 4.6 Gemini API (boundary 8)

Unchanged from version 2: key only in a header with redacted errors, redirects refused (P2-5 closed), quota exhaustion mitigated (P2-6 closed, and p4d-gemini-quota-guard stops a batch early), billing on the key's project is an owner action.

### 4.7 The Workflow A artifacts (boundary 7)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering | `weekly-scripts` lands on a checkout and replaces repo files | Low / high | **Mitigated.** Every consumer downloads to `runner.temp` and brings in only new `*.json` scripts through the same filtered copy step, refusing links and odd names (`weekly_scripts.yml:64-102`, `:134-172`, `:220-258`; `tests/test_weekly_hardening.py:106-141`). |
| Tampering | `paint` repaints or uploads paintings of earlier weeks, or `weekly-images` carries files beyond this batch | Low / medium | **Mitigated.** `paint` deletes `queue/images` from its throwaway checkout before anything else (`:131-132`) and paints only untracked scripts (`:182-186`). `open-pr` copies only regular files matching `<id>/<1-99>.jpg` for an id this PR adds, and fails on anything else (`:269-300`); git hooks are off for that step and the commit step (`:270-273`, `:306-310`). |
| Tampering | The paint report injects into the PR body | Low / medium | **Mitigated.** `open-pr` refuses a linked report (`:324`); every line is fixed text, a script id and a flattened, clipped, code-spanned reason (`paint.py:83-91`). The report is capped at `PAINT_REPORT_MAX_CHARS` (5,000), and its flag lines also reach the job log. |

### 4.8 Workflow B: publish path and YouTube API (boundaries 8 and 9)

Unchanged from version 3.1 (references as of 3.1). The paintings reach the video through the `render` job's own `main` checkout; see P3c-5 in 4.12 for what the ledger does not bind. The sent description ends with a hashtag line (P1-3) built by `pipeline/script/hashtags.py` from the tags: `#` plus runs of Unicode letters, marks and numbers only, so the no-URL and no-angle-bracket rule still holds.

### 4.9 The `ledger` branch (boundary 10)

Unchanged from version 3.1.

### 4.10 The public (boundary 11)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / EoP | A fork PR adds a script or a painting, or edits a workflow | Medium / critical if merged | **Mitigated with an owner setting.** Fork runs get a read token and no secrets; owner setting: approval for outside contributors' runs (section 7, item 4). |
| Spoofing | A stranger comments on the approval PR with a "correction" or link the owner adopts | Low / medium | **Accepted.** |
| Information disclosure | The public repo shows this threat model's open gaps and ties the code to the channel | Medium / medium | **Accepted** with O1 (b). The paintings make the tie easier to spot (the same images appear in the videos); the channel never links the repo (F3). |

### 4.11 The Cloudflare token and the `paint` job (boundaries 3 and 8)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Spoofing / EoP | **Token theft from the `paint` job.** Code in that job reads the env and posts the token out | Low / low (quota theft, images under the owner's account) | **Mitigated in the repo.** The token is in one step's env (`weekly_scripts.yml:188-192`); the job is read-only (`:122-123`), keeps no checkout credentials (`:125-127`), installs only hashed packages (`:179`) and restores no cache (`tests/test_weekly_images.py:71-72`). The branch and `main` paths are P1-1 and P1-2. |
| EoP | The token carries more than Workers AI (another account, zones, DNS, Workers scripts) | Low / high if it does | **Owner setting** (section 7, item 9): the token lists only the Workers AI permissions on the one account. Nothing in the repo can see the scope; a wider token would still only be used for one endpoint, but a thief would get the rest. |
| EoP | **Repo secret or environment secret limited to `main`?** | | **Recommendation: not worth it now; revisit once P1-2 is closed (P3c-4, low).** Environment secrets with a deployment branch rule are free on GitHub Free for a **public** repo. The only threat they stop is P1-1, a branch run reading the token, and the token's worst case is a used-up daily allocation with no bill. Until the `main` ruleset is on, `main` is the same door, so an environment adds nothing. After P1-2 closes it is cheap, but it needs an Architect task, since `ENVIRONMENT_JOBS` is locked to `youtube` alone (`tests/test_workflow_safety.py:251`), and it only pays off if `GEMINI_API_KEY` moves with it (one `weekly` environment for `generate` and `paint`). |
| Information disclosure | The token in a log, an exception or the PR body | Low / medium | **Mitigated.** The token goes only in the Authorization header (`pipeline/visuals/flux_cf.py:88-93`); errors re-raise `from None` with the exception type only (`:120-130`); an error body is redacted before use (`:143`) and clipped to 200 characters (`:150`). GitHub masks secrets in logs only, not in PR bodies or artifacts, so that `replace` is the only control on the path into the paint report and the public PR. A quoted Cloudflare routing error could contain the account id: accepted, it is not a credential. |
| Tampering | The account id turns the request into another host or path | Very low / high | **Mitigated.** The host is fixed in `constants.py:141-142`; the only value put into it is the account id, which must be exactly 32 lowercase hex characters before any request (`flux_cf.py:24`, `:81-82`). There is no runtime URL check beyond that, and none is needed. |
| Information disclosure | A redirect re-sends the token to another host | Very low / high | **Mitigated.** The only opener refuses every redirect (`flux_cf.py:32-39`); a 3xx becomes a FluxError at once (`:118-119`). |
| Denial of service | Cloudflare hangs, 429s or 5xxs; the daily allocation runs out | Medium / low (a week on the flat sets) | **Mitigated, fails soft.** Timeout per request (`flux_cf.py:109`, `constants.py:144`), one retry after a wait (`:104-131`); a quota answer (code 4006 or "daily free allocation") raises FluxQuotaError with no retry (`:25`, `:116-117`) and the batch stops calling at once (`paint.py:45-47`); at most `FLUX_MAX_IMAGES_PER_BATCH` calls (`paint.py:37-38`, `constants.py:158`); job timeout 30 min (`weekly_scripts.yml:121`). A failed `paint` still opens the PR on the set fallback (`:207-208`, `:260-262`). Accepted residual: a job timeout loses the paintings already made, since the upload step skips on cancel. |

**Time-boxed exception, 2026-12-05: the `paint` job on `spike/p3d-toon`.** The owner approved it on 2026-12-05 (`.harness/handoffs/p3d-toon-round2-plan.md`, Secrets and owner answer 1). It is the accepted P1-1 case (4.3), a non-main branch running its own workflow with a repo secret, written down here because it is planned rather than an attack.
- **Scope.** One job, `paint` in `.github/workflows/spike_toon.yml`, on the throwaway branch `spike/p3d-toon` only. It reads `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. The `render` job holds no secret and decodes the sprites. The branch is never merged or opened as a PR into `main`. `spike_toon.yml` is not in `SECRET_JOBS` (`tests/workflow_rules.py`, locked), and `ci.yml` does not run on the branch, so no automated check reads this workflow.
- **Controls the exception depends on.** It holds only while all of these are true of `spike_toon.yml`, checked by reading it, since CI does not: the two secrets sit in one step's env, never the job env; `contents: read` and `persist-credentials: false`; actions pinned by sha; hashed installs; no `${{ }}` inside `run:`; requests go through `pipeline/visuals/flux_cf.py` (fixed host, 32-hex account id check, redirects refused, errors redacted), with no new HTTP code; the job uploads only the raw JPEGs and decodes no pixels; the only trigger is a push to `spike/p3d-toon`. The orchestrator checked these by reading the workflow before each Flux push. An earlier version of this note also claimed "no cache restore"; that was wrong. At e2c22e7 the `paint` job, which held the token, restored `out/sprites` with `actions/cache` (key `toon-sprites-*`) and installed no packages, so the cache carried only sprite JPEGs that the job listed but never decoded or ran; the `render` job, with no secret, used the pip cache and a model-weights cache over hashed installs. Residual while the spike ran: a poisoned sprite cache could change the images the spike drew, not read the token.
- **Flux spend.** At most one Flux-spending run per UTC day, never on a Wednesday or Saturday (Workflow A paints then). This is orchestrator discipline: nothing in the workflow enforces it unless the job has its own gate, and a push trigger runs `paint` on every push.
- **Residual risk.** Anyone who can push to the branch, an agent session included, can change the workflow to post the token out, and nothing runs CI on it. The blast radius is Workers AI on the one account (quota used up, images made under the owner's account) only if the token scope in section 7 item 9 holds; the repo cannot see that scope.
- **End.** The exception ends when the branch and its workflow are deleted. If the branch still exists once the spike's results handoff is written, roll the token in the Cloudflare dashboard and replace the secret.
- **Ended 2026-12-08, tag variant.** Instead of keeping the branch, the tag `archive/p3d-toon` was pushed at e2c22e7. The 14 `spike_toon` runs and the 1 `spike_motion` run were deleted, and the branches `spike/p3d-toon`, `spike/p3c-motion` and `spike/p3e-pauses` were deleted on the remote and locally. The Phase 3g port reads spike code by SHA (`git show e2c22e7:<path>`). Rule kept: never push a ref named `spike/p3d-toon`, since `spike_toon.yml` at that SHA triggers on a push to it and would run `paint` with the Cloudflare secrets again.
- **Version.** No control on `main` changes, so this note needs no version bump.

### 4.12 Cloudflare answers, image prompts and paintings in the repo (boundaries 6, 8 and 11)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / DoS | Cloudflare returns a huge, malformed or non-JPEG answer | Low / medium | **Mitigated.** Body read at most one byte past `FLUX_RESPONSE_MAX_BYTES` (`flux_cf.py:110-112`, error bodies `:138`); a successful JSON envelope with a string `result.image` (`:153-163`); strict base64 (`:165`); decoded image at most `FLUX_IMAGE_MAX_BYTES`, JPEG magic `FF D8 FF`, and a frame header whose sides lie in `FLUX_IMAGE_SIDE_PX` (`:172-206`, `constants.py:147-149`). The file is written only after that check (`paint.py:44-53`). Pixels are never decoded in the secret job; FFmpeg decodes them later in the render job, which holds no secret. |
| Information disclosure | Model-written image prompts go to a third party | Low / low | **Mitigated.** The prompt is the locked style prefix plus a scene prompt (`flux_cf.py:85-87`). Scene prompts come from owner-reviewed public facts, hold no secret or personal detail, and pass the published-field text rules (no URL, `<`, `>` or control characters) with a 300 character cap (`validate.py:258-265`). `paint` never runs `validate.problems` itself (it only parses, `paint.py:70-73`); those rules hold because `paint` needs `validate` on the same artifact (`weekly_scripts.yml:119`), and `flux_cf` caps the sent prompt at 2048 characters as an in-job backstop (`:86-87`). |
| Tampering (approval bypass) | **Image prompts are not in the PR body.** The plan (`p3c-plan.md:75`) and the task notes say the body shows each prompt; as built, it does not (`batch.py:362-363`). The owner sees the prompts only in the queue JSON diff, and judges the paintings themselves in the diff | Low / low | **Accepted, noted as a plan and code mismatch.** The painting, not the prompt, is what gets published, and the diff shows it. A prompt edited in the PR does not repaint (runbook section 8; P3c-6 closed). |
| Tampering | **Text in a painting that the URL rules cannot read.** Scenario: a prompt asks for "a weathered sign reading" a spelled-out site name; Flux draws it, and small lettering is easy to miss in the diff | Low / medium | **Accepted, owner review.** The style prefix asks for no text (`constants.py:152`), the writer rules ban signs, and the owner looks at every painting before merging (section 7, item 10). Captions cover part of the lower half. |
| Information disclosure / reputation | **Paintings are public before review and stay public.** `open-pr` pushes `scripts/<day>` to the public repo before the owner opens the PR; a deleted file stays in the commit, and GitHub keeps PR refs, so removing an odd or objectionable image from history needs GitHub Support | Low / medium | **Accepted.** Prompts describe places, objects and silhouettes, and the prefix fixes a dark painterly style. Runbook section 8 (P3c-6 closed): close the PR and ask GitHub Support if an image must go. |
| Denial of service | **Repo growth.** No pruning of paintings once their video is published; every checkout (CI, render, daily) pulls them | Low / low | **Accepted.** Plan estimate about 0.3 GB a year; per-file cap 4 MB (`constants.py:147`) and at most 56 images a batch. Revisit pruning published scripts' images when the tree passes about 500 MB. |
| Denial of service | **P3c-2: the PR body can pass GitHub's limit.** The batch body is checked against 60,000 characters (`batch.py:452-453`), then the paint report is appended (`weekly_scripts.yml:323-326`). Scenario: a large batch with every prompt flagged (quota out at the first call) adds about 56 lines of about 200 characters; a body near the cap plus 11,000 characters passes 65,536 and `gh pr create` fails | Low / low (no PR that week, fails closed) | **Gap P3c-2.** Fix: give the report a character budget in `paint.py` (summarise past N lines) or count it inside the body cap. |
| Repudiation / Tampering | **P3c-5: the ledger does not bind the paintings.** The claim stores `script_sha` only (`daily_publish.yml:145-148` as of 3.1). A change to `queue/images/<id>/` on `main` after approval changes the published picture, and later nobody can tell which paintings went out | Low / medium | **Gap P3c-5, low.** The write path is a push to `main` (P1-2). Fix: `render` outputs the tree id of `queue/images/<id>` (`git rev-parse HEAD:queue/images/<id>`, or none), `claim` stores it, `upload` re-checks it like the blob. |

### 4.13 Compose with image inputs (render job)

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering / EoP | Image path injection into the FFmpeg command or filtergraph | Very low / high | **Mitigated.** Each painting is its own `-i` argument in the list (`compose.py:245-247`), never inside the filtergraph text; the graph refers to inputs by index only (`:204`). The path is `IMAGES_DIR/<id>/<n>.jpg` (or `<cast id>.jpg` for a sprite), built from a validated id and an integer or a cast id that starts with a letter (`router.py:82`, `render_one.py:53`). FFmpeg runs with no shell and `-nostdin` (`compose.py:252`, `:304-305`). |
| Denial of service | A slow or huge compose | Low / low | **Mitigated.** At most `IMAGES_PER_VIDEO[1]` paintings per script (`validate.py:271-272`); every input is scaled to a fixed size before zoompan (`compose.py:198`, `:204-205`); shots are checked before FFmpeg (`:70-78`, `:272-277`); `COMPOSE_TIMEOUT_S` with the partial log kept (`:301-308`, `constants.py:81`). |
| Tampering / Information disclosure | **P3c-3: the render trusts any file at `queue/images/<id>/<n>.jpg`.** `plan_shots` accepts any `is_file()` path, symlinks included (`router.py:82-83`); compose checks only that it exists (`compose.py:272-274`). FFmpeg picks its demuxer by probing content, not the `.jpg` name. Scenario: a merged commit adds a symlink to a runner file or a crafted non-JPEG; FFmpeg fails (a missed day) or, at worst, reads a local file into the video. The render job holds no secret and no write token | Very low / low | **Gap P3c-3, low.** Needs a merge to `main` (owner review or P1-2). Fix: `plan_shots` skips a symlink or a file that fails the JPEG header check (`flux_cf.image_size`, or that function moved to a shared module), falling back as for a missing painting; or compose forces `-f image2` per painting input. |

### 4.14 Overlays, diagram scenes and the statement line (render job, boundary 6)

No new integration or secret. Model text reaches libass in four places; all of it is checked by `validate.problems` again at render (`render_one.py:41-43`).

| STRIDE | Threat and scenario | Likelihood / impact | Status |
|---|---|---|---|
| Tampering | ASS override injection through an overlay label, a diagram label or value, or the statement line | Medium / low (visual only) | **Mitigated.** Every model string goes through `escape_ass_text` (`captions_ass.py:35`): overlay label (`pipeline/visuals/overlays.py:191`), diagram labels (`diagram.py:128`), step texts (`:300`), the statement line from both `statement_events` and `big_statement_events` (`:171-197`), which share `_statement`, where each line's leading words and its last word go through `escape_ass_text` separately (`:217-220`), and set text (`ass_kit.py:96`). Newlines and control characters are rejected first (`validate.py:153-157`). |
| Tampering | **Count-up numbers are written unescaped.** `count_up_events` writes a value's prefix and suffix straight into Dialogue text (`overlays.py:102-114`, `:173`); its regex lets the suffix be anything (`overlays.py:23`) | Low / low | **Mitigated only through validation (backlog low, P3c-7).** Safe because overlay and diagram values must match `_VALUE_FORMATS` (`validate.py:53-59`, `:215-225`): the unit is letters only, at most `OVERLAY_UNIT_MAX_CHARS`. A future caller that skips validation could inject tags. Fix hint: escape the suffix in `_frames`, or have `count_up_events` refuse a value that does not fullmatch the validate pattern. |
| Tampering / DoS | Unbounded visual data | Low / low | **Mitigated (Phase 3 seed closed).** Only allowed keys per template (`validate.py:304-311`); prompt cap and image count (`:262`, `:271-272`); overlays per script (`:273-274`); label and value caps (`:231-233`, `constants.py:133-134`); diagram item counts per kind and total text (`:197-200`, `:300-301`); percent at most 100 and timer bounds (`:221-224`). Diagram drawing loops are bounded by those caps. |
| Tampering | Asset files (set YAML) load code | Very low / medium | **Mitigated.** `yaml.safe_load` into a pydantic model (`pipeline/visuals/art.py:120`); assets are committed and reviewed. |
| Tampering (approval bypass) | The statement line is drawn but not shown, fact-checked or capped | Medium / high | **Mitigated; P3c-1 closed.** Capped, counted toward the diagram text total, number-checked and shown on a `Text:` line; residuals in 4.5. A keyless scene's large statement (`router.py:166`) is the same field with the same checks. |

### 4.15 The voice re-pin

Covered in 4.2: `am_liam` at the same pinned revision, its own sha256 entry, checked before load. The old `af_heart` entry is gone, so no other voice can load.

## 5. Seeded threats for later phases

### Phase 3 seeds, as closed or carried by Phase 3c

| Seed (version 3.1) | Now |
|---|---|
| `on_screen_text` not whitespace-collapsed; `drawtext` escaping | **Closed.** No `drawtext`; the statement line is split on whitespace and escaped for libass (`diagram.py:204`, `:217-220`). Painted scripts do not draw it. |
| `on_screen_text` on screen but not in the PR body, no length cap | **Closed (P3c-1, #270).** Capped at `ON_SCREEN_TEXT_MAX_CHARS`, shown on a `Text:` line for diagram scripts, numbers exact-checked (4.5). |
| `visual.data` with no limits | **Closed** (4.14). |
| Pexels or Pixabay returns an unexpected or huge file | **Retired** with stock b-roll (2026-12-05). A new provider follows the row below. |
| Cloudflare or Pexels key in logs | **Closed for Cloudflare** (4.11); Pexels retired with stock b-roll (2026-12-05). |
| Licence of each asset unknown later | Paintings are made per video and stored by script id in git; which ones went out is P3c-5. Licence terms are the Auditor's. |

### Later: image-to-video, Blender, a second image provider

| STRIDE | Threat and scenario | Required control |
|---|---|---|
| All | Any new provider (p3c-i2v-spike "go", a free fallback to Flux) | Its own plan, CSO and Auditor pass; a one-step secret, read-only job, fixed host, no redirects, body and media caps, as `flux_cf` |
| Tampering | Video clips from a provider into compose | Format and size checks before FFmpeg, and a forced demuxer (see P3c-3) |

### Phase 4b: Instagram, TikTok, alerts, ingest

Unchanged from version 3.1: environment secrets per token with minimum scopes, a single-repo secrets-only PAT with an expiry for the IG refresh, alerts on every failure, the webhook URL in Secrets, code spans and URL checks for any automatic ingest, per-platform ledger records with claim-before-upload and run binding.

## 6. Open gaps, ranked

| ID | Severity | Gap | Must be closed before |
|---|---|---|---|
| P1-2 | **Critical** until the owner settings are on | Open: the `main` ruleset with no bypass and the `ledger` ruleset (section 7, item 2). The agent deny rules are on since 2026-12-08 but match command prefixes only (4.4, section 7 item 3). Now also protects `queue/images/` | Go-live |
| P1-1 | High, owner setting | YouTube: the `youtube` environment's main-only rule (unverified, section 7). Gemini and Cloudflare: accepted as repo secrets. The time-boxed `spike/p3d-toon` `paint` exception ended 2026-12-08 (4.11) | Go-live (verify the setting) |
| P1-4 | Medium, residual P4b-1 | Open: no recorded green Linux run of the render lock; two sdists build with an unhashed backend | Go-live: the Linux proof |
| P3c-2 | Low | Paint report appended after the PR body cap; GitHub's 65,536 limit can be passed, and no PR opens (4.12) | Next Workflow A change |
| P3c-3 | Low | Render accepts symlinks and non-JPEG files as paintings (4.13) | Next router or compose change |
| P3c-4 | Low | Optional: move `CLOUDFLARE_API_TOKEN` and `GEMINI_API_KEY` into one main-only environment (4.11) | After P1-2 closes, owner's choice |
| P3c-5 | Low | The ledger binds the script, not its paintings (4.12) | Owner's choice, after go-live |
| P3c-7 | Low (backlog) | `count_up_events` writes prefix and suffix unescaped; safe only through `_VALUE_FORMATS` (4.14) | Next overlays change |
| P4b-1 | Low | openai-whisper and stable-ts build from sdist with an unhashed backend | Next edit of the render locks |
| P3c-1 residual | Low (backlog) | Statement number words zero to nine, units and words like "half" are not checked; backticks in drawn fields can push the PR body past `PR_BODY_MAX_CHARS`, which fails closed (4.5) | Next batch or validate change |
| P3c-1 | | Closed by p3c-statement-check (#270): statement capped, shown, number-checked (4.5) | (closed) |
| P3c-6 | | Closed 2026-12-05 by `docs/runbook.md` section 8 (branch docs/p3-closeout): token setup and scope, rotation, the quota, a prompt edit not repainting, deleting a painting, removing one already public | (closed) |
| P4-1, P4-2, P1-5, P1-3 (painted scripts), P1-6, P2-1 to P2-6 | | Closed (see version 3.1) | (closed) |

## 7. Owner sign-off checklist (settings outside the repo)

None of these can be seen from the repo. Confirm each before signing off.

1. The `youtube` environment exists, holds the three `YOUTUBE_*` values as environment secrets, and its deployment branches are `main` only. No repo-level secret with those names.
2. Rulesets, turned on after the ledger workflow merged:
   - The orphan `ledger` branch exists, bootstrapped as in `p4b-plan.md`.
   - `main`: restrict deletions, block force pushes, require a pull request and the `check` status, no bypass list. Closes P1-2. On 2026-12-08 the owner turned off "require branches to be up to date" on this ruleset; the required checks stay on.
   - `ledger`: restrict deletions, block force pushes, no bypass. Not "restrict updates".
3. Claude Code deny rules for agent sessions: `git push` to `main` and to `ledger`, `gh pr merge`, `gh run rerun`, and `gh workflow run` of `daily-publish` and `weekly-scripts`. Owner-only settings. **On since 2026-12-08** in `.claude/settings.json`: `Bash(git push origin main:*)`, `Bash(git push origin ledger:*)`, `Bash(gh pr merge:*)`, `Bash(gh run rerun:*)`, `Bash(gh workflow run daily-publish:*)`, `Bash(gh workflow run weekly-scripts:*)`. They match command prefixes only: `git push` from a checkout on `main`, `git push origin HEAD:main`, `gh workflow run <id-number>` or a dispatch by file name are not matched, so the item 2 rulesets remain the real control.
4. Fork PR runs need approval for all outside contributors.
5. Google: the YouTube Cloud project is separate from the Gemini AI Studio project, with no billing account on either; the consent screen is In production with only the `youtube.upload` scope; the Playground redirect URI was removed.
6. Failure emails for Actions are on, for the account that last edited the crons. Artifact and log retention is 30 days or less (F8).
7. `daily-publish` stays disabled until go-live. The render lock's Linux proof (a green `render.yml` run with QA passed) is recorded before go-live.
8. Runbook: with a kept claim, never re-run failed jobs; check the channel, then fill in or delete the claim-only record on `ledger`. Never delete a record that holds a video id. On any doubt about the YouTube tokens: revoke, reset, re-mint, replace.
9. **Cloudflare (new):** the account has no payment method and stays on the free Workers plan, with two-factor login on. `CLOUDFLARE_API_TOKEN` lists only Workers AI permissions, on this one account, with no zone or other account permission. `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` are repo secrets and appear nowhere else. On any doubt: roll the token in the Cloudflare dashboard and replace the secret.
10. **Paintings (new):** open every painting in the scripts PR (the "Files changed" view shows them) before merging; look for lettering, faces and odd shapes. Delete a bad file in the PR; that scene keeps the painting before it.
11. **Going private again (new):** GitHub documents environments in private repositories as a paid-plan feature. If the repo goes private on Free, the `youtube` main-only rule (the current P1-1 control) would no longer apply. Confirm against GitHub's current docs before any change of visibility.
