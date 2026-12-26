# Owner runbook: daily publish (Workflow B)

Short steps for the owner. The workflow is `.github/workflows/daily_publish.yml`. Only the `main` branch publishes. Nothing here puts a secret value in the repo.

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

## 2. A daily run went red

Open the run, then the first job that failed. Find the job name and the last message it printed.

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

A kept claim blocks the next pick. Every later run stops with "unconfirmed claim for ...".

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

The queue runs at 7 videos a week. Workflow A (weekly-scripts) runs on Wednesday and Saturday at 06:00 UTC and writes 4 scripts each time, so it uses 8 sources a week and the queue gains one spare script a week.

1. Every second weekend, add about 16 new `sources/*.yaml` files by pull request. Follow the content rules in PLAN.md section 4. You review the facts yourself.
2. Merge the refill before the next Workflow A run.
3. Merge or close each scripts pull request before the next run (Wednesday's before Saturday 06:00 UTC, Saturday's before Wednesday). A run only sees scripts on `main`, so with the last pull request still open it writes the same sources again. If that happened, close the newer pull request and delete its branch.
4. Do not run Workflow A by hand on a Tuesday, Wednesday, Friday or Saturday. The writer's limit of 20 requests a day resets at midnight Pacific time, so the Wednesday 06:00 UTC run counts against Tuesday's Gemini day and the Saturday run against Friday's; the Flux allowance resets at midnight UTC (lessons.md 2026-11-29). A hand run in the same day as a scheduled run goes over the free limits. The exception is re-running a scheduled run that stopped or failed (section 7).
5. When the batch pull request body says "sources exhausted", or a daily run stops with "queue empty", refill first. A "queue empty" run publishes nothing, so it is safe to leave red until the refill lands.
6. In the scripts pull request, a chart or steps script shows a "Text:" line under some scenes. That is the statement the video draws on screen for that scene. Read it like the narration: its numbers are checked against the cited facts, its words are not.

## 6. `lock-resolve` is red on a pull request

The `lock-resolve` job in CI resolves the hashed render and generate locks. Red means pip cannot install a lock as written.

1. Open the job and read the last pip error. It names the package and the reason (a cap, a missing hash, an sdist-only dependency).
2. A Dependabot bump: do not merge. If another package caps the bumped one, close the PR with `@dependabot ignore this major version` and add a bare ignore in `.github/dependabot.yml`. If the bumped package pulls in a new dependency, either bump both together or ignore it.
3. A lock you edited by hand: regenerate the affected block with `pip download` and `pip hash`, never type a hash.
4. Nothing was published or claimed; the job only resolves. Leave the PR open until it is green.

## 7. `weekly-scripts` stopped early

The generate job log ends with a warning, and the PR body (if any script was written) has a "Stopped early" line.

1. "Gemini daily quota used up": the free tier's 20 requests a day for the writer model is gone. Do not re-run the same day. Run it again after the next reset (midnight Pacific time, 08:00 UTC).
2. "N Gemini errors in a row": Google was overloaded (HTTP 503). Wait a few hours and run again.

Before a re-run: if the run opened a pull request, merge or close it first (section 5, step 3). If its paint job ran, wait for the next UTC day, so Flux is not spent twice in one day.
3. Scripts already written are in the PR. The sources that were left out are picked again on the next run, so nothing is lost.
4. The log line "<N> Gemini requests" says how many requests the run really sent, retries included.

## 8. Cloudflare and the paintings

Workflow A's `paint` job makes the paintings with Cloudflare Workers AI (flux-1-schnell), and the scripts pull request commits them to `queue/images/<script id>/<scene>.jpg`, scene numbers starting at 1. Only "story" and "map" scripts get paintings. A toon script (one with a `cast`) gets one sprite per cast member, `queue/images/<script id>/<cast id>.jpg`. Only the `paint` job holds the two Cloudflare secrets; the render and publish jobs call no Cloudflare API.

### Token setup and scope

1. Keep the Cloudflare account on the free Workers plan with no payment method and two-factor login on. Without a payment method the free daily allocation errors when it runs out instead of billing.
2. Create an API token with only the account's Workers AI permissions, on this one account, with no zone and no other account permission (threat model section 7, item 9). The exact dashboard menu and permission names are not recorded in the repo: owner to confirm.
3. Add two repo secrets (Settings, Secrets and variables, Actions; owner to confirm the menu path): `CLOUDFLARE_API_TOKEN` with the token and `CLOUDFLARE_ACCOUNT_ID` with the account id. The account id must be exactly 32 lowercase hex characters, or every call fails before it is sent. Do not paste either value into issues, logs or commits.

### Rotate the token

Use this when the token may have leaked, or every painting fails with an authorisation error.

1. Roll or delete the token in the Cloudflare dashboard and create a new one with the same scope (owner to confirm the dashboard steps).
2. Replace the `CLOUDFLARE_API_TOKEN` repo secret. The account id does not change.
3. A leaked token can use up the daily allocation and make images under your account. It cannot create a bill while the account has no payment method.

### The daily quota

- The free allocation resets at 00:00 UTC. One batch makes at most `FLUX_MAX_IMAGES_PER_BATCH` calls.
- When Cloudflare answers that the daily allocation is used up, the batch stops calling at once. Every prompt left gets a "Flux daily quota used up, not painted" flag in the "Paintings" section of the pull request body. Past the batch cap the flag says "batch image cap reached, not painted".
- Run at most one Flux-spending Workflow A run per UTC day (section 5, step 4, and section 7). A second run the same day finds the allocation used.
- A scene without a painting keeps the painting before it, and a painted script with no painting at all renders on its flat set.

### A prompt edit does not repaint

Editing an `image` prompt in the scripts pull request does not make a new painting; nothing in the repo repaints a script. The committed painting still shows. If it no longer fits, delete it (next section).

### Delete a painting

1. In the scripts pull request, or later by a pull request to `main` before the video's publish day, delete `queue/images/<script id>/<n>.jpg` (or the `<cast id>.jpg` sprite of a toon script).
2. That scene then keeps the painting of the scene before it. If you delete scene 1's painting, the first painting left shows from the start. With every painting of a script deleted, the video falls back to its flat set.
3. Deleting a file takes it out of the video, not out of git history. See the next section if it must not stay public.

### Remove a painting that is already public

The repo is public, and `open-pr` pushes the `scripts/<date>` branch before you open the pull request, so every painting is public before review. A deleted file stays in its commit, and GitHub keeps pull request refs.

1. If the pull request is not merged, close it and delete its branch. Its sources are not used on `main`, so the next Workflow A run can pick them again.
2. If it is merged, delete the file by a pull request to `main` (previous section).
3. To remove the image from history, ask GitHub Support to purge it (owner to confirm the request form). Nothing in the repo can do this.

## 9. Give approved scripts a toon spec (respec)

A `rejected, dry build: ...` line under "Sprite keys" in a scripts PR means the script's toon spec cannot be built or fails a render check. Respec that script.


Approved scripts written before the toon port have no cast. Dispatching `weekly-scripts` with the `respec` input gives up to 4 of them a spec, in name order, and opens a `respec/<day>-<run id>` pull request for you to read. It spends the writer's quota and Flux like a normal run.

1. Dispatch in a safe window: from Sunday 08:00 UTC until Tuesday 07:00 UTC, or from Thursday 08:00 UTC until Friday 07:00 UTC (the end is not included). The workflow refuses the other times, because the writer's quota day is the Pacific date. Section 5 step 4 keeps the writer's other days free of hand runs.
2. Merge or close the previous respec pull request first. A run only sees scripts on `main`, so a second dispatch before the merge picks the same scripts and spends the same calls.
3. In Actions, open `weekly-scripts`, choose Run workflow on `main`, tick `respec` and run it.
4. In the pull request, read each script's cast and its `Spec:` line. Check the `Text:` lines like the narration (section 5, step 6). Merging the pull request approves the scripts and their sprites.
5. Repeat from step 1 until a run ends red with "0 scripts respecced" in the generate job log. That red run means nothing is left, and it is expected.

A script that fails every time keeps its place in name order, so a run can stop on the same four scripts. If the log shows the same scripts left as they were on two runs, read the reasons in the log before dispatching again.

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
