# Handoff: p7-spike (S0, owner spike with the orchestrator)

## Goal
Prove that a TikTok sandbox app can put one draft in @dailymysteriesexplained's inbox, and that the owner can post it publicly with the AI label (`.harness/handoffs/p7-tiktok-plan.md`, step S0).

## Status
Passed, 2026-12-07.

## What changed (and why)
No repo code. The owner set up the developer app; the orchestrator drove the API from a throwaway local script in job scratch (stdlib only, secrets kept in a local JSON file and never printed).

Setup:
- Developer account: TikTok for Developers, signed in with the channel's Gmail address (email and password; the portal has no 2-step setting, so the Gmail's 2-step is the protection).
- App `dme-uploader`, ownership Individual, type Other. Production side left as a draft and never submitted for review.
- Sandbox `s0-test`: Login Kit and Content Posting API added, Direct Post off. Scopes `user.info.basic` (comes with Login Kit) and `video.upload`. Platform Web; website, terms, privacy and redirect URI all `https://github.com/nan3r0/Machine`. Target user `dailymysteriesexplained`.

Run:
1. Authorize URL `https://www.tiktok.com/v2/auth/authorize/` with scope `user.info.basic,video.upload`, no PKCE (web). The code came back on the redirect page's address bar.
2. Token exchange `POST /v2/oauth/token/`: scope `user.info.basic,video.upload`, `expires_in` 86400, `refresh_expires_in` 31536000, Bearer. Whether the refresh token rotates on use was not tested.
3. Inbox init `POST /v2/post/publish/inbox/video/init/` with `FILE_UPLOAD`, one chunk (8,108,333 bytes, round 10 B.mp4): 200, `publish_id` of the form `v_inbox_file~v2.<19 digits>`.
4. `PUT upload_url` with `Content-Range: bytes 0-8108332/8108333`: 201.
5. Status `POST /v2/post/publish/status/fetch/`: `PROCESSING_UPLOAD` for about 15 minutes, then `SEND_TO_USER_INBOX`.
6. The draft appeared in the app. On the post screen, "Who can watch" offers Everyone and the AI-generated content label is available. The owner saved it as a draft and did not post (the voice pause fix is not built yet).

## Decisions made
- The redirect URI is the public repo page; it only displays the one-time code.
- No public post during S0: Everyone being selectable was accepted as the proof.

## Tried and abandoned
none

## Known risks
- The sandbox client secret appeared in the orchestrator's chat (tool output); the owner may reset it in the portal.
- Processing took about 15 minutes, so the publisher must not treat a long `PROCESSING_UPLOAD` as failure.
- Refresh-token rotation is still unverified; p7 contracts should confirm it on the first refresh.
- Daily use of a sandbox app is not covered by any TikTok statement.

## Next step
Owner approves the Phase 7 plan; then p7-cso-design (token storage ruling) per the plan's task graph.

## Docs
- p7-tiktok-plan.md: S0 passed (fold in at Phase 7 start).
- None else.

## Evidence
API responses above, recorded by the orchestrator on 2026-12-07; owner's check of the post screen.
