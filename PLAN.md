# $0 Automated Faceless Short-Form Video Pipeline — v3 (Cloud-Only)

> **Changes since v2**
> - **One review, of the finished video (owner, 2026-12-29; plan `.harness/handoffs/p3i-review-flow-plan.md`, not built yet).** Twice a week one run writes the scripts, runs the automatic checks, and makes voice, music and video for each, then uploads every video to YouTube as **private** (plus a TikTok inbox draft if TikTok works). Nobody approves scripts. You watch the videos on your phone, then publish or schedule them in YouTube Studio and delete what you do not want. There is no daily upload job and no stored backlog of videos: the spare days sit on YouTube as private videos. This replaces the scripts pull request below, the daily Workflow B and vacation mode.
> - **Runs entirely in the cloud.** No local PC, GPU or Raspberry Pi. Videos are made and published with your computer off.
> - **Scripts are approved in batches through a GitHub pull request** on your phone, instead of approving every video in a chat bot. (Replaced 2026-12-29 by the video review above.)
> - **Fact-check never stops the run.** Numbers, dates and names are checked exactly in code; the wording is checked for meaning by an LLM. Anything uncertain gets flagged in the PR instead.
> - **Captions use forced alignment** against the script text, not plain transcription.
> - **TikTok's 5-pending-drafts limit** is handled by sending one draft a day. (From 2026-12-29: at most 4 drafts a batch, a refused one skipped.)
> - **Vacation mode:** approve weeks of scripts in advance; YouTube and Instagram publish on their own. (Replaced 2026-12-29: schedule spare private videos in Studio, section 8.)
> - **Platform facts re-checked against official docs** (2026-11-15): no YouTube audit needed, uploads have their own quota, Gemini free tier is tight, Instagram uses direct upload, analytics has no swipe-away metric. Everything stays $0: free tiers only and no payment method on any account.
> - **Kokoro is the only voice** (2026-11-15). edge-tts was dropped: it is an unofficial endpoint and may be blocked from cloud IPs.
> - **Voice change (owner, 2026-12-27, not built yet):** future videos use the Gemini TTS voice `Iapetus`, sped up 1.25x, with thinking pauses of about 1.2 s after the hook, after questions and before reveals. It replaces Kokoro once the voice task lands; until then the pipeline still voices with Kokoro, and videos made by hand already use the new voice. Planned 2026-12-28 (`.harness/handoffs/p3i-voice-plan.md`, tasks p3i-voice-measure to p3i-retire-kokoro, PRD R26): the writer marks the reveal, a `voice` job holds the Gemini key and voices the script, the keyless render checks the spoken words by transcription, and a voice error fails the run with no fallback. Both land before gate G2; Kokoro is removed after it.
> - **Signature tune (owner, 2026-12-27, not wired in yet):** every video carries the channel's own music under the voice: pizzicato strings and a light marimba, a build-up after the last question, and a music cut with a vibraphone chord on the one main reveal. `assets/music/signature.py` makes it from the narration's word timings. The writer is to mark the reveal (one a video); task p3i-music moves the tune into the pipeline and mixes it under the voice before compose.

---

## 1. Executive Summary

A free pipeline that **researches, scripts, voices, renders and publishes** short-form videos (YouTube Shorts, Instagram Reels, TikTok). Everything runs on **GitHub Actions** (scheduling and compute), **free cloud APIs** (Gemini for scripts, Cloudflare Workers AI for images) and **open-source CPU tools** (Kokoro, stable-ts, FFmpeg).

**Human input (from 2026-12-29):** twice a week, watch the new private videos on your phone, then publish or schedule each in YouTube Studio (and post its TikTok draft), or delete it. About 10 minutes a batch. Every second weekend, add new `sources/*.yaml` by pull request; that is now the only human check of the facts before a video exists. Before a vacation, schedule the spare private videos ahead in Studio.

**How automatic each platform is (at $0):**

| Platform | Fully automatic? | Requirement |
|---|---|---|
| YouTube Shorts | ✅ Up to the review | The batch uploads every video as private; you publish or schedule it in Studio. Since 2 Nov 2026 uploads from unverified API projects are not locked to private, so the switch to public is yours to make. Google OAuth consent screen set to "In production" (personal use, under 100 users, click through the "unverified app" warning once). The first run (R17) confirms you can switch an API upload to public or scheduled |
| Instagram Reels | ⏸ Deferred | Its API publish step makes a Reel public at once, which would skip the review. Deferred until there is a way to review first; you can post the YouTube file by hand |
| TikTok | ⚠️ One tap per video | Unaudited apps can only post privately or send drafts to the inbox, and TikTok's review refuses personal apps, so the sandbox is the only route (not confirmed yet). The batch sends each new video as an inbox draft; you tap **Post** in the app (~10 s) when you publish its YouTube twin. At most 5 drafts pending per 24 h, so a batch sends at most 4. |

---

## 2. Architecture

The flow from 2026-12-29 (`.harness/handoffs/p3i-review-flow-plan.md`; until p3i-batch is built, Workflow A still opens a scripts pull request and Workflow B is disabled).

```mermaid
flowchart TD
    subgraph GH[GitHub · public repo]
        direction TB

        subgraph W1[Workflow A · Batch · Wed and Sat 06:00 UTC]
            SRC[sources/*.yaml on main<br/>minus sources already used<br/>on main or the ledger] --> GEN[Gemini writes up to 4 scripts]
            HOOK[(data/hook_stats.json)] --> GEN
            GEN --> FC1[Exact check in code<br/>numbers · dates · names]
            FC1 --> FC2[Meaning check by LLM]
            FC2 -->|a line still fails| OUT[Left out<br/>listed in the run summary]
            FC2 --> DIR[Director plans the board<br/>paint · key check · trace · critic]
            DIR --> KEEP[(ledger branch<br/>data/scripts/id.json)]
            KEEP --> PER[Per script, one at a time]
            PER --> TTS[Gemini TTS voice job<br/>the only job with the key]
            TTS --> RND[Keyless render<br/>align · tune · whiteboard · QA]
            RND --> CLM[(Claim on the ledger<br/>before upload)]
            CLM --> YT[YouTube upload<br/>PRIVATE]
            YT --> REC[(Record the video id)]
            REC --> TT[After all records: one TikTok job<br/>refresh, then every draft in turn<br/>if enabled]
        end

        subgraph W3[Workflow C · Daily analytics · 20:00 UTC]
            AN[YouTube Analytics API] --> HOOK
        end
    end

    YT --> YOU{{You · YouTube Studio on your phone<br/>watch → publish, schedule or delete}}
    TT --> YOU
    W1 -.->|red run| MAIL[GitHub failure email]
```

### ASCII version

```
┌──────────────────────────── GitHub (public repo) ─────────────────────────────┐
│                                                                               │
│  [A] WED + SAT 06:00 UTC, one run                                             │
│   unused sources ─► Gemini writes 4 scripts                                   │
│        ─► exact check ─► meaning check ─► (a line still fails: left out)      │
│        ─► director plans the board ─► scripts kept on the ledger branch       │
│        ─► per script: voice ─► render + QA ─► claim ─► YouTube PRIVATE        │
│                                              ─► record                        │
│        ─► after all records: TikTok drafts, one token refresh a run           │
│                                                                               │
│  [C] DAILY analytics ─► hook_stats.json ─► feeds the next batch               │
└───────────────────────────────────────────────────────────────────────────────┘
        YOU: watch in YouTube Studio ─► publish / schedule / delete
        A red run emails you (GitHub failure email)
```

---

## 3. Tech Stack ($0, cloud-only)

| Stage | Tool | Free limit / notes |
|---|---|---|
| Scheduling + compute | **GitHub Actions** (private repo) | Free plan includes $12/month of Actions, about 2,000 Linux minutes; a run is ~5–10 min of CPU (~30 runs/month ≈ 150–300 min). **Never add a payment method:** without one, jobs stop when the allowance runs out instead of billing, which keeps the project at $0. Linux runners only (Windows costs ~1.7x, macOS ~10x). The documented 60-day inactivity shutdown applies to public repos, and the pipeline commits the ledger every run anyway. **Don't use dummy-commit "keepalive" actions**: one popular one was disabled by GitHub for ToS violation. |
| Review | YouTube Studio (mobile app) | From 2026-12-29: every video arrives private; publishing or scheduling it is the approval. No dashboard to build. (Before: merging a scripts pull request) |
| Research | NotebookLM (optional manual weekly distil) + RSS/arXiv/news APIs | Consumer NotebookLM has no API, so it stays optional |
| Script | Gemini API free tier, structured JSON output | Free tier is tight (about 20 requests/day on the strongest free models, 500/day on Flash-Lite; check the AI Studio dashboard for current numbers). Strongest free model writes scripts; **Flash-Lite** runs the meaning check, one call per script. A batch of 4 makes at most 8 writer calls, 16 HTTP requests with retries, of the 20 a day. Free-tier prompts may be used by Google to improve its products, acceptable for public video content. Fallback: a second free provider (e.g. Groq or Cloudflare Workers AI text models) behind one interface |
| Fact-check | Python (exact) + LLM (meaning) | See §5 |
| Voice | **Kokoro** | Open model, runs on the runner's CPU; weights cached between runs. The only voice: edge-tts was dropped because it is unofficial and may be blocked from cloud IPs. Replaced by Gemini TTS `Iapetus` (owner, 2026-12-27) when p3i-voice-wire merges, on the same free Gemini key. TTS free limit (owner's dashboard, 2026-12-29): 3 requests a minute, 10,000 tokens a minute, 10 a day, reset at midnight Pacific. A batch voices at most 4 scripts, one request each plus at most one retry, at least 21 s apart: 8 of 10 at worst |
| Caption timing | **stable-ts `align()`** against the script text | CPU is fine for 30–90 s audio. The words come from the script; only the timings come from the audio. |
| AI images | **Cloudflare Workers AI** (`flux-1-schnell`) | 10,000 free neurons/day (resets 00:00 UTC), about 170 images/day at default 4 steps; 4–8 per video is plenty. Only "story" and "map" scripts get paintings; a toon script (Phase 3g) gets one line-art sprite per cast member instead. Workflow A's `paint` job makes them and commits them to `queue/images/` in the scripts PR, so the owner sees every painting before merging; the render job calls no API. The model has no aspect-ratio setting, so the square painting is centre-cropped to 9:16 (F1, owner gate G2, 2026-11-28), then moved with Ken Burns and zoom transitions |
| Charts / diagrams | libass drawings in `scenes.ass`, burned in by FFmpeg | "chart" and "steps" scripts are diagram videos built from the script's own numbers, with no Flux call (owner, 2026-12-01; look D3 at gate G6). No drawing package, so no new dependency (p3-plan D3) |
| Render | FFmpeg (CPU, libx264) | A 60 s 1080×1920 video renders in a few minutes on a runner |
| Publish | YouTube Data API v3, Instagram Graph API (Facebook Login for Business, resumable upload), TikTok Content Posting API (inbox) | YouTube uploads use their own quota bucket: 1 unit each, 100 uploads/day by default; the batch uploads as private (from 2026-12-29). Instagram (deferred, its publish is public at once): 100 API posts per 24 h, 300 MB and 3 s to 15 min per Reel. TikTok: 5 pending drafts per 24 h |
| Analytics | YouTube Analytics API | `engagedViews`, `averageViewPercentage`, `averageViewDuration` and retention (`audienceWatchRatio` by `elapsedVideoTimeRatio`), filtered to `creatorContentType=SHORTS`. There is no "viewed vs swiped away" metric in the API (Studio only). Data lags 48–72 h |
| Token refresh | Scheduled GitHub Actions workflow | Instagram long-lived tokens last 60 days; a weekly workflow refreshes the token and writes it back to GitHub Secrets using a fine-grained personal access token limited to this repo's secrets |
| Alerts | Telegram bot / Discord webhook / GitHub email on failure | Free |
| Secrets | GitHub Actions encrypted secrets | OAuth refresh tokens, API keys |

**Removed since v2:** local GPU/SDXL, local Ollama, Windows Task Scheduler and the Raspberry Pi. (Oracle Cloud Always Free was also considered and rejected: its Arm allowance was halved in June 2026, and GitHub Actions is simpler.)

---

## 4. Content Strategy

### Corrected economics

| Platform | Realistic RPM (per 1,000 views) |
|---|---|
| YouTube Shorts (global avg) | ~$0.03–0.07 |
| YouTube Shorts (finance/tech, US) | ~$0.10–0.35 |
| TikTok Creator Rewards (>1 min, eligibility rules) | ~$0.40–1.00 |

Ad revenue alone won't pay much. Plan for **affiliate links, sponsorships, and Shorts as a funnel into long-form videos**. The funnel (owner, 2026-12-05): daily shorts on TikTok and YouTube Shorts build the audience, and YouTube gets standalone long videos of 10 minutes or more, one story per video, written and animated as a deep dive, not stitched from shorts. Long videos are what count toward YouTube's watch-hour bar for monetisation; Shorts views do not.

### Chosen niche: Solved Internet & Everyday Mysteries

Evergreen, and every "solved" claim can be checked against a source, which suits the fact-check layer. Content rules:
- Only mysteries with a documented, sourced resolution. Never present speculation as the answer; skip cases where the solution is disputed.
- Name only public figures and organisations. No private individuals, no unproven accusations.
- No graphic violence, gore or detailed crime; skip cases centred on a death or victim.
- The "solved" source goes in `source_fact_ids` like any other fact, so the exact and meaning checks cover the resolution too.

### Niche risk

- **Finance / health / legal:** YouTube's inauthentic-content enforcement targets mass-produced AI "expert" content here. If you choose one: no advice, stricter fact-checking, and read every script.
- **Lower risk:** tech/AI explainers, business case studies, science/engineering explainers.
- **Batching caveat:** videos wait as private on YouTube for days or weeks before you publish them, so pick **evergreen** topics. Breaking news goes stale.

### Duration targets

Every video, on every platform, runs over a minute (owner rule, 2026-11-16). The writer's aim is about 80 s at most (owner, 2026-12-12: 23 words a scene); the writer delivers about 80% of the scene budget, so its scripts land near 65 to 70 s. QA accepts 62 to 90 s.

| Format | Length | Words (~132 wpm at 0.75x voice speed, pauses included) | Structure |
|---|---|---|---|
| 65 s (default, all platforms) | Writer aim at most ~80 s (owner, 2026-12-12); accepted 62–90 s | Writer aim ~177 (about 80 s); 137–198 as a size cap (the length is judged by predicted seconds) | 2–3 s hook → escalating facts → **mandatory** "curiosity reset" at ~25–30 s → loop ending |

### Tone (owner decision, 2026-11-16)

Slow, dark and mysterious, to build suspense. Slower speech means fewer words, not a longer video. Rules for the script generator:
- Build suspense by withholding the answer. The hook poses the mystery inside the first 2–3 s and does not give the solution away.
- The hook is at most 8 spoken words (`HOOK_MAX_WORDS`), with the strange part in the first 4. It never opens on a date or a place, names one concrete thing a viewer can picture and what is wrong about it, uses no mood adjective, pulls one lever (a contradiction, a direct question, "you" or one specific number) and states the claim flatly, with no hedge such as "supposedly" or "allegedly". A longer hook is flagged in the approval PR.
- The loop line stops mid-sentence and the hook's first words finish it, so the replay runs on as one sentence ("Yet it all began when people believed that" + "A horse could do your math homework."). The writer rejects a loop line that ends a sentence. Scene 1 does not repeat the hook's key noun and verb. These two rules apply to new scripts only.
- Short sentences, with a deliberate beat (a full stop) before each reveal. The narration is voiced in one Kokoro call; a pause of `SPEECH_SENTENCE_PAUSE_S` is spliced after each sentence (`SPEECH_QUESTION_PAUSE_S` after `?` or `!`), cut back where Kokoro's own gap plus the pause would pass `GAP_CAP_S` (1.2 s). Commas get no inserted pause. No ellipses (owner, 2026-12-27: they sound like slow motion); validation refuses them from p3i-voice-writer. With the Gemini voice (p3i-voice) the pauses come from the TTS: a thinking pause of about 1.2 s after the hook, after each question and before the reveal the writer marks, never over `GAP_CAP_S`.
- Factual and advertiser-friendly: eerie, never graphic or sensational, no exaggeration and no claim the sources do not support.
- The voice (deep male `am_liam`, owner gate G1b 2026-12-01) speaks at 0.75x speed (`VOICE_SPEED`), about 132 wpm with the pauses (measured), so a 65 s script is about 143 words and the writer's aim of about 177 words is about 80 s.
- Kokoro paces by syllables, not words, and runs sentences together on its own, so the voice adds a short silence after each sentence (0.25 s) and a longer one after a question or exclamation (0.45 s; owner, 2026-12-07). A script is accepted only if its predicted length, syllables at about 250 a minute plus those pauses, lies inside 62–90 s. The word range is a size cap on top: short-word scripts need more words, long-word ones fewer. These numbers are Kokoro's; p3i-voice-measure re-measures them on Iapetus at 1.25x and p3i-voice-contracts re-sets them.

---

## 5. Fact-Check Design (never blocks the run)

Two layers, each with a clear job:

1. **Exact layer (Python):** pull out every number, currency amount, percentage, date and proper noun from each narration line. Convert them to one standard form (`$45M` = `45 million dollars` = `45000000`; `2024` = `twenty twenty-four`). Each one must appear in the linked source facts. **No tolerance here**; this is where hallucinations happen.
2. **Meaning layer (LLM):** "Does the source reasonably support this statement? Ignore rewording. Answer SUPPORTED / UNSUPPORTED / PARTIAL with a one-line reason."

**Outcome:**
- All green → the script goes on to the director and becomes a video.
- Any red or partial → regenerate that **line** once. If it still fails, the script is **left out**: no video is made, the reason goes in the run summary, and its source counts as used. (Until 2026-12-29 the script was kept with a ⚠️ flag in the scripts pull request for you to decide; with no script review a flag would have no reader, so it fails closed. Style flags, such as a long hook, do not leave a script out.)
- The run never halts on a fact-check failure.

---

## 6. Avoiding YouTube's "Inauthentic Content" Policy

The channel's look (whiteboard style B9, owner, 2026-12-26) is defined in `docs/DESIGN.md`; Phase 3i builds it. It gives up the variety of several templates (point 1, and "Template variety" in section 10), so from then on videos differ by scenery, objects, actions, camera path and story, with points 2 to 7 unchanged. Whether that is enough variety for this policy is the owner's call at gate G3.

1. **4–6 visual templates** chosen by content type (data → chart and process → steps as libass diagram videos; place → map and story → Flux paintings with motion layers and art overlays). Stock b-roll is retired (owner, 2026-12-05).
2. **Custom data visuals** built from the script's own numbers.
3. **Rotating hook styles**, picked using `hook_stats.json`.
4. **Distinctive voice** (Kokoro voice and speed chosen per series).
5. **Human review of every video** before it is public: the batch uploads private, and you publish (from 2026-12-29; before, approval of every script by pull request).
6. **Cadence:** one video a day, 7 a week (owner decision 2026-12-04), scheduled by you in YouTube Studio from the private videos of two batches of 4.
7. Set YouTube's **altered/synthetic content** disclosure when AI imagery looks realistic.

---

## 7. Workflows

### Workflow A: batch, scripts to private videos (Wednesday and Saturday, 06:00 UTC)
1. Ingest: new RSS/API items + any `sources/*.md` you added.
2. Choose unused sources: a source is used once any of its fact ids appears in a script under `queue/` on `main` (decision D3) or under `data/scripts/` on the `ledger` branch (from p3i-batch), steering away from recently covered topics.
3. Gemini (JSON mode) generates **N scripts** in the 65 s format of section 4 (N = `SCRIPTS_PER_BATCH`, 4 per run; two runs a week give at most 8 videos against 7 published, so spare private videos build up slowly; 4 is the most that fits the free limits: the writer's 20 requests a day and the TTS limit of 10 a day; `publish_after` is no longer read once p3i-batch removes `pick.py`):
   ```json
   {
     "id": "2026-11-16-ai-chip-war",
     "topic": "...",
     "template": "chart | map | steps | story",
     "hook": "...",
     "scenes": [
       {"narration": "...", "on_screen_text": "...",
        "visual": {"type": "chart", "data": {}}, "source_fact_ids": [12, 14]}
     ],
     "loop_line": "...",
     "title": "...", "description": "...", "tags": ["..."],
     "platforms": ["youtube", "instagram", "tiktok"],
     "publish_after": "2026-11-17"
   }
   ```
4. Run the two-layer fact-check (§5). A script with a line that still fails is left out.
5. The director plans each script's whiteboard board; objects are painted, key-checked and traced, and the critic judges frames (Phase 3i, p3i-workflow).
6. Keep: every validated script is committed to `data/scripts/<id>.json` on the bot-only `ledger` branch, so its source counts as used. Its paintings travel to its render as a run artifact (they reached `main` in the scripts pull request before). Scripts never reach `main`: the `main` ruleset needs a pull request with a passing check, and a bot's pull request waits for a person (PRD section 7). Until p3i-batch, a run still opens a scripts pull request instead.
7. Then, per script and one at a time (from p3i-batch):
   1. Voice: a `voice` job, the only one with `GEMINI_API_KEY`, voices the script with Gemini TTS, at least 21 s after any earlier TTS request, and hands `voice.wav` on. A voice failure fails that script's video, never with a silent file.
   2. Render, keyless: `stable-ts` aligns the **known script text** to the audio, the signature tune is mixed under the voice, the whiteboard is drawn as one take from the plan in `visuals/board/`, with one plain grey caption line (`docs/DESIGN.md`), FFmpeg renders `final.mp4`.
   3. **QA gate:** duration in range, no silence over 1.5 s on the voice, every script word aligned once, in order, inside the audio, loudness and file size in range. A fail stops that script's video.
   4. Claim: the claim is committed to the ledger before the upload and names the run and attempt.
   5. Upload: **YouTube, private**, with title, description (credit line and hashtags) and tags from the script, the synthetic-media flag set.
   6. Record: the video id completes the ledger record. An upload that sent nothing releases the claim; an unknown outcome keeps it and the run goes red.
8. TikTok (when enabled), after every YouTube record of the run: one claim job, one job that refreshes the token and sends each draft in turn, one record job. At the pending cap (`spam_risk_too_many_pending_share`) the run's remaining drafts are skipped; you download those from YouTube Studio if you want them on TikTok.
9. Each script's `final.mp4` is an Actions artifact, named per script and kept a few days, so "Re-run failed jobs" can resume a script whose voice, render or QA failed; nothing else stores videos. The run summary lists each video made and each script left out with its reason.

**Never uploaded twice.** A batch only uploads scripts it wrote in that run, with ids no earlier script on `main` or the ledger has. Each upload is claimed on the ledger first, bound to the run id and attempt, so a re-run cannot upload again; a record with a video id is never changed. Nothing reads `queue/approved/` for publishing any more, so the hand-posted scripts and `sample-65s` cannot go out. Runs never overlap.

### You: review (twice a week, about 10 minutes)
- Open YouTube Studio on your phone, Content, filter Private. Watch each new video.
- Keep it: publish it, or schedule it for a free day (one a day keeps the cadence). Then post its TikTok draft from the inbox, adding the caption and hashtags from the YouTube description.
- Scrap it: delete it in Studio, and delete its TikTok draft.
- The private videos you have not scheduled yet are your spare days.

### Workflow B: daily render and publish (retired 2026-12-29)
Replaced by step 7 of Workflow A. `daily_publish.yml` stays disabled until p3i-batch deletes it, and `pick.py` with its due dates goes with it. What carries over: the ledger branch, the claim before upload with its run binding, the YouTube upload module and its guards, and the record.

### Workflow C — Daily analytics
- Pull engaged views, average percentage viewed and retention for Shorts at 3 and 7 days old (data lags 48–72 h, so day 1 is empty) → update `data/hook_stats.json` → used by the next batch.

---

## 8. Vacation Mode

Before leaving, schedule the spare private videos in YouTube Studio for the days you are away. The batch keeps running and uploading private videos; they wait for your return. TikTok drafts wait in the inbox, and at 5 pending TikTok refuses more (those videos get no draft). A larger batch by hand is not possible: the TTS free limit is 10 requests a day.

---

## 9. Repo Structure

```
shorts-pipeline/                  # private GitHub repo
├── .github/workflows/
│   ├── weekly_scripts.yml        # A: the batch, scripts to private videos (from p3i-batch)
│   ├── daily_publish.yml         # B: retired 2026-12-29, disabled until p3i-batch deletes it
│   ├── daily_analytics.yml       # C
│   ├── render.yml                # one script by hand (gates G2, G3)
│   └── refresh_ig_token.yml      # weekly Instagram token refresh (deferred)
├── pipeline/
│   ├── schema.py, constants.py   # locked contracts: data shapes and every number
│   ├── render_one.py             # one script JSON → final.mp4
│   ├── ingest/                   # rss.py, apis.py
│   ├── script/                   # generate.py, prompts/
│   ├── factcheck/                # exact.py, semantic.py, normalise.py
│   ├── voice/                    # kokoro.py, align.py (stable-ts)
│   ├── visuals/                  # router.py, diagram.py, overlays.py, flux_cf.py
│   ├── render/                   # captions_ass.py, compose.py, qa.py
│   ├── publish/                  # youtube.py, tiktok_inbox.py (pick.py goes with p3i-batch)
│   ├── analytics/                # youtube_analytics.py
│   └── alerts.py
├── queue/{pending,approved,published}/
├── data/hook_stats.json
├── sources/                      # optional hand-curated fact files
├── assets/{fonts,sfx,music}/     # royalty-free only, licence log included
└── requirements.txt
```

---

## 10. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| YouTube changes its upload rules again | Videos upload private and you switch them, so a forced-private rule changes nothing. R17 confirms an API upload can be switched to public or scheduled in Studio |
| Gemini free quota too small | Flash-Lite for the meaning check, batches of 4 (8 of the writer's 20 calls, 8 of the 10 TTS requests at worst), fallback provider; never a paid tier |
| Instagram token lapses | Weekly scheduled refresh well inside the 60 days; alert on failure (a lapsed token needs a human login) |
| TikTok private/draft-only | Accept one tap per video; at most 4 drafts a batch against the 5-pending cap; a refused draft is skipped |
| Free tier cut (Gemini, Cloudflare) | Provider interfaces with fallbacks; alerts on repeated failure |
| Kokoro breaks (only voice) | Pinned package and cached weights; a failure stops the run and alerts |
| Gemini TTS fails or its free daily limit runs out (voice from p3i-voice-wire) | One request a video plus one retry, 21 s apart; that video fails and the run goes red; the others of the batch go on. The key stays in the voice job only |
| GitHub Actions minutes / delays | $12/month allowance, no payment method so it can never bill; Linux only; cache dependencies and models. Scheduled workflows can start late, so nothing is time-critical |
| OAuth refresh token revoked/expired | Stored in GitHub Secrets; alert on auth failure. Publish your Google OAuth consent screen to "production": tokens in "testing" mode expire after 7 days |
| Hallucinated facts | Exact layer for numbers/names + meaning layer; a script with a line that still fails is left out (no script review since 2026-12-29); your source review; your watch before publishing |
| Stale content | Evergreen niche; private videos wait for you to schedule them |
| Silent failures | A failed batch run emails you; "sources exhausted" fails the run red |
| Copyright | Licensed sources only (YouTube Audio Library); Flux paintings covered by one standing paragraph in `assets/LICENSES.md` (owner, 2026-12-03); per-video asset log |
| Demonetisation | Template variety, custom visuals, your review of every video, moderate cadence |

---

## 11. Rollout

| Phase | Goal | Done when |
|---|---|---|
| 0 · Admin (week 1) | Create the Google Cloud project (OAuth consent screen "In production"), IG Business account linked to a Facebook Page + Meta app with Facebook Login for Business, TikTok dev app with `video.upload` scope requested, Cloudflare account. No payment method anywhere | All keys stored in GitHub Secrets; TikTok scope approved |
| 1 · Core render | Hand-written script JSON → voice → aligned .ass captions → FFmpeg MP4, **inside GitHub Actions** | A good 65 s video produced as a workflow artifact |
| 2 · Scripts + fact-check | Workflow A opens a real PR with flagged scripts | A PR with up to 4 scripts (from p3i-batch there is no PR: scripts go straight to private videos), any left out flagged with the reason; flags readable on mobile |
| 3 · Visual templates | Diagram (chart, steps) + Flux painting (story, map) templates; stock b-roll retired (owner, 2026-12-05) | Two videos on similar topics look clearly different. Evidence (owner, 2026-12-05): the M1 renders of sample-65s (run 47336044746) and paint-demo (run 47336099195) and the M1b render of diagram-demo (run 47346241028) |
| 3i · Whiteboard look | Old looks removed first, `weekly-scripts` writing and checking scripts only; then one look for every video, drawn by code from the director's plan (`docs/DESIGN.md`) | A second, different script renders well with no hand edits (gate G3) |
| 4 · Publishing | The batch uploads every video to YouTube as private and sends TikTok inbox drafts; you publish in Studio (2026-12-29). Instagram deferred: its publish is public at once | Full loop runs with your PC off, up to private videos waiting for your review |
| 5 · Analytics loop | Workflow C feeds hook stats | Hook choice shifts based on data |
| 6 · Scale | Raise cadence; standalone long-form YouTube videos (10 min or more, one story each, not compilations) fed by the shorts audience | Retention holds at the higher cadence; a long video renders and publishes at $0 |

---

## 12. Success Metrics (first 60 days)

- Pipeline: ≥ 90% of written scripts become private videos without intervention
- Average view duration on 65 s videos: **target to be set by the owner after the first 30 days of data**
- Zero factual corrections needed after publishing
- Weekly human time ≤ 20 min (watching and scheduling, TikTok taps included)
- At least one template + hook combination clearly outperforming the others
