# Handoff: p3i-tiktok-facts

**Read first:** app review is very unlikely to pass for this tool, and the sandbox docs do not say whether
inbox drafts work. Do not start p3i-tiktok-contracts until the owner has sent one test draft from a sandbox
app (runbook section 11) or has dropped the track.

## Goal
Check the TikTok and GitHub facts in the "Not checked" table of p3i-tiktok-plan.md.

## Status
done. Checked 2026-12-28 by the orchestrator with the web-fetch agent.

## Findings
| Item | Verdict | Fact | Source (developers.tiktok.com/doc/ unless said) |
|---|---|---|---|
| App review | changed | `video.upload` needs approval. "Apps must not be for private or personal use." | app-review-guidelines, content-posting-api-get-started-upload-content |
| Sandbox drafts | not found | Up to 10 target accounts you own. No Content Posting API "for public videos". Inbox drafts and expiry are not stated | add-a-sandbox |
| Authorize URL | confirmed | As written. Desktop adds PKCE | login-kit-web, login-kit-desktop |
| Redirect URI | confirmed | Web: https, static. Desktop: localhost or 127.0.0.1 with a port and PKCE | same |
| Tokens | changed | Access 2 h, refresh 180 days. A refresh returns a new refresh token and voids the old one. Extension of the 180 days is not stated | oauth-user-access-token-management |
| `user.info.basic` always added | not found | The answer lists the scopes the user authorized | oauth-get-a-user-access-token |
| Inbox init | confirmed | URL and fields as written; no caption or AI-label field | content-posting-api-reference-upload-video |
| Chunks | changed | 5 to 64 MB, last up to 128 MB. A file over 64 MB needs several chunks | content-posting-api-reference-send-video-file |
| Upload host | confirmed | open-upload.tiktokapis.com in the example only; not a stated rule. PUT also needs Content-Length | same |
| Status | confirmed | As written, plus PROCESSING_DOWNLOAD for URL pulls | content-posting-api-reference-get-video-status |
| Errors | partly | `code` "ok"; 5 pending per 24 h, HTTP 403. Errors inside HTTP 200 not stated | tiktok-api-v2-error-handling |
| Rate limit | changed | 6 requests a minute per user access token | content-posting-api-reference-upload-video |
| PAT permission | not found | The REST page names no fine-grained permission | docs.github.com/en/rest/actions/secrets |
| `::add-mask::` job-wide | not found | Not stated in words; an example uses a masked value in a later step | docs.github.com workflow-commands |
| Brands and watermarks | confirmed | Apps must not add a brand name, logo or watermark to shared content | content-sharing-guidelines |

## What changed (and why)
`docs/runbook.md` section 11 and the plan handoff, to match the findings.

## Decisions made
Code plan unchanged apart from the numbers: one chunk, `TIKTOK_MAX_CHUNK_BYTES` 64 MB, larger files fail
with nothing sent. p3i-tiktok-contracts also sends Content-Length and takes 180 days for the refresh token.

## Tried and abandoned
none

## Known risks
- The channel name drawn in the frame (docs/DESIGN.md) may count as a brand name under the sharing
  guidelines. CSO and owner to judge before TikTok goes live.
- The sandbox may stop working or expire without notice; posting by hand is the fallback.

## Next step
Owner: make the sandbox app and send one test draft, or drop TikTok automation.

## Docs
PRD.md section 7: the findings above (close-out).

## Evidence
web-fetch agent run, 2026-12-28; 16 developers.tiktok.com and docs.github.com pages.
