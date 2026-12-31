# Owner runbook: the batch and the review (Workflow A)

Short steps for the owner. From the review flow (owner, 2026-12-29; plan `.harness/handoffs/p3i-review-flow-plan.md`), `weekly-scripts` (`.github/workflows/weekly_scripts.yml`) writes the scripts and uploads each video to YouTube as private; you watch and publish (section 12). Until task p3i-batch merges, it still opens a scripts pull request and `daily_publish.yml` stays disabled; p3i-batch deletes it. Only the `main` branch publishes. Nothing here puts a secret value in the repo.

## 1. One-time setup

1. Create the `youtube` environment: Settings, Environments, New environment. Add three environment secrets: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` and `YOUTUBE_REFRESH_TOKEN`.
2. Set the environment's deployment branches to "Selected branches" and allow only `main`. The upload job uses this environment, so no other branch can read the YouTube secrets.
3. Create the `ledger` branch once, from a fresh clone (not a worktree):
   ```
   git switch --orphan ledger
   mkdir -p data/published
   touch data/published/.gitkeep
   git add data/published/.gitkeep
   git commit -m "Start the publish ledger"
   git push origin ledger
   ```
   Until this branch exists, the render job cannot check it out, so the run goes red. That is the safe result.
4. Turn on the rulesets after the ledger branch workflow has merged, not before. Otherwise the old claim job's pushes to `main` fail.
   - `main`: restrict deletions, block force pushes, require a pull request (0 approvals), require the status check `check`. Add no bypass list. Leave "require branches to be up to date before merging" off (turned off 2026-12-08); the required check still runs on every PR.
   - `ledger`: restrict deletions and block force pushes. Do not tick "restrict updates", because it would block the bot too.
5. Add the agent deny rules in the Claude Code settings (owner only). Done 2026-12-08: `permissions.deny` in `.claude/settings.json` holds `Bash(git push origin main:*)`, `Bash(git push origin ledger:*)`, `Bash(gh pr merge:*)`, `Bash(gh run rerun:*)`, `Bash(gh workflow run daily-publish:*)` and `Bash(gh workflow run weekly-scripts:*)`. These match the start of a command only, so the rulesets stay the real guard. Dispatch R17 and other manual runs yourself from the Actions tab or your own terminal.
6. Set failure emails: Settings, Notifications, Actions. Turn on the email for failed workflow runs, so a red daily run reaches you.
7. Set artifact and log retention to 30 days or less: Settings, Actions, General. The render artifact already keeps only 1 day in the workflow file.
8. Set the Google OAuth consent screen to "In production" (Publish app). In "Testing", refresh tokens expire after 7 days.

## 2. A publish run went red

Open the run, then the first job that failed. Find the job name and the last message it printed.

After p3i-batch: the messages of steps 3 to 5 appear once per script, and step 1 is gone (no pick). One failed video does not stop the others of the run. A failed voice, render or QA step happens before any claim, so nothing was claimed or sent: use "Re-run failed jobs" within 3 days and only that script resumes. Otherwise that video is lost; the next batch writes new scripts. Where a step below says "the next day retries", read this paragraph.

1. **pick** (inside the render job): the step stops with one of these messages.
   - "pick gave an unexpected script id" or "unexpected script hash": nothing was claimed. Check the script file in `queue/approved/`. The next day retries.
   - "queue empty: no approved script is due": nothing was claimed and nothing was published. Refill the queue (step 5). Safe to leave red.
   - "ledger folder missing": the `ledger` branch is missing or moved. Check step 1.3. Nothing was claimed.
   - "unconfirmed claim for ...": a claim is kept. Go to step 3.
2. **render**: the render failed before any claim. Nothing was claimed. Fix the cause in the log. The next day retries.
3. **claim**: nothing was claimed or sent. Messages:
   - "the ledger already holds a record for this script": check the ledger for that script before anything else.
   - "main no longer holds the approved script that was rendered": a script changed on `main` after the render. Nothing was sent.
   - "unexpected run id or attempt" or a push error: nothing was sent.
4. **upload**: the guards print "nothing sent" when they stop before the upload. Messages:
   - "the ledger holds no claim from this run and attempt, nothing sent".
   - "the script differs from the rendered version, nothing sent".
   - If the "Upload to YouTube" step never started, nothing reached YouTube. The claim is kept until you delete its record (step 3).
   - If the "Upload to YouTube" step started and failed, check the channel first (step 3).
5. **record**: prints "the upload outcome is unknown, claim kept: check the channel" when the upload did not report a result. Also "unexpected video id, claim kept" and "the ledger holds no claim from this run for this script". In each case the claim stays on the ledger. Go to step 3.

## 3. A claim is kept

A kept claim blocks that one script: no run uploads it again. (Before p3i-batch it blocked the next daily pick: every later run stopped with "unconfirmed claim for ...". The batch only uploads its own new scripts, so a kept claim stops nothing else.)

1. Check the YouTube channel first. Look for the video of that script.
2. If the video is on the channel: on the `ledger` branch, open `data/published/<script_id>.json`. Set `youtube_video_id` to the 11-character id from the video URL, and set `published_at` to the upload time in UTC, format `YYYY-MM-DDTHH:MM:SSZ`. Commit and push to `ledger`.
3. If no video is on the channel: on the `ledger` branch, delete `data/published/<script_id>.json`. Commit and push to `ledger`. The script is picked again on the next run.
4. Never re-run failed jobs while a claim is kept. A re-run of the whole workflow counts as a new run attempt and can change what the guards see.
5. The one safe re-run: the upload job succeeded and only the record job failed (for example, a push race). Re-run only the record job. It fills in the video id from the earlier upload.
6. A record with a video id is never changed by the workflow. Do not edit one unless step 2 says so.
7. Delete only claim-only ledger records, never one that has a video id.

## 4. Token revoke and rotate

Use this when a token may have leaked, or the upload job fails with an authorisation error.

1. Revoke the app: myaccount.google.com, Third-party access. Remove the app there.
2. Reset the OAuth client secret in the Google Cloud console if the client secret may have leaked.
3. Make a new refresh token in the OAuth 2.0 Playground, using the same client. Delete the Playground redirect URI from the client afterwards.
4. In Settings, Environments, `youtube`: replace `YOUTUBE_REFRESH_TOKEN` (and `YOUTUBE_CLIENT_SECRET` if you reset it). Do not paste values into issues, logs or commits.

## 5. Refill the sources and the queue

Each batch run (Wednesday and Saturday at 06:00 UTC) writes up to 4 scripts, so it uses up to 8 sources a week. A source counts as used once a script cites it, on `main` or on the `ledger` branch, even if its video was not made.

1. Every second weekend, add about 16 new `sources/*.yaml` files by pull request. Follow the content rules in PLAN.md section 4. You review the facts yourself.
2. Merge the refill before the next Workflow A run.
3. Until p3i-batch merges: merge or close each scripts pull request before the next run; a run only sees scripts on `main`, so with the last one open it writes the same sources again. After p3i-batch there is no scripts pull request.
4. Do not run Workflow A by hand on a Tuesday, Wednesday, Friday or Saturday. The writer's limit of 20 requests a day resets at midnight Pacific time, so the Wednesday 06:00 UTC run counts against Tuesday's Gemini day and the Saturday run against Friday's; the Flux allowance resets at midnight UTC (lessons.md 2026-11-29). A hand run in the same day as a scheduled run goes over the free limits. The exception is re-running a scheduled run that stopped or failed (section 7).
5. When a batch run goes red with "sources exhausted", refill first. It made no video, so it is safe to leave red until the refill lands.
6. Until p3i-batch: in the scripts pull request, a chart or steps script shows a "Text:" line under some scenes. That is the statement the video draws on screen for that scene. Read it like the narration: its numbers are checked against the cited facts, its words are not.

## 6. `lock-resolve` is red on a pull request

The `lock-resolve` job in CI resolves the hashed render and generate locks. Red means pip cannot install a lock as written.

1. Open the job and read the last pip error. It names the package and the reason (a cap, a missing hash, an sdist-only dependency).
2. A Dependabot bump: do not merge. If another package caps the bumped one, close the PR with `@dependabot ignore this major version` and add a bare ignore in `.github/dependabot.yml`. If the bumped package pulls in a new dependency, either bump both together or ignore it.
3. A lock you edited by hand: regenerate the affected block with `pip download` and `pip hash`, never type a hash.
4. Nothing was published or claimed; the job only resolves. Leave the PR open until it is green.

## 7. `weekly-scripts` stopped early

The generate job log ends with a warning, and the PR body (until p3i-batch) or the run summary (after it) has a "Stopped early" line.

1. "Gemini daily quota used up": the free tier's 20 requests a day for the writer model is gone. Do not re-run the same day. Run it again after the next reset (midnight Pacific time, 08:00 UTC).
2. "N Gemini errors in a row": Google was overloaded (HTTP 503). Wait a few hours and run again.

Before a re-run: until p3i-batch, merge or close any scripts pull request the run opened (section 5, step 3). After p3i-batch, never re-run a whole batch on the same Pacific day: it would voice again, and the TTS limit is 10 requests a day.
3. Scripts already written are in the PR (after p3i-batch: they go on to become videos). The sources that were left out are picked again on the next run, so nothing is lost.
4. The log line "<N> Gemini requests" says how many requests the run really sent, retries included.

## 8. Cloudflare and the paintings

A weekly run paints nothing. Only a `repaint` dispatch (section 10) runs Workflow A's `paint` job, which paints with Cloudflare Workers AI (flux-1-schnell); its pull request commits the pictures to `queue/images/<script id>/<scene>.jpg`, scene numbers starting at 1. Only "story" and "map" scripts get paintings. A toon script (one with a `cast`) gets one sprite per cast member, `queue/images/<script id>/<cast id>.jpg`. Only the `paint` job holds the two Cloudflare secrets; the render and publish jobs call no Cloudflare API.

### Token setup and scope

1. Keep the Cloudflare account on the free Workers plan with no payment method and two-factor login on. Without a payment method the free daily allocation errors when it runs out instead of billing.
2. Create an API token with only the account's Workers AI permissions, on this one account, with no zone and no other account permission (threat model section 7, item 9). The exact dashboard menu and permission names are not recorded in the repo: owner to confirm.
3. Add two repo secrets (Settings, Secrets and variables, Actions; owner to confirm the menu path): `CLOUDFLARE_API_TOKEN` with the token and `CLOUDFLARE_ACCOUNT_ID` with the account id. The account id must be exactly 32 lowercase hex characters, or every call fails before it is sent. Do not paste either value into issues, logs or commits.

### Rotate the token

Use this when the token may have leaked, or every painting of a repaint fails with an authorisation error.

1. Roll or delete the token in the Cloudflare dashboard and create a new one with the same scope (owner to confirm the dashboard steps).
2. Replace the `CLOUDFLARE_API_TOKEN` repo secret. The account id does not change.
3. A leaked token can use up the daily allocation and make images under your account. It cannot create a bill while the account has no payment method.

### The daily quota

- The free allocation resets at 00:00 UTC. One run makes at most `FLUX_MAX_IMAGES_PER_BATCH` calls.
- When Cloudflare answers that the daily allocation is used up, the batch stops calling at once. Every prompt left gets a "Flux daily quota used up, not painted" flag in the paint log of the run. Past the batch cap the flag says "batch image cap reached, not painted".
- Run at most one `repaint` per UTC day. A second one the same day finds the allocation used.
- A scene without a painting keeps the painting before it, and a painted script with no painting at all renders on its flat set.

### A prompt edit does not repaint

Editing an `image` prompt in the scripts pull request does not make a new painting; nothing in the repo repaints a script. The committed painting still shows. If it no longer fits, delete it (next section).

### Delete a painting

1. In the repaint pull request, or later by a pull request to `main` before the video's publish day, delete `queue/images/<script id>/<n>.jpg` (or the `<cast id>.jpg` sprite of a toon script).
2. That scene then keeps the painting of the scene before it. If you delete scene 1's painting, the first painting left shows from the start. With every painting of a script deleted, the video falls back to its flat set.
3. Deleting a file takes it out of the video, not out of git history. See the next section if it must not stay public.

### Remove a painting that is already public

The repo is public, and `open-pr` pushes the repaint branch before you open the pull request, so every painting is public before review. A deleted file stays in its commit, and GitHub keeps pull request refs.

1. If the pull request is not merged, close it and delete its branch.
2. If it is merged, delete the file by a pull request to `main` (previous section).
3. To remove the image from history, ask GitHub Support to purge it (owner to confirm the request form). Nothing in the repo can do this.

## 9. Respec (removed)

The `respec` input is gone (p3i-weekly-text). Nothing changes an approved script.

## 10. Repaint sprites that fail the key check

Use this when approved scripts have sprites that are missing or fail the key check (listed under "Sprite keys" in a scripts PR).

1. Merge or close any earlier repaint PR first. The list is made from `main`, so a second run would paint the same sprites again and spend the daily allowance twice.
2. Start it: `gh workflow run weekly_scripts.yml --ref main -f repaint=true`. It writes no scripts, paints at most 32 sprites and shares the daily Cloudflare allowance with the weekly run.
3. Review the PR on branch `scripts/repaint-<day>-<run id>`. "Images changed" lists what was painted, "Sprite keys" what still fails. Merge it if the pictures are right.

What a run without a PR means:

- Green, no PR: nothing needed repainting.
- "no sprite was repainted": the paint job made no picture, often because the daily allowance was gone. Read its log and try another day.
- The paint job did not succeed: nothing is committed, so start it again.

"The key check did not finish" in the PR means the new sprites are unchecked: look at each one, or close the PR and run the repaint again.

## 11. TikTok inbox drafts

Each batch run sends every video it uploads to your TikTok inbox as a draft. You add the caption and tap **Post** in the app. Nothing here costs money: add no payment method to the TikTok developer account.

Checked against developers.tiktok.com on 2026-12-28 (findings in `.harness/handoffs/p3i-tiktok-facts.md`). TikTok's review rules say apps must not be for private or personal use, so do not expect a review to pass. The sandbox is the only route. Its docs do not say whether inbox drafts work there, so one was tried on 2026-12-31: it reached the inbox and played.

### Make the app (once)

1. Sign in at developers.tiktok.com with the TikTok account that owns the channel. Accept the developer terms.
2. Create an app (Manage apps, Connect an app). Use the channel name as the app name. Add an app icon and a one-line description, for example "Sends my own rendered videos to my inbox as drafts".
3. Add the products **Login Kit** and **Content Posting API**. Under Content Posting API, leave Direct Post off; only the inbox upload is used.
4. Under scopes, add `video.upload`. Add nothing else. If the portal forces `user.info.basic`, keep it and tell the orchestrator.
5. Under Login Kit, add one redirect URI: the repo's own page, `https://github.com/<owner>/<repo>`. After you approve the app, TikTok sends your browser there with the code in the address bar. GitHub ignores the code.
6. Stay in **Sandbox** first (decision O-TT2 in `.harness/handoffs/p3i-tiktok-plan.md`). Add your own TikTok account as a sandbox target user. If sandbox drafts do not reach your inbox, stop and tell the orchestrator: do not submit for review.
7. Copy the **Client key** and **Client secret** from the app page. Keep them out of chats, issues and commits.

### Get the refresh token (once, and again when it expires)

1. Open this address in the browser where you are signed in to TikTok, with your values filled in. `state` can be any random word:
   ```
   https://www.tiktok.com/v2/auth/authorize/?client_key=<client key>&scope=video.upload&response_type=code&redirect_uri=https%3A%2F%2Fgithub.com%2F<owner>%2F<repo>&state=<random word>
   ```
2. Approve. The browser lands on the repo page. Copy the `code` value from the address bar, the text between `code=` and the next `&`, as it is. Use it within a few minutes; it works once.
3. In PowerShell on your PC, exchange it. The script asks for each value, so none is saved in your shell history, and it decodes the code for you:
   ```
   $key = Read-Host "client key"
   $secret = Read-Host "client secret"
   $code = [uri]::UnescapeDataString((Read-Host "code"))
   $body = @{ client_key = $key; client_secret = $secret; code = $code; grant_type = "authorization_code"; redirect_uri = "https://github.com/<owner>/<repo>" }
   $answer = Invoke-RestMethod -Method Post -Uri "https://open.tiktokapis.com/v2/oauth/token/" -ContentType "application/x-www-form-urlencoded" -Body $body
   $answer.scope; $answer.refresh_expires_in
   $answer.refresh_token | Set-Clipboard
   ```
   `scope` must show `video.upload`. `refresh_expires_in` is in seconds (about 15,552,000 for 180 days). The refresh token is now on your clipboard.
4. Put a reminder in your calendar 5 months from today to repeat these steps.

### Store the secrets (once)

1. Settings, Environments, New environment: `tiktok`. Deployment branches: "Selected branches", only `main`.
2. Add three environment secrets: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` and `TIKTOK_REFRESH_TOKEN` (paste from the clipboard).
3. Make a fine-grained personal access token (GitHub, Settings, Developer settings, Fine-grained tokens): repository access "Only select repositories" with this repo alone, repository permission **Environments: Read and write**, nothing else, expiry 1 year (GitHub's REST page does not name this permission; if the save is refused, tell the orchestrator). The daily job uses it only to save the refresh token. It saves the current token first, so a wrong or expired PAT stops the run before TikTok can hand out a new token.
4. Add it to the `tiktok` environment as `TIKTOK_SECRETS_PAT`. Put a calendar reminder for its expiry.
5. Only after you sign off the TikTok threat model (task p3i-tiktok-cso): Settings, Secrets and variables, Actions, Variables, add the repo variable `TIKTOK_ENABLED` with the value `true`. Until this exists the TikTok jobs are skipped and YouTube publishes alone.

### Each batch

1. Drafts arrive in your TikTok inbox after the batch run, on Wednesday and Saturday, up to 4 a run.
2. When you publish a video on YouTube, open its draft, paste the caption and the hashtag line from the YouTube description, turn on the AI-generated content label, and tap **Post**. Delete the drafts of videos you scrapped. About 10 seconds each.
3. Do not leave 5 drafts untapped. At 5 pending, TikTok refuses new drafts: the run's remaining drafts are skipped with "clear your TikTok drafts", and those videos get no draft. Download a skipped video from YouTube Studio if you want it on TikTok.

### A TikTok job went red

The YouTube upload does not depend on the TikTok jobs, so check the YouTube result first; a red TikTok job never stops it.

1. "clear your TikTok drafts": post or delete the pending drafts. The next batch sends its drafts as usual.
2. "the refresh token was revoked or expired" or "TikTok rotated the refresh token and saving it failed": make a new refresh token (above) and replace `TIKTOK_REFRESH_TOKEN`.
3. A save refused before the refresh (the PAT check): the TikTok token is still good. Make a new PAT and replace `TIKTOK_SECRETS_PAT`.
4. "outcome is unknown, claim kept": look in your TikTok inbox for that day's draft. If it is there, on the `ledger` branch fill `publish_id` in `data/tiktok/<script_id>.json` (any text, for example `by-hand`) and `sent_at`; if it is not, delete that file. Commit and push to `ledger`. A kept TikTok claim blocks only that script on TikTok.
5. A warning that the refresh token ends soon: make a new one this week.

### Revoke and rotate

1. If the client secret may have leaked: reset it on the app page, then replace `TIKTOK_CLIENT_SECRET` and make a new refresh token.
2. If a refresh token may have leaked: in the TikTok app, Settings, Security, Manage app permissions, remove the app. Then make a new refresh token.
3. If the PAT may have leaked: revoke it in GitHub's token settings, make a new one and replace `TIKTOK_SECRETS_PAT`. Check the repo's secrets were not changed (their "Updated" dates).
4. To stop TikTok drafts at any time: set `TIKTOK_ENABLED` to `false`.

## 12. Review day (from p3i-batch)

Twice a week, after the Wednesday and Saturday runs (they start at 06:00 UTC and take a few hours).

1. Open YouTube Studio on your phone, Content, and filter for Private. The new videos are there with their titles and descriptions.
2. Watch each one. Check the facts you can, the look and the sound.
3. Keep it: publish it now, or schedule it for a free day. One a day keeps the cadence. Then post its TikTok draft (section 11).
4. Scrap it: delete it in Studio, and its TikTok draft. The private videos you have not scheduled are your spare days.
5. Fix a title or description in Studio before publishing if needed. Nothing in the repo changes; the ledger keeps the video id either way.
6. Going away: schedule the spare videos for the days you are gone (PLAN.md section 8).
7. If a run made fewer videos than usual, its run summary on GitHub lists each script left out and why. Nothing to do unless it says "sources exhausted" (section 5).
