# p3i-tiktok-plan

## Goal

Plan the TikTok inbox draft publisher (PLAN.md section 7, Workflow B step 8): one draft a day through the Content Posting API, `video.upload` scope only, the pending cap handled, $0, no TikTok audit. Owner OK 2026-12-28: the owner taps Post in the app.

## Status

done (plan). Two owner answers are needed before p3i-tiktok-contracts starts: O-TT1 and O-TT2 below.

**Read first:** this window had no web access (no fetch or search tool, and `curl` is outside the launch allowlist), so no TikTok fact below was checked against developers.tiktok.com today. They come from memory of the docs as of mid-2026. p3i-tiktok-contracts checks each one as its step 0 before writing a contract. The biggest unknown is the app route (O-TT2): if TikTok will not approve `video.upload` for a one-person app and sandbox drafts do not reach a real account, the whole track stops there.

## Owner decisions needed

- **O-TT1, the pending cap.** PLAN.md says that on `spam_risk_too_many_pending_share` the pipeline keeps the video for the next day. Each run renders only its own script and the video artifact lives 1 day, so keeping it means a stored backlog and a second picker. Recommended: skip it. That script gets no TikTok draft, its TikTok claim is released, the job goes red with "clear your TikTok drafts", and the next day sends that day's video. The cap is only reached when 5 drafts sit untapped, and in that state a backlog would only grow. Alternative: raise the `final-video` retention to 7 days and let the owner download a skipped video by hand. If the owner picks skip, PLAN.md lines 261 and 276 change at close-out.
- **O-TT2, the app route.** (a) Production: submit the app for review with Login Kit and the Content Posting API, scope `video.upload`. Review asks for an app icon, a description, terms and privacy URLs and a demo video. The URLs can be two plain GitHub Pages pages of this public repo ($0). (b) Sandbox: keep the app in sandbox with the owner's account as the target user, if inbox drafts work there for long. Recommended: try (b) first in the runbook steps, because it needs no review. Move to (a) only if sandbox drafts fail or expire.

## Design

**Flow, inside daily_publish.yml.** Three new jobs, all gated on `vars.TIKTOK_ENABLED == 'true'`, so YouTube can go live without TikTok and the jobs do not go red every day before the TikTok secrets exist:

1. `tiktok-claim` (needs `render`; write token, ledger checkout only, runs no repo code). It refuses if `data/tiktok/<script_id>.json` exists, checks main still holds the rendered script blob, then commits `{script_id, script_sha, claimed_at, publish_id: null, sent_at: null, run_id, run_attempt}`. The push uses the same rebase retry as `claim`. The two claims touch different files, so a race rebases cleanly.
2. `tiktok-upload` (needs `render`, `tiktok-claim`; environment `tiktok`, main only; read-only token). It requires this run's TikTok claim on the ledger, as `upload` does, then runs `python -m pipeline.publish.tiktok_inbox "$RUNNER_TEMP/artifact/final.mp4" "$GITHUB_OUTPUT"`.
3. `tiktok-record` (`always() && needs.tiktok-claim.result == 'success'`; write token, ledger only). A publish id completes the record. `sent=false` releases the claim (`git rm`). Anything else keeps the claim and fails.

The TikTok jobs never depend on the YouTube `upload` or `record` jobs, and those jobs never read `data/tiktok/`. So a TikTok failure cannot block or change a YouTube upload, and `pick.py` and the `PublishRecord` schema do not change. A kept TikTok claim blocks only that script on TikTok. Nothing reads the TikTok records with Python, so no schema model is added.

**What is sent.** Inbox upload sends only the video. TikTok takes no caption, hashtags or AI label through this endpoint (not checked, see below). The owner adds the caption in the app when tapping Post. The approval PR already shows the hashtag line for TikTok (p5-hashtags). So no script text leaves the pipeline, and the brand-name check from `p3i-plan.md:213` becomes a question about the video itself (the channel name drawn in the frame), not about metadata.

**The module, `pipeline/publish/tiktok_inbox.py`.** Standard library, the same style as `youtube.py`: one opener that refuses redirects, every endpoint and limit read from `constants`, no retry (the next day is the retry), and `TikTokError(message, sent=bool)`. Steps:

1. Checks before any request, each `sent=False`: the file size is between `MIN_FILE_BYTES` and `TIKTOK_MAX_CHUNK_BYTES` (one chunk only; ponytail: chunked upload only if a video ever passes the cap), and `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`, `GH_TOKEN` and `GITHUB_REPOSITORY` are set.
2. Refresh: POST `TIKTOK_TOKEN_ENDPOINT` as a form with client_key, client_secret, grant_type=refresh_token and refresh_token. The answer must hold `access_token` and `refresh_token`, both printable ASCII from "!" to "~". Print `::add-mask::` for both before anything else. The `scope` set must contain `TIKTOK_SCOPE` and be a subset of `TIKTOK_ALLOWED_SCOPES` (`video.upload`, plus `user.info.basic` if TikTok always adds it). If `refresh_expires_in` is under `TIKTOK_REFRESH_WARN_S`, print a `::warning::` that names the runbook step for a new token.
3. Save a rotated token: if the new refresh token differs from the old one, run `gh secret set TIKTOK_REFRESH_TOKEN --env tiktok --repo $GITHUB_REPOSITORY` as an argument list with the token on stdin and a timeout. If that fails, raise `sent=False` with "TikTok rotated the refresh token and saving it failed: make a new token (docs/runbook.md section 11)" and send no init request. The token is saved before the upload, so a later failure cannot lose it.
4. Init: POST `TIKTOK_INBOX_INIT_ENDPOINT` (JSON, bearer) with `{"source_info": {"source": "FILE_UPLOAD", "video_size": n, "chunk_size": n, "total_chunk_count": 1}}`. TikTok can return an error inside an HTTP 200 body, so `error.code` must be `ok`. `spam_risk_too_many_pending_share` gives `sent=False` with "clear your TikTok drafts". `data.upload_url` must be https on exactly `TIKTOK_UPLOAD_HOST` (no user info, port 443 only), and `data.publish_id` must match `TIKTOK_PUBLISH_ID_PATTERN`.
5. Upload, `sent=True` from here: PUT the bytes with `Content-Type: video/mp4` and `Content-Range: bytes 0-(n-1)/n`.
6. Status: POST `TIKTOK_STATUS_ENDPOINT` with `{"publish_id": ...}` up to `TIKTOK_STATUS_POLLS` times, `TIKTOK_STATUS_WAIT_S` apart. `SEND_TO_USER_INBOX` means done, `FAILED` raises with its `fail_reason`, and still processing after the last poll counts as done with a warning, because the bytes arrived.

Messages redact the client secret, both tokens and the upload URL (only the host is named), as `youtube.py` does. The CLI appends `publish_id=<id>` (exit 0) or `sent=true|false` (exit 1) to the output file. p3i-tiktok-inbox moves the opener, the redaction and the JSON parse into `pipeline/publish/http_util.py` for both modules. youtube's tests patch `urllib.request.OpenerDirector.open`, so they stay valid.

**Where the rotated refresh token lives.** In the `tiktok` environment secret `TIKTOK_REFRESH_TOKEN`. The job writes it back through `gh` with a fine-grained PAT, `TIKTOK_SECRETS_PAT` (this repo only, secrets read and write, 1 year expiry), passed to the step as `GH_TOKEN`. `GITHUB_TOKEN` cannot write secrets, and the repo is public, so the ledger, artifacts, the cache and job outputs are all ruled out. `gh` is on every hosted runner, so there is no new dependency, and its sealed-box encryption replaces a PyNaCl dependency. Risk for the CSO: the PAT can overwrite, but not read, every secret in the repo.

**Constants, all in one block after the YOUTUBE_ block:** `TIKTOK_TOKEN_ENDPOINT`, `TIKTOK_INBOX_INIT_ENDPOINT`, `TIKTOK_STATUS_ENDPOINT`, `TIKTOK_UPLOAD_HOST`, `TIKTOK_SCOPE`, `TIKTOK_ALLOWED_SCOPES`, `TIKTOK_PUBLISH_ID_PATTERN`, `TIKTOK_MAX_CHUNK_BYTES`, `TIKTOK_CONNECT_TIMEOUT_S`, `TIKTOK_UPLOAD_TIMEOUT_S`, `TIKTOK_STATUS_POLLS`, `TIKTOK_STATUS_WAIT_S`, `TIKTOK_REFRESH_WARN_S`, `TIKTOK_GH_TIMEOUT_S`. `TIKTOK_WORDS`, `TIKTOK_SECONDS` and `TIKTOK_SYLLABLES` already exist and mean the 65 s format, so the new names say what they are about.

## Not checked (step 0 of p3i-tiktok-contracts)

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
| Fine-grained PAT permission for environment secrets | "Secrets: read and write", or also "Environments: read and write". Unknown |
| Brand names and watermarks in shared videos | Content Sharing Guidelines not read |

## Task graph

| Id | File | Role | Depends on | Paths |
|---|---|---|---|---|
| p3i-tiktok-contracts | 34_tiktok_contracts.yaml | architect | p3i-tiktok-plan, owner O-TT1 and O-TT2 | constants.py (TikTok block only), tiktok_inbox.py stub, new and widened publish tests, workflow_rules.py row, locks.yaml, runbook |
| p3i-tiktok-inbox | 35_tiktok_inbox.yaml | implementer, security review | contracts | tiktok_inbox.py, http_util.py, youtube.py |
| p3i-tiktok-workflow | 36_tiktok_workflow.yaml | implementer, security review | inbox | daily_publish.yml |
| p3i-tiktok-cso | 37_tiktok_cso.yaml | cso, owner signs off | workflow, p3i-cso | docs/threat-model.md |

**Beside the render chain.** None of these files is in tasks 15 to 18 or 32. The shared files and how the overlap is kept apart:
- `pipeline/constants.py` (p3i-scene-contracts holds `pipeline/**`, p3i-workflow-tests holds the file): the TikTok block goes right after the YOUTUBE_ block, which no render task touches, never at the end of the file. Whichever merges second merges main into its branch.
- `tests/workflow_rules.py` (p3i-workflow-tests prunes GEMINI rows): the TikTok change is one new row beside the youtube row at line 44.
- `.harness/locks.yaml`: new entries beside the youtube entries.
- `docs/threat-model.md`: p3i-tiktok-cso waits for p3i-cso.
- The voice and music tasks are not filed yet and may also edit constants.py; the same anchor rule applies.

Only the contracts task lists an existing test file, as a path it may edit. No YAML lists an older daily publish test under `tests:`, because conftest gives a locked file to the last task that lists it (lesson 2026-11-25).

**CI minutes.** The repo is public, so Actions is not metered. A daily run adds three short jobs, about 3 minutes.

## What changed (and why)

- `.harness/tasks/phase3i/34` to `37`: the task graph above.
- `docs/runbook.md` section 11: the owner's TikTok setup, token, rotation and daily tap steps.
- `lessons.md`: an entry on planning an external API without web access.

## Decisions made

- Separate ledger folder `data/tiktok/`, so `pick.py`, `PublishRecord` and the YouTube jobs stay unchanged.
- The rotated refresh token is saved through `gh secret set` with a single-repo PAT before the upload starts. No new dependency.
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
- If a refresh rotates the token and the `gh` save fails, the old token may already be dead. The run fails with the runbook step, and the owner makes a new token by hand.
- The PAT expires after 1 year at most and the refresh token after 365 days. Both need a calendar reminder; the job warns as the refresh token's end comes near.
- The PAT can overwrite other repo secrets.

## Next step

The owner answers O-TT1 and O-TT2 and does runbook section 11 steps 1 to 4 (the app). Then the orchestrator launches p3i-tiktok-contracts. It can run beside the render chain now.

## Docs

- `docs/runbook.md` section 11: done here.
- `lessons.md`: done here.
- At close-out of this plan: `CLAUDE.md` Status (TikTok track planned, tasks 34 to 37); `PRD.md` a Phase 3i TikTok decision line (2026-12-28: inbox drafts, one tap) and O-TT1, O-TT2 as open questions.
- After p3i-tiktok-contracts: `PRD.md` section 7 with each TikTok doc URL and check date; `spec.md` the TikTok numbers and the `tiktok` environment; `architecture.md` Workflow B flow with the three jobs and `data/tiktok/`; `PLAN.md` lines 261 and 276 if the owner picks skip in O-TT1, and line 300 (`tiktok_inbox.py` plus `http_util.py`).
- `docs/threat-model.md`: p3i-tiktok-cso.

## Evidence

- Read: the task YAML, PLAN.md (TikTok lines), `pipeline/publish/youtube.py`, `pipeline/publish/pick.py`, `.github/workflows/daily_publish.yml` (the YAML names `daily-publish.yml`, the file is `daily_publish.yml`), `docs/threat-model.md` section 5 and 6, `docs/runbook.md`, lessons.md, and the paths_allowed of tasks 14 to 21 and 32.
- No web pages were read (no tool for it in this window).
- Commands run: listed in the commit; the harness and docs tests are below.
