# p3i-tiktok-plan

## Goal

Plan the TikTok inbox draft publisher (PLAN.md section 7, Workflow B step 8): one draft a day through the Content Posting API, `video.upload` scope only, the pending cap handled, $0, no TikTok audit. Owner OK 2026-12-28: the owner taps Post in the app.

## Status

done (plan). Order from here: p3i-tiktok-facts checks the docs, then the owner answers O-TT1 and O-TT2 and makes the app (runbook section 11), then p3i-tiktok-contracts.

**Read first:** this window could not read the web. No fetch or search tool was loaded, and neither `curl` nor the Chrome tools are in the launch allowlist. So no TikTok or GitHub fact below was checked today; they come from memory of the docs as of mid-2026. Task p3i-tiktok-facts (34) exists only to check them, in a window launched with a web tool. The biggest unknown is the app route (O-TT2): if TikTok will not approve `video.upload` for a one-person app and sandbox drafts do not reach a real account, the whole track stops there.

## Owner decisions needed

- **O-TT1, the pending cap.** PLAN.md says that on `spam_risk_too_many_pending_share` the pipeline keeps the video for the next day. Each run renders only its own script and the video artifact lives 1 day, so keeping it means a stored backlog and a second picker. Recommended: skip it. That script gets no TikTok draft, its TikTok claim is released, the job goes red with "clear your TikTok drafts", and the next day sends that day's video. The cap is only reached when 5 drafts sit untapped, and in that state a backlog would only grow. Alternative: raise the `final-video` retention to 7 days and let the owner download a skipped video by hand. If the owner picks skip, PLAN.md lines 261 and 276 change at close-out.
- **O-TT2, the app route.** (a) Production: submit the app for review with Login Kit and the Content Posting API, scope `video.upload`. Review asks for an app icon, a description, terms and privacy URLs and a demo video. The URLs can be two plain GitHub Pages pages of this public repo ($0). (b) Sandbox: keep the app in sandbox with the owner's account as the target user, if inbox drafts work there for long. Recommended: try (b) first in the runbook steps, because it needs no review. Move to (a) only if sandbox drafts fail or expire.

## Design

> Review flow (2026-12-29): the Design below names `daily_publish.yml` and one draft a day. Superseded by
> `.harness/handoffs/p3i-review-flow-plan.md` and task 35: the jobs go in the weekly batch, after all of a run's
> YouTube records, one job refreshes the token and sends up to 4 drafts in turn, and O-TT1 is settled as skip.

**Flow, inside daily_publish.yml.** Three new jobs, all gated on `vars.TIKTOK_ENABLED == 'true'`, so YouTube can go live without TikTok and the jobs do not go red every day before the TikTok secrets exist:

1. `tiktok-claim` (needs `render`; write token, ledger checkout only, runs no repo code). If `data/tiktok/<script_id>.json` exists with a `publish_id`, the draft was already sent: it skips cleanly and the later TikTok jobs are skipped. This is the normal case when YouTube released its claim and the same script is picked again the next day. A record with a null `publish_id` fails the job. Otherwise it checks main still holds the rendered script blob, then commits `{script_id, script_sha, claimed_at, publish_id: null, sent_at: null, run_id, run_attempt}`. The push uses the same rebase retry as `claim`. The two claims touch different files, so a race rebases cleanly.
2. `tiktok-upload` (needs `render`, `tiktok-claim`; environment `tiktok`, main only; read-only token). It requires this run's TikTok claim on the ledger, as `upload` does, then runs two steps:
   - refresh: `python -m pipeline.publish.tiktok_inbox refresh "$RUNNER_TEMP/tiktok_access" "$GITHUB_OUTPUT"`. Only this step gets `TIKTOK_SECRETS_PAT` (as `GH_TOKEN`), `TIKTOK_CLIENT_SECRET` and `TIKTOK_REFRESH_TOKEN`. It writes the access token to a file in `RUNNER_TEMP` (mode 600, never uploaded).
   - upload: `python -m pipeline.publish.tiktok_inbox upload "$RUNNER_TEMP/tiktok_access" "$RUNNER_TEMP/artifact/final.mp4" "$GITHUB_OUTPUT"`. It holds no PAT and no client secret, so the step that parses TikTok's upload and status answers cannot write a secret.
3. `tiktok-record` (`always() && needs.tiktok-claim.result == 'success'`; write token, ledger only). A publish id completes the record. `sent=false` releases the claim (`git rm`). Anything else keeps the claim and fails.

The TikTok jobs never depend on the YouTube `upload` or `record` jobs, and those jobs never read `data/tiktok/`. So a TikTok failure cannot block or change a YouTube upload, and `pick.py` and the `PublishRecord` schema do not change. A kept TikTok claim blocks only that script on TikTok. Nothing reads the TikTok records with Python, so no schema model is added.

**What is sent.** Inbox upload sends only the video. TikTok takes no caption, hashtags or AI label through this endpoint (not checked, see below). The owner adds the caption in the app when tapping Post. The approval PR already shows the hashtag line for TikTok (p5-hashtags). So no script text leaves the pipeline, and the brand-name check from `p3i-plan.md:213` becomes a question about the video itself (the channel name drawn in the frame), not about metadata.

**The module, `pipeline/publish/tiktok_inbox.py`.** Standard library, the same style as `youtube.py`: one opener that refuses redirects, every endpoint and limit read from `constants`, no retry (the next day is the retry), and `TikTokError(message, sent=bool)`. Steps:

`refresh` step:

1. Checks before any request, each `sent=False`: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`, `GH_TOKEN` and `GITHUB_REPOSITORY` are set.
2. Prove the PAT first: save the *current* refresh token with the same `gh secret set` call as in step 4. If that fails (expired PAT, wrong permission), stop `sent=False` and send no token request. Otherwise a bad PAT would be found only after TikTok had rotated the token, and the new token would be lost.
3. Refresh: POST `TIKTOK_TOKEN_ENDPOINT` as a form with client_key, client_secret, grant_type=refresh_token and refresh_token. The answer must hold `access_token` and `refresh_token`, both printable ASCII from "!" to "~". Print `::add-mask::` for both before anything else. The `scope` set must contain `TIKTOK_SCOPE` and be a subset of `TIKTOK_ALLOWED_SCOPES` (`video.upload`, plus `user.info.basic` if TikTok always adds it). If `refresh_expires_in` is under `TIKTOK_REFRESH_WARN_S`, print a `::warning::` that names the runbook step for a new token.
4. Save a rotated token: if the new refresh token differs from the old one, run `gh secret set TIKTOK_REFRESH_TOKEN --env tiktok --repo $GITHUB_REPOSITORY` as an argument list with the token on stdin and a timeout `TIKTOK_GH_TIMEOUT_S`. If that fails, raise `sent=False` with "TikTok rotated the refresh token and saving it failed: make a new token (docs/runbook.md section 11)"; the upload step then does not run. The token is saved before the upload, so a later failure cannot lose it.
5. Write the access token to the given file (mode 600).

`upload` step (reads the access token from the file and takes no secret from the environment):

1. The file size is between `MIN_FILE_BYTES` and `TIKTOK_MAX_CHUNK_BYTES`, else `sent=False` (one chunk only; ponytail: chunked upload only if a video ever passes the cap).
2. Init: POST `TIKTOK_INBOX_INIT_ENDPOINT` (JSON, bearer) with `{"source_info": {"source": "FILE_UPLOAD", "video_size": n, "chunk_size": n, "total_chunk_count": 1}}`. TikTok can return an error inside an HTTP 200 body, so `error.code` must be `ok`. `spam_risk_too_many_pending_share` gives `sent=False` with "clear your TikTok drafts". `data.upload_url` must be https on exactly `TIKTOK_UPLOAD_HOST` (no user info, port 443 only), and `data.publish_id` must match `TIKTOK_PUBLISH_ID_PATTERN`.
3. Upload, `sent=True` from here: PUT the bytes with `Content-Type: video/mp4` and `Content-Range: bytes 0-(n-1)/n`.
4. Status: POST `TIKTOK_STATUS_ENDPOINT` with `{"publish_id": ...}` up to `TIKTOK_STATUS_POLLS` times, `TIKTOK_STATUS_WAIT_S` apart. `SEND_TO_USER_INBOX` means done, `FAILED` raises with its `fail_reason`, and still processing after the last poll counts as done with a warning, because the bytes arrived.

Messages redact the client secret, both tokens and the upload URL (only the host is named), as `youtube.py` does. The CLI appends `publish_id=<id>` (exit 0) or `sent=true|false` (exit 1) to the output file. p3i-tiktok-inbox moves the opener, the redaction and the JSON parse into `pipeline/publish/http_util.py` for both modules. youtube's tests patch `urllib.request.OpenerDirector.open`, so they stay valid.

**Where the rotated refresh token lives.** In the `tiktok` environment secret `TIKTOK_REFRESH_TOKEN`. The job writes it back through `gh` with a fine-grained PAT, `TIKTOK_SECRETS_PAT` (this repo only, 1 year expiry, the least permission that writes an environment secret: expected "Environments: read and write" alone, to be confirmed by p3i-tiktok-facts), passed to the refresh step only as `GH_TOKEN`. `GITHUB_TOKEN` cannot write secrets, and the repo is public, so the ledger, artifacts, the cache and job outputs are all ruled out. `gh` is on every hosted runner, so there is no new dependency, and its sealed-box encryption replaces a PyNaCl dependency. Risk for the CSO: the PAT can overwrite, but not read, other secrets (with Environments write, the `youtube` environment's too). That is why only the refresh step holds it, and why `TIKTOK_ENABLED` is set only after the CSO sign-off. TikTok's upload and status answers are parsed in a step without it.

**Constants, all in one block after the YOUTUBE_ block:** `TIKTOK_TOKEN_ENDPOINT`, `TIKTOK_INBOX_INIT_ENDPOINT`, `TIKTOK_STATUS_ENDPOINT`, `TIKTOK_UPLOAD_HOST`, `TIKTOK_SCOPE`, `TIKTOK_ALLOWED_SCOPES`, `TIKTOK_PUBLISH_ID_PATTERN`, `TIKTOK_MAX_CHUNK_BYTES`, `TIKTOK_CONNECT_TIMEOUT_S`, `TIKTOK_UPLOAD_TIMEOUT_S`, `TIKTOK_STATUS_POLLS`, `TIKTOK_STATUS_WAIT_S`, `TIKTOK_REFRESH_WARN_S`, `TIKTOK_GH_TIMEOUT_S`. `TIKTOK_WORDS`, `TIKTOK_SECONDS` and `TIKTOK_SYLLABLES` already exist and mean the 65 s format, so the new names say what they are about.

## Checked 2026-12-28 (see p3i-tiktok-facts.md)

The middle column is the old memory text. The findings file overrides it: access token 2 h, refresh token 180 days, one chunk at most 64 MB, sandbox inbox drafts unconfirmed, personal apps not accepted by review.

| Fact the plan relies on | From memory |
|---|---|
| App review: does `video.upload` for inbox upload need review, and is a personal one-account tool accepted? | Review is needed for production (not the Direct Post audit). Acceptance of personal tools is unknown |
| Do sandbox apps send real inbox drafts to a target user, and for how long? | Possibly yes, up to a few target users. Unknown |
| Authorize URL | `https://www.tiktok.com/v2/auth/authorize/` with client_key, scope, response_type=code, redirect_uri, state |
| Redirect URI rules | Web apps need a registered https URI. Desktop apps allow localhost and need PKCE. Unknown which fits a one-time manual flow |
| Token endpoint and refresh | `https://open.tiktokapis.com/v2/oauth/token/`, form body. The access token lasts 24 h and the refresh token 365 days. A refresh may return a different refresh token, which must replace the old one. Whether a refresh extends the 365 days is unknown |
| Scopes in the answer | `user.info.basic` may always be added beside `video.upload` |
| Inbox init | `https://open.tiktokapis.com/v2/post/publish/inbox/video/init/`, JSON `source_info` with FILE_UPLOAD, video_size, chunk_size, total_chunk_count. No caption or AI-label field |
| Chunk limits | A chunk is 5 MB to 64 MB, the last up to 128 MB, and a file under 5 MB is one chunk. Whether one 64 MB+ chunk is allowed is unknown. `MAX_FILE_BYTES` is 100 MB |
| Upload host | `open-upload.tiktokapis.com`, with an upload URL that carries a token in its query |
| Status | `https://open.tiktokapis.com/v2/post/publish/status/fetch/`. States PROCESSING_UPLOAD, SEND_TO_USER_INBOX, PUBLISH_COMPLETE and FAILED, with `fail_reason` |
| Errors | JSON `error: {code, message, log_id}` on every answer, `ok` on success, possibly inside HTTP 200. Pending cap code `spam_risk_too_many_pending_share`, 5 pending a day |
| Rate limit | About 6 init requests a minute per user (one a day is far below it) |
| Fine-grained PAT permission for environment secrets (docs.github.com, REST "Create or update an environment secret") | Probably "Environments: read and write" alone, not "Secrets". Unknown |
| `::add-mask::` from one step masks the value in later steps of the same job | Yes, job-wide. Not checked |
| Brand names and watermarks in shared videos | Content Sharing Guidelines not read |

## Task graph

| Id | File | Role | Depends on | Paths |
|---|---|---|---|---|
| p3i-tiktok-facts | 34_tiktok_facts.yaml | architect, window with a web tool | p3i-tiktok-plan | its handoff, this handoff, runbook |
| p3i-tiktok-contracts | 35_tiktok_contracts.yaml | architect | facts, p3i-scene-contracts, owner O-TT1 and O-TT2 | constants.py (TikTok block only), tiktok_inbox.py stub, new and widened publish tests, workflow_rules.py rows, runbook |
| p3i-tiktok-inbox | 36_tiktok_inbox.yaml | implementer, security review | contracts | tiktok_inbox.py, http_util.py, youtube.py |
| p3i-tiktok-workflow | 37_tiktok_workflow.yaml | implementer, security review | inbox | daily_publish.yml |
| p3i-tiktok-cso | 38_tiktok_cso.yaml | cso, owner signs off before TIKTOK_ENABLED | workflow, p3i-cso | docs/threat-model.md |

**Beside the render chain.** No TikTok task shares a file with p3i-layout, p3i-checks, p3i-render, p3i-director or p3i-shown-rule. The overlaps and how they are kept apart:
- p3i-scene-contracts holds `pipeline/**`, `tests/**` and `.harness/**`, so no path list can be disjoint from it: p3i-tiktok-contracts depends on it. The facts task touches only docs and handoffs and can run now.
- `pipeline/constants.py` and `tests/workflow_rules.py` are also in p3i-workflow-tests: the two tasks must not run at the same time. The TikTok block goes right after the YOUTUBE_ block and the allowlist rows beside line 44, so whichever merges second merges main in with no conflict.
- `.harness/locks.yaml` already locks `tests/**`, so no TikTok task edits it (p3i-shown-rule does).
- `docs/threat-model.md`: p3i-tiktok-cso waits for p3i-cso.
- The voice and music tasks are not filed yet and may also edit constants.py; the same anchor rule applies.

Only the contracts task lists an existing test file, as a path it may edit. No YAML lists an older daily publish test under `tests:`, because conftest gives a locked file to the last task that lists it (lesson 2026-11-25).

**CI minutes.** The repo is public, so Actions is not metered. A daily run adds three short jobs, about 3 minutes.

## What changed (and why)

- `.harness/tasks/phase3i/34` to `38`: the task graph above.
- `docs/runbook.md` section 11: the owner's TikTok setup, token, rotation and daily tap steps.
- `lessons.md`: an entry on planning an external API without web access.

## Decisions made

- Separate ledger folder `data/tiktok/`, so `pick.py`, `PublishRecord` and the YouTube jobs stay unchanged.
- The rotated refresh token is saved through `gh secret set` with a single-repo PAT before the upload starts. No new dependency. The PAT is proven by saving the current token before the refresh, and only the refresh step holds it (also the answer to the commit security review's over-broad-grant finding).
- A completed TikTok record makes `tiktok-claim` skip cleanly; only a record with a null `publish_id` fails.
- A separate facts task, because this window could not read the docs and the contracts depend on them.
- One chunk only. A video over `TIKTOK_MAX_CHUNK_BYTES` fails `sent=False`.
- Gate on `vars.TIKTOK_ENABLED`, a repo variable and not a secret.
- Only the video is sent; the caption is added by hand when tapping Post.
- One contracts task covers both the module and the workflow, because the workflow contract depends on the module's CLI.

## Tried and abandoned

- Keeping a skipped video for the next day (PLAN.md): needs stored videos and a second picker. Put to the owner as O-TT1.
- A TikTok field on the YouTube `PublishRecord`: it would change `pick.py` and the locked ledger tests, and a TikTok failure could block YouTube.
- Encrypting the token for the secrets API in Python: needs PyNaCl, a new dependency. `gh` does it already.

## Known risks

- Every TikTok fact is unchecked (table above). The app route can block the whole track.
- If a refresh rotates the token and the `gh` save still fails (the PAT was proven seconds earlier, so mostly a GitHub outage), the old token may already be dead. The run fails with the runbook step, and the owner makes a new token by hand.
- The PAT expires after 1 year at most and the refresh token after 180 days. Both need a calendar reminder; the job warns as the refresh token's end comes near.
- The PAT can overwrite other secrets, the `youtube` environment's included. Kept to the refresh step; CSO sign-off before go-live.

## Next step

Launch p3i-tiktok-facts (34) in a window with a web tool allowed; it can run beside the render chain now. After it: the owner answers O-TT1 and O-TT2 and does runbook section 11, "Make the app", steps 1 to 7, and "Get the refresh token". p3i-tiktok-contracts starts once p3i-scene-contracts has merged.

## Docs

- `docs/runbook.md` section 11: done here.
- `lessons.md`: done here.
- At close-out of this plan: `CLAUDE.md` Status (TikTok track planned, tasks 34 to 38); `PRD.md` a Phase 3i TikTok decision line (2026-12-28: inbox drafts, one tap) and O-TT1, O-TT2 as open questions.
- After p3i-tiktok-facts: `PRD.md` section 7 with each TikTok and GitHub doc URL and check date.
- After p3i-tiktok-contracts: `spec.md` the TikTok numbers and the `tiktok` environment; `architecture.md` Workflow B flow with the three jobs and `data/tiktok/`; `PLAN.md` lines 261 and 276 if the owner picks skip in O-TT1, and line 300 (`tiktok_inbox.py` plus `http_util.py`).
- `docs/threat-model.md`: p3i-tiktok-cso.

## Evidence

- Read: the task YAML, PLAN.md (TikTok lines), `pipeline/publish/youtube.py`, `pipeline/publish/pick.py`, `.github/workflows/daily_publish.yml` (the YAML names `daily-publish.yml`, the file is `daily_publish.yml`), `docs/threat-model.md` section 5 and 6, `docs/runbook.md`, lessons.md, and the paths_allowed of tasks 14 to 21 and 32.
- No web pages were read: no fetch or search tool was loaded, and `curl` and the Chrome tools are not in the launch allowlist. `.claude/settings.json` in this worktree has no allow list, so the allowlist lives in the launcher, which was not read.
- `.harness/locks.yaml` read: `tests/**` is locked as a whole.
- `.venv/Scripts/python.exe -m pytest -q --tb=short .harness/tests tests/test_docs_check.py`: 106 passed, 18 skipped, before and again after the review changes. `tests/docs_check.py` itself was not run on the repo: only pytest may run Python in this window.
