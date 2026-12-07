# Phase 7 plan: TikTok publisher

Architect, 2026-12-07. Plan only: no code, contracts or locked tests until the owner approves it and the spike in step S0 passes.

**Phase id.** The request asked for Phase 6. PLAN.md section 11 and PRD (2026-12-05) already give Phase 6 to long-form YouTube videos, and `phase5` holds p5-hashtags. This plan is **Phase 7**: tasks go in `.harness/tasks/phase7/`, ids start `p7-`, branch `plan/p7-tiktok`.

## 1. The finding that shapes everything: TikTok's rules close the public auto-post path

TikTok's developer docs were read on 2026-12-07. Pages updated 2026-11-25 to 2026-11-30.

- **Content Sharing Guidelines:**
  - "Not acceptable: A utility tool to help upload contents to the account(s) you or your team manages."
  - "API Clients must not be limited to test applications and should be intended for a wide audience", "not limited to internal groups/private use."
- **App Review Guidelines:**
  - "Apps must not be for private or personal use."
  - Needs "an externally facing fully developed website", a privacy policy, terms of service and an end-to-end demo video.
- **Unaudited clients:**
  - "All content posted by unaudited clients will be restricted to private viewing mode" (`SELF_ONLY`).
  - At most 5 users in 24 hours, and "accounts posting through the client must be set to private at the time of posting".
  - Making a post public later means switching the account to public, then setting each post to Everyone.

What this means for us:
- **The audit for public Direct Post would very likely be rejected.** This pipeline is exactly the "utility tool for the account you manage" the guidelines name. I do not plan tasks that depend on the audit. I also will not suggest describing the app as something it is not: that breaks TikTok's terms and puts the channel at risk.
- **Private Direct Post "as a test" would make @dailymysteriesexplained private.** The account itself must be private when posting, so testing on the live channel would hide it. Any Direct Post test runs only on a second account the owner owns, added as a sandbox target user (the sandbox allows up to 10 accounts the owner owns).
- **Even inbox drafts (`video.upload`) need the scope approved through app review**, and app review carries the same "not for private or personal use" rule. PLAN.md section 2 and PRD 2026-11-15 say inbox upload needs "only `video.upload` scope approval (not the full audit)". That part is true, but it assumes the approval is easy to get. Under the current rules it probably is not. **PLAN.md and PRD should be corrected; I flag it here rather than work around it.**
- **What remains:** the sandbox. It is "a restricted environment that allows you to try out integrations without having to submit your app for review". Its docs say it "does not offer access to Content Posting API for public videos", which suggests drafts and private posts work there. **Unverified:**
  - whether a sandbox app can send inbox drafts to a target account;
  - whether TikTok tolerates a sandbox app used daily for a real account. It is meant for testing, so this is a grey area and TikTok could switch it off.

**Recommendation.** Keep PRD's non-goal ("No fully automatic TikTok posting. One tap per video is accepted"). Build the **inbox-draft publisher** that PLAN.md already describes, but only after an owner spike (S0) proves a sandbox app can put one draft in the live account's inbox. If S0 fails, choose the manual path below and build nothing.

**Manual fallback (zero code, works today).** Download the video from YouTube Studio, which lets a channel owner download their own upload, and post it in the TikTok app:
- paste the caption, set the AI-generated label, tap Post;
- about 1 to 2 minutes a day.

The render artifact `final-video` is kept only 1 day (`daily_publish.yml`, `retention-days: 1`), so YouTube Studio is the easier source. This is the status quo from p4-plan O5.

**Earliest public auto-posting: none under TikTok's current terms.** I will not give a date. With the inbox route, the earliest automatic step is a draft in the inbox (the owner still taps Post). It also waits on YouTube go-live (R17), because it rides `daily_publish.yml`. Section 6 has a realistic timeline.

## 2. Content Posting API facts (verified 2026-12-07 unless marked)

| Fact | Value | Source |
|---|---|---|
| Inbox draft endpoint | `POST https://open.tiktokapis.com/v2/post/publish/inbox/video/init/`, scope `video.upload`, body is `source_info` only (no caption, no `is_aigc`) | content-posting-api-reference-upload-video (2026-11-26) |
| Direct Post endpoint | `POST .../v2/post/publish/video/init/`, scope `video.publish`. `post_info` has `title` (2200 UTF-16), `privacy_level` (must match `creator_info/query`), `is_aigc`, `brand_content_toggle` | content-posting-api-reference-direct-post (2026-11-25) |
| Creator info | Direct Post must call `creator_info/query` first. Not needed for inbox | content-posting-api-get-started (2026-11-26) |
| Upload | `FILE_UPLOAD` returns an `upload_url`. The example host is `open-upload.tiktokapis.com` (allowlist it like `_is_allowed_session`). PUT with `Content-Range: bytes 0-{n-1}/{n}`, `Content-Type: video/mp4`. Chunks 5 to 64 MB, files under 5 MB go whole, at most 10 min, MP4/WebM/MOV | media-transfer-guide (2026-11-26) |
| Status | `POST .../v2/post/publish/status/fetch/` with `publish_id`. Statuses: `PROCESSING_UPLOAD`, `SEND_TO_USER_INBOX` (draft delivered), `PUBLISH_COMPLETE` (user posted it), `FAILED` plus `fail_reason`. 30 requests/min. The `publish_id` format is **not documented** | get-video-status (2026-11-26) |
| Limits | 6 init requests/min per token. **At most 5 pending inbox shares in 24 h** (`spam_risk_too_many_pending_share`, 403). Direct Post: about 15 posts/day per creator | upload-video and content-sharing-guidelines |
| Token endpoint | `POST https://open.tiktokapis.com/v2/oauth/token/` with `client_key`, `client_secret`, `grant_type=refresh_token`, `refresh_token` | oauth-refresh-a-user-access-token (2026-11-30) |
| **Token lifetimes** | **Conflicting.** The token-management page says access 2 hours and refresh 180 days. The refresh reference's example says `expires_in` 86400 (24 h) and `refresh_expires_in` 31536000 (365 days). Both updated 2026-11-30. The brief's "24 h / 365 days" matches only the example. Design so neither number matters | oauth-user-access-token-management, oauth-refresh-a-user-access-token |
| **Refresh tokens rotate** | "A refresh request will return a different `refresh_token`... If you keep using a refresh token that has been replaced, later refresh requests fail." Every run must store the new one | both OAuth pages |
| AI label | No field on the inbox route. The owner sets the AI-generated label in the app when posting. TikTok's labelling policy for realistic AI content: **not re-read here** (Auditor task) | |
| Sandbox | Up to 10 target accounts, each one the owner owns, added with its login. No public posting via the Content Posting API. Inbox drafts in sandbox: **unverified** (S0 tests it) | add-a-sandbox, search summary |

**Scopes.** Ask for `video.upload` only. Login Kit may require `user.info.basic` alongside it (**unverified**; take it only if the portal forces it). Do not ask for `video.publish`: we cannot use it publicly, and app review says unneeded scopes delay review.

## 3. $0 rule and the threat model

**$0.** The TikTok developer account, sandbox and Content Posting API have no paid tier and need no payment method (not contradicted by any page read). Runs add one job of about 2 minutes to `daily_publish.yml`; the repo is public, so minutes are not metered. `gh` is preinstalled on the runners: no new dependency. The upload uses the standard library, like `youtube.py`.

**New integration, so CSO and Auditor review are required** (`docs/threat-model.md` section 5, "Any new provider": its own plan, CSO and Auditor pass).

### The token-storage problem (the main CSO decision)

Refresh tokens rotate on every use. So the daily job must write the new refresh token back to GitHub Secrets. `GITHUB_TOKEN` cannot write secrets, so this needs a fine-grained PAT. That is a new kind of credential for this repo.

GitHub's permissions table (docs.github.com, read 2026-12-07):
- writing a **repository** secret needs "Secrets: write";
- writing an **environment** secret needs "Environments: write".

The page does not say either can be narrowed to one secret or one environment (**unverified, assume not**). So:
- **Option R (recommended): the refresh token is a repository secret, written with a "Secrets: write" PAT.**
  - A leaked PAT can overwrite any repo secret (`GEMINI_API_KEY`, `CLOUDFLARE_*`, `TIKTOK_REFRESH_TOKEN`). It can neither read them nor touch the `youtube` environment.
  - The refresh token, as a repo secret, can be read by a workflow on any branch, like `GEMINI_API_KEY` today (accepted risk P1-1).
  - Its blast radius is small: `video.upload` only creates inbox drafts the owner must tap, capped at 5 pending.
  - The PAT itself lives in a new `tiktok` environment (main-only) with the client key and secret.
- **Option E: the refresh token is an environment secret in `tiktok`, written with an "Environments: write" PAT.**
  - Everything TikTok stays behind main-only.
  - But a leaked PAT can rewrite the **`youtube`** environment's secrets and its deployment-branch rule: the P1-1 control. That is a path to the YouTube upload token. Rejected unless GitHub can scope it to one environment.
- **Option C (not recommended): keep the refresh token encrypted on the `ledger` branch**, with an `openssl` key in the `tiktok` env.
  - No GitHub-writing credential.
  - Hand-rolled crypto in a public repo, and the record job would have to commit the ciphertext.

The job layout follows R16.2 to the letter, but not its spirit. The upload job holds TikTok secrets and a PAT that writes secrets (not contents). `tests/workflow_rules.py` treats only `permissions:` as write. The rule update is a `test_author` task (p7-workflow-tests) and a CSO ruling (p7-cso-design).

### STRIDE rows to add (threat model version 5, new section 4.16 "TikTok inbox publish")

| STRIDE | Threat | Control to build |
|---|---|---|
| Spoofing | A stolen TikTok refresh token or client secret is used to send drafts | Secrets only in the `tiktok` env or one step's env. `video.upload` scope only. Revoke-and-re-mint runbook |
| Tampering | **The secrets PAT overwrites other secrets** (Gemini, Cloudflare) | Option R: "Secrets: write" only, one repo, an expiry. Held only by the store step, which runs `gh secret set` and no repo code. Owner rotation in the runbook |
| Tampering | A redirect or forged `upload_url` sends the token or video elsewhere | `_NoRedirect` opener as in `youtube.py`. `upload_url` must be https on `TIKTOK_UPLOAD_HOST`. API host fixed in constants |
| Repudiation | Which run sent which draft | TikTok ledger record with `publish_id`, `run_id` and `run_attempt` |
| Information disclosure | The rotated refresh token printed by `gh`, Python or a failed step | `::add-mask::` before any use. Passed to `gh` on **stdin**, never argv. Written to `$RUNNER_TEMP` files with mode 0600. Error messages redact stored values (the `stored` list pattern in `youtube.py`) |
| Information disclosure | The token is readable by branch workflows (Option R) | Low impact for posting (drafts only), but see the next row |
| Spoofing and denial of service | **Any single use of the refresh token outside the pipeline kills the pipeline's copy.** That includes a branch workflow, an agent session or an exfiltrated copy, because tokens rotate. Whoever refreshed then holds the chain. Unlike a leaked Gemini key, which keeps working for both, this locks the owner out | CSO weighs this against Option E. Owner revokes the app and re-mints (runbook). Agent deny rules already block `gh workflow run` of `daily-publish` |
| Denial of service | **The run dies after refresh but before store:** the old token is dead and the new one is lost, so the channel is locked out until the owner re-mints | Store immediately after refresh, before any upload. Runbook section "TikTok token lost". The YouTube path is unaffected |
| Denial of service | The 5-pending-drafts cap blocks uploads | The 403 before any bytes releases the claim and turns the run red (GitHub email). No backlog in v1 |
| Elevation of privilege | A TikTok failure blocks or re-runs YouTube | Separate ledger folder and jobs. TikTok jobs run only after `record` succeeds and never feed back into `pick` |
| Elevation of privilege | Sandbox app switched off or app flagged by TikTok | Accepted, owner falls back to manual. Auditor checks the terms |

## 4. Design

**Where it fits.** Same daily run, same `final-video` artifact, three new jobs in `daily_publish.yml` after `record`. They mirror YouTube's claim, upload and record jobs:

- `tiktok-claim` (write, no secret):
  - `needs: [render, upload, record]`, `if: needs.record.result == 'success' && needs.upload.outputs.video_id != ''`, so only a script YouTube just published. `record` also succeeds when it releases a claim (`sent=false`), so a gate on `record` alone would send a TikTok draft for a script that is not on YouTube; the next day `pick` chooses the same script again and the platforms fall out of step.
  - Refuses if any record in `ledger/data/published-tiktok/` has `publish_id: null`, or if this script already has one.
  - Writes a claim `data/published-tiktok/<id>.json` with `publish_id: null`, `run_id`, `run_attempt`.
- `tiktok-upload` (environment `tiktok`, read-only token). Three steps, each holding only its own secret:
  1. Refresh. Only `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` and `TIKTOK_REFRESH_TOKEN` are in env. `python -m pipeline.publish.tiktok refresh` writes the access token and the new refresh token to 0600 files in `$RUNNER_TEMP` and prints nothing secret.
  2. Store. Only `TIKTOK_SECRETS_PAT` is in env. The step masks the token, then runs `gh secret set TIKTOK_REFRESH_TOKEN < file`. A failure stops the job before any upload (sent=false), and the runbook tells the owner to re-mint.
  3. Upload. No secret env; the step reads the access token file. `python -m pipeline.publish.tiktok upload <script> <mp4> <access-file> "$GITHUB_OUTPUT"`:
     - checks the claim like YouTube's upload job;
     - init inbox, one PUT of the whole file, then polls status up to `TIKTOK_STATUS_POLLS` times;
     - writes `publish_id` and `sent` to the output, and the caption to `$GITHUB_STEP_SUMMARY`.
- `tiktok-record` (write, no secret):
  - a `publish_id` completes the record;
  - `sent=false` releases the claim;
  - anything else keeps the claim and fails, which blocks **TikTok only**.

**Ledger per platform.** Use a new `TikTokRecord` schema in a separate folder. Do not extend `PublishRecord`: it is strict with every field required, live records already exist on `ledger`, and `pick.py` rule 1 refuses on any null `youtube_video_id`, so a shared record would let a TikTok failure stop YouTube. This gives the outcomes the brief asked for:
- YouTube success plus TikTok failure: YouTube is recorded and never repeated, and TikTok is released or kept on its own.
- No double post: the TikTok claim is written before any byte, per script.

`TikTokRecord` fields:
- `script_id`, `script_sha`, `claimed_at`;
- `publish_id: str | None`, `sent_at: AwareDatetime | None`, set together;
- `run_id`, `run_attempt`.

The `publish_id` pattern is fixed by the contract task from the value S0 records, since TikTok does not document it.

**No catch-up in v1.** TikTok only ever gets today's YouTube script. If TikTok fails, that script gets no draft and the owner posts it by hand (runbook). A catch-up queue waits until the owner asks for it (YAGNI).

**Idempotency.**
- Claim before upload. The upload refuses a claim from another run or attempt.
- A kept claim means "check the TikTok inbox, then fill in or delete the record", the same as the YouTube runbook.
- A duplicate draft is still not a public post, because the owner taps Post. So the worst case of a mistake here is a spare draft, not a double post.

**Failure handling.** No in-run retry; tomorrow is the retry, as with YouTube. `TikTokUploadError(sent=...)` works like `UploadError`:

| Case | `sent` | Effect |
|---|---|---|
| Refresh fails | false | Released |
| Store fails | false | Released, owner re-mints |
| `spam_risk_too_many_pending_share` or other init 4xx | false | Released |
| PUT started, then failure or timeout | true | Kept |
| Status `FAILED` with a known `fail_reason` after the PUT | the CLI emits `sent=false` | Released. Nothing reached the inbox, and a draft is never public anyway, so `tiktok-record` keeps just two outcomes (a `publish_id`, or `sent=false`) |
| Status still processing after the polls | unknown | Kept |

Every failure turns the run red, so GitHub emails the owner.

**Caption and hashtags.** The inbox API takes no caption, so the owner pastes it. Rules:
- The TikTok caption is the script's title, a blank line, then a hashtag line **without `#Shorts`**: up to `HASHTAGS_FROM_TAGS` hashtags from the tags. Plus the credit line if the Auditor says O3's credit applies on TikTok too.
- At most 2200 characters (the Direct Post title limit, kept for a later switch).
- `hashtag_line` always puts `HASHTAG_FIXED` (`#Shorts`) first, so this needs a contract change to `pipeline/script/hashtags.py`, for example a `fixed` argument, `None` for TikTok. That is a locked-test change by `test_author` in p7-contracts.
- The caption is shown in the run's step summary. The owner may want it in the approval PR as well (open question Q3).
- The owner turns on TikTok's AI-generated label when posting (runbook).

**Constants** (`pipeline/constants.py`; every number lives there):
- `TIKTOK_TOKEN_ENDPOINT`, `TIKTOK_INBOX_INIT_ENDPOINT`, `TIKTOK_STATUS_ENDPOINT`, `TIKTOK_API_HOST`, `TIKTOK_UPLOAD_HOST`, `TIKTOK_SCOPE`;
- `TIKTOK_MAX_FILE_BYTES = 64_000_000`, which keeps every upload a single chunk (multi-chunk is not built);
- `TIKTOK_STATUS_POLLS`, `TIKTOK_STATUS_WAIT_S`, `TIKTOK_CAPTION_MAX`.

**Direct Post later.** If TikTok's rules ever allow it, the swap is small: a different init endpoint, `post_info` (caption, `is_aigc`, privacy), a `creator_info/query` call and a re-review. Not built now.

## 5. Task graph (Phase 7)

**Gate.** Nothing below starts until S0 passes and the owner approves this plan. p7-workflow also waits for YouTube R17. `daily_publish.yml` has exactly one owner task (p7-workflow). Model per role from `.harness/config.yaml`:
- `test_author`, `cso`, `auditor`, `reviewer`, `qa_lead`: opus;
- `implementer`: sonnet;
- `scribe`: haiku.

| Id | Role (model) | Depends on | paths_allowed | Tests / acceptance |
|---|---|---|---|---|
| S0 (owner spike, not a task) | owner, orchestrator helps | plan approved | none (no repo change; findings go in `.harness/handoffs/p7-spike.md`, written by the orchestrator) | One draft lands in @dailymysteriesexplained's inbox from a sandbox app. Record the real `expires_in`, `refresh_expires_in` and `publish_id` sample, and whether the refresh token rotated |
| p7-cso-design | cso (opus) | S0 | `docs/threat-model.md` | Rules on Option R/E/C and adds the 4.16 rows as "Seeded (Phase 7)". Owner reads the ruling |
| p7-contracts | test_author (opus) | p7-cso-design | `pipeline/constants.py`, `pipeline/schema.py` (`TikTokRecord`), `pipeline/publish/tiktok.py` (docstring contract stubs only), `tests/publish/test_tiktok.py`, `tests/publish/test_tiktok_caption.py`, `tests/script/test_hashtags.py`, `.harness/locks.yaml` | Acceptance `tests/publish/test_tiktok.py::test_acceptance`: a fake server sees refresh, then init, then one PUT to the allowed host, then status. The rotated token is written, nothing secret appears in logs, and `publish_id` is returned |
| p7-workflow-tests | test_author (opus) | p7-contracts | `tests/workflow_rules.py`, `tests/test_workflow_safety.py`, `tests/test_daily_publish_tiktok.py` (new), `.harness/locks.yaml` | Rules: the `tiktok` env only on `tiktok-upload`; each secret in one named step only; the PAT only in the store step, with no `python` in that step; tiktok jobs gated on `record` success **and** a non-empty `upload.outputs.video_id`; the claim checks the TikTok folder only. Acceptance `tests/test_daily_publish_tiktok.py::test_acceptance` |
| p7-tiktok | implementer (sonnet) | p7-contracts | `pipeline/publish/tiktok.py`, `pipeline/script/hashtags.py` | `tests/publish/test_tiktok.py`, `test_tiktok_caption.py`, `tests/script/test_hashtags.py`, and the YouTube hashtag tests stay green. Security review (matches `pipeline/publish/**`) |
| p7-workflow | implementer (sonnet) | p7-tiktok, p7-workflow-tests, **YouTube R17 passed** | `.github/workflows/daily_publish.yml` | `tests/test_daily_publish_tiktok.py::test_acceptance`, full workflow safety suite, actionlint. Security review |
| p7-docs | scribe (haiku) | p7-tiktok (parallel with p7-workflow, no shared path) | `docs/runbook.md`, `spec.md`, `architecture.md`, `PRD.md` | Runbook sections: TikTok setup, daily tap with AI label, token lost or PAT expired, kept TikTok claim. PRD gets R23 (TikTok inbox draft) and the PLAN/PRD correction on app review. `python tests/docs_check.py` |
| p7-cso | cso (opus) | p7-workflow | `docs/threat-model.md` | v5 with 4.16 rows checked against the code, plus owner checklist items |
| p7-audit | auditor (opus) | p7-workflow | read-only report | TikTok developer terms for sandbox daily use, AI labelling, credit line on TikTok, data retention |
| p7-qa-lead | qa_lead (opus) | p7-workflow | read-only | Mutation and coverage on `tiktok.py` |

p7-contracts and p7-workflow-tests both touch `.harness/locks.yaml`, so they run one after the other. p7-tiktok and p7-workflow-tests can run in parallel (no shared path). `max_turns`:
- 30 for p7-contracts and p7-tiktok;
- 20 for p7-workflow-tests, p7-workflow and p7-docs.

The task YAMLs are written once the plan is approved.

**What can ship before any audit or review:** all of it, if S0 passes in the sandbox. The inbox route never needs the audit. What cannot ship at all under current terms: public Direct Post, and private Direct Post on the live account (it would make the account private).

## 6. Owner steps, in order

1. **Decide:** inbox-draft spike (this plan) or manual only (zero code). Read section 1 first.
2. **TikTok developer account:**
   - Sign up at developers.tiktok.com with no payment method, with two-factor login on the TikTok account.
   - Create an app. Add Login Kit and Content Posting API (inbox / upload only, not Direct Post), with scope `video.upload` only, plus `user.info.basic` if forced.
   - Register an https redirect URI you control. The auth code shows in the address bar; the YouTube Playground step is the model. Whether sandbox needs URL or domain verification for `FILE_UPLOAD` is **unverified**.
3. **Sandbox:** add @dailymysteriesexplained as a target user. A draft is never public, so the live account is safe for inbox tests. Never run a Direct Post test on it.
4. **S0 spike:** mint the first token by hand (authorize URL, then the token exchange) and send one draft, with the orchestrator's step list. Confirm:
   - the draft arrives;
   - it posts publicly from the app with the AI label on;
   - what the token response says.
5. Read and approve the p7-cso-design ruling (PAT option).
6. **After YouTube R17 passes:**
   - Create the `tiktok` environment, main-only, holding `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` and `TIKTOK_SECRETS_PAT`.
   - Add `TIKTOK_REFRESH_TOKEN` as a repo secret (Option R).
   - The PAT is fine-grained: this repo only, "Secrets: write" only, with an expiry and a calendar reminder.
7. Sign off threat model v5 and the p7-audit report.
8. Dispatch `daily-publish` once by hand, then open the TikTok inbox, paste the caption from the run summary, set the AI label and tap Post.

**Realistic timeline**, if S0 passes this week:
- code and reviews: about 1 to 2 weeks of task sessions;
- p7-workflow merges only after YouTube R17, which has not run yet.

So the earliest automatic **draft** is late December 2026 at best. **Public auto-posting: not reachable under TikTok's current terms**; no date.

## 7. Open questions for the owner

- **Q1. Is the one-tap inbox route worth building?** Against the manual YouTube Studio download it saves about a minute a day. It adds a secret-writing PAT and depends on a sandbox app TikTok may not tolerate for daily use. Default: run S0, then decide. **Owner decision 2026-12-07: inbox drafts, gated on S0; post by hand until then and if S0 fails.** Schedulers were researched and set aside: Buffer Free plus API posts publicly with no tap but needs a TikTok Business account, which third-party guides say rules out Creator Rewards (unverified against TikTok's own page); Zernio free shares a daily cap across all its customers and its AI-label field is unconfirmed. Revisit Buffer if TikTok's own docs confirm that Business accounts can join Creator Rewards, or if the owner drops the income goal.
- **Q2. Token storage:** Option R (recommended), E or C (section 3). The CSO rules, you approve.
- **Q3. Where should the TikTok caption appear?** The run summary (default), the approval PR body too, or both.
- **Q4. Does the credit line (O3) go on TikTok captions?** Default: follow the Auditor.
- **Q5. On a TikTok failure, should the next day try the missed script again (catch-up)?** Default: no; post it by hand.
- **Q6. Do you have, or will you make, a second TikTok account for any private Direct Post test?** Default: no Direct Post tests at all.
- **Q7. PLAN.md section 2 and PRD 2026-11-15 say inbox upload needs only `video.upload` approval.** App review now forbids personal-use apps. May p7-docs correct both, once S0 has shown what works?
