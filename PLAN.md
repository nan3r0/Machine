# $0 Automated Faceless Short-Form Video Pipeline — v3 (Cloud-Only)

> **Changes since v2**
> - **Runs entirely in the cloud.** No local PC, GPU or Raspberry Pi. Videos are made and published with your computer off.
> - **Scripts are approved in batches through a GitHub pull request** on your phone, instead of approving every video in a chat bot.
> - **Fact-check never stops the run.** Numbers, dates and names are checked exactly in code; the wording is checked for meaning by an LLM. Anything uncertain gets flagged in the PR instead.
> - **Captions use forced alignment** against the script text, not plain transcription.
> - **TikTok's 5-pending-drafts limit** is handled by sending one draft a day.
> - **Vacation mode:** approve weeks of scripts in advance; YouTube and Instagram publish on their own.
> - **Platform facts re-checked against official docs** (2026-11-15): no YouTube audit needed, uploads have their own quota, Gemini free tier is tight, Instagram uses direct upload, analytics has no swipe-away metric. Everything stays $0: free tiers only and no payment method on any account.
> - **Kokoro is the only voice** (2026-11-15). edge-tts was dropped: it is an unofficial endpoint and may be blocked from cloud IPs.
> - **Voice change (owner, 2026-12-27, not built yet):** future videos use the Gemini TTS voice `Iapetus`, sped up 1.25x, with thinking pauses of about 1.2 s after the hook, after questions and before reveals. It replaces Kokoro once the voice task lands; until then the pipeline still voices with Kokoro, and videos made by hand already use the new voice. Planned 2026-12-28 (`.harness/handoffs/p3i-voice-plan.md`, tasks p3i-voice-measure to p3i-retire-kokoro, PRD R26): the writer marks the reveal, a `voice` job holds the Gemini key and voices the script, the keyless render checks the spoken words by transcription, and a voice error fails the run with no fallback. Both land before gate G2; Kokoro is removed after it.
> - **Signature tune (owner, 2026-12-27, not wired in yet):** every video carries the channel's own music under the voice: pizzicato strings and a light marimba, a build-up after the last question, and a music cut with a vibraphone chord on the one main reveal. `assets/music/signature.py` makes it from the narration's word timings. The writer is to mark the reveal (one a video); task p3i-music moves the tune into the pipeline and mixes it under the voice before compose.

---

## 1. Executive Summary

A free pipeline that **researches, scripts, voices, renders and publishes** short-form videos (YouTube Shorts, Instagram Reels, TikTok). Everything runs on **GitHub Actions** (scheduling and compute), **free cloud APIs** (Gemini for scripts, Cloudflare Workers AI for images) and **open-source CPU tools** (Kokoro, stable-ts, FFmpeg).

**Human input:** about 15 minutes a week to review and merge a pull request of scripts on the GitHub mobile app. Before a vacation, merge 2–4 weeks of scripts at once.

**How automatic each platform is (at $0):**

| Platform | Fully automatic? | Requirement |
|---|---|---|
| YouTube Shorts | ✅ Yes | No audit needed: since 2 Nov 2026, uploads from unverified API projects are no longer locked to private. Google OAuth consent screen set to "In production" (personal use, under 100 users, click through the "unverified app" warning once). Confirm with one test upload in Phase 4 |
| Instagram Reels | ✅ Yes | Instagram Business/Creator account linked to a Facebook Page, app using **Facebook Login for Business**, so videos upload directly (resumable upload) with no public hosting |
| TikTok | ⚠️ One tap per video | Unaudited apps can only post privately or send drafts to the inbox. Inbox upload needs the `video.upload` scope approved (not the full audit). The pipeline sends one draft a day; you tap **Post** in the app (~10 s), at most 5 drafts pending per 24 h. On vacation, tap from your phone or let TikTok pause. |

---

## 2. Architecture

```mermaid
flowchart TD
    subgraph GH[GitHub · private repo]
        direction TB

        subgraph W1[Workflow A · Script batch · Wed and Sat 06:00 UTC]
            ING[Ingest sources<br/>sources/*.md + RSS / arXiv / news APIs] --> LED[(queue/ scripts<br/>used-fact ledger)]
            LED --> GEN[Gemini API · JSON mode<br/>generate N scripts]
            HOOK[(data/hook_stats.json)] --> GEN
            GEN --> FC1[Exact check in code<br/>numbers · dates · names]
            FC1 --> FC2[Meaning check by LLM<br/>does the source support this?]
            FC2 --> PR[Open pull request<br/>queue/approved/*.json<br/>⚠️ flags in PR description]
        end

        PR --> YOU{{You · GitHub mobile app<br/>edit lines → Merge}}
        YOU --> Q[(queue/approved/*.json)]

        subgraph W2[Workflow B · Daily render + publish · 14:00 UTC]
            direction TB
            PICK[Pick next approved script] --> TTS[Kokoro TTS on CPU]
            TTS --> ALN[stable-ts forced alignment<br/>against the script text]
            PICK --> VIS[Visual template router]
            VIS --> V1[Diagrams · libass<br/>chart and steps scripts]
            VIS --> V2[Committed paintings · queue/images<br/>story and map scripts, toon cast sprites]
            ALN --> ASS[.ass word-by-word captions]
            V1 & V2 --> FF[FFmpeg render<br/>1080×1920 · 30fps · −14 LUFS]
            ASS --> FF
            FF --> QA{Automated QA<br/>duration · silence · sync · size}
            QA -->|pass| PUB
            QA -->|fail| SKIP[Skip → alert → try next script]
        end

        Q --> PICK

        subgraph PUB[Publish]
            YT[YouTube Data API<br/>public or publishAt]
            IG[Instagram Graph API<br/>Reels · resumable upload]
            TT[TikTok inbox draft<br/>max 1/day · handles 5-pending cap]
        end

        PUB --> DONE[Commit: move to queue/published/]

        subgraph W3[Workflow C · Daily analytics · 20:00 UTC]
            AN[YouTube Analytics API<br/>engaged views · retention · avg % viewed] --> HOOK
        end
    end

    ALERT[Alerts: Telegram / Discord / email<br/>failures · queue running low · TikTok cap] -.-> YOU
    W2 -.-> ALERT
    W1 -.-> ALERT
```

### ASCII version

```
┌──────────────────────────── GitHub (private repo) ────────────────────────────┐
│                                                                               │
│  [A] WED + SAT 06:00                                                          │
│   sources/ + RSS/APIs ─► fact ledger ─► Gemini writes 4 scripts               │
│        ─► exact check (numbers/dates/names) ─► meaning check (LLM)            │
│        ─► opens Pull Request  (⚠️ flags listed in the PR)                     │
│                                   │                                           │
│                    YOU: review/edit on GitHub app ─► MERGE                    │
│                                   │                                           │
│                                   ▼                                           │
│                         queue/approved/*.json                                 │
│                                   │                                           │
│  [B] DAILY                        ▼                                           │
│   next script ─► Kokoro TTS ─► stable-ts align ─► .ass captions ──────┐       │
│              └─► visuals: diagrams / paintings ───────────────────────┤       │
│                                                                       ▼       │
│                                              FFmpeg render ─► QA gate         │
│                                                                   │           │
│                           ┌───────────────────┬───────────────────┤           │
│                           ▼                   ▼                   ▼           │
│                       YouTube            Instagram          TikTok draft      │
│                       (auto)              (auto)           (tap to post)      │
│                                                                   │           │
│                         commit ledger + move to queue/published/  │           │
│                                                                               │
│  [C] DAILY analytics ─► hook_stats.json ─► feeds next week's scripts          │
└───────────────────────────────────────────────────────────────────────────────┘
        Alerts (Telegram/Discord/email) on failures, low queue, TikTok cap
```

---

## 3. Tech Stack ($0, cloud-only)

| Stage | Tool | Free limit / notes |
|---|---|---|
| Scheduling + compute | **GitHub Actions** (private repo) | Free plan includes $12/month of Actions, about 2,000 Linux minutes; a run is ~5–10 min of CPU (~30 runs/month ≈ 150–300 min). **Never add a payment method:** without one, jobs stop when the allowance runs out instead of billing, which keeps the project at $0. Linux runners only (Windows costs ~1.7x, macOS ~10x). The documented 60-day inactivity shutdown applies to public repos, and the pipeline commits the ledger every run anyway. **Don't use dummy-commit "keepalive" actions**: one popular one was disabled by GitHub for ToS violation. |
| Approval | GitHub pull requests + mobile app | Merge = approve. No dashboard to build. |
| Research | NotebookLM (optional manual weekly distil) + RSS/arXiv/news APIs | Consumer NotebookLM has no API, so it stays optional |
| Script | Gemini API free tier, structured JSON output | Free tier is tight (about 20 requests/day on the strongest free models, 500/day on Flash-Lite; check the AI Studio dashboard for current numbers). Strongest free model writes scripts; **Flash-Lite** runs the meaning check, one call per script. Large batches (vacation mode) are spread over several days. Free-tier prompts may be used by Google to improve its products, acceptable for public video content. Fallback: a second free provider (e.g. Groq or Cloudflare Workers AI text models) behind one interface |
| Fact-check | Python (exact) + LLM (meaning) | See §5 |
| Voice | **Kokoro** | Open model, runs on the runner's CPU; weights cached between runs. The only voice: edge-tts was dropped because it is unofficial and may be blocked from cloud IPs. Replaced by Gemini TTS `Iapetus` (owner, 2026-12-27) when p3i-voice-wire merges, on the same free Gemini key |
| Caption timing | **stable-ts `align()`** against the script text | CPU is fine for 30–90 s audio. The words come from the script; only the timings come from the audio. |
| AI images | **Cloudflare Workers AI** (`flux-1-schnell`) | 10,000 free neurons/day (resets 00:00 UTC), about 170 images/day at default 4 steps; 4–8 per video is plenty. Only "story" and "map" scripts get paintings; a toon script (Phase 3g) gets one line-art sprite per cast member instead. Workflow A's `paint` job makes them and commits them to `queue/images/` in the scripts PR, so the owner sees every painting before merging; the render job calls no API. The model has no aspect-ratio setting, so the square painting is centre-cropped to 9:16 (F1, owner gate G2, 2026-11-28), then moved with Ken Burns and zoom transitions |
| Charts / diagrams | libass drawings in `scenes.ass`, burned in by FFmpeg | "chart" and "steps" scripts are diagram videos built from the script's own numbers, with no Flux call (owner, 2026-12-01; look D3 at gate G6). No drawing package, so no new dependency (p3-plan D3) |
| Render | FFmpeg (CPU, libx264) | A 60 s 1080×1920 video renders in a few minutes on a runner |
| Publish | YouTube Data API v3, Instagram Graph API (Facebook Login for Business, resumable upload), TikTok Content Posting API (inbox) | YouTube uploads use their own quota bucket: 1 unit each, 100 uploads/day by default. Instagram: 100 API posts per 24 h, 300 MB and 3 s to 15 min per Reel |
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
- **Batching caveat:** scripts are approved up to a week (or a month) ahead, so pick **evergreen** topics. Breaking news goes stale in the queue. If you want news, add a "fast lane" script that skips the batch and needs a same-day merge.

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
- All green → script goes into the PR normally.
- Any red or partial → regenerate that **line** once. If it still fails, keep the script but **flag the line with ⚠️ and the reason** in the PR description. You decide on merge.
- The run never halts on a fact-check failure.

---

## 6. Avoiding YouTube's "Inauthentic Content" Policy

The channel's look (whiteboard style B9, owner, 2026-12-26) is defined in `docs/DESIGN.md`; Phase 3i builds it. It gives up the variety of several templates (point 1, and "Template variety" in section 10), so from then on videos differ by scenery, objects, actions, camera path and story, with points 2 to 7 unchanged. Whether that is enough variety for this policy is the owner's call at gate G3.

1. **4–6 visual templates** chosen by content type (data → chart and process → steps as libass diagram videos; place → map and story → Flux paintings with motion layers and art overlays). Stock b-roll is retired (owner, 2026-12-05).
2. **Custom data visuals** built from the script's own numbers.
3. **Rotating hook styles**, picked using `hook_stats.json`.
4. **Distinctive voice** (Kokoro voice and speed chosen per series).
5. **Human approval of every script** (the PR history is your evidence of oversight).
6. **Cadence:** one video a day, 7 a week (owner decision 2026-12-04), fed by two Workflow A runs of 4 scripts.
7. Set YouTube's **altered/synthetic content** disclosure when AI imagery looks realistic.

---

## 7. Workflows

### Workflow A — Script batch (Wednesday and Saturday, 06:00 UTC)
1. Ingest: new RSS/API items + any `sources/*.md` you added.
2. Choose unused sources: a source is used once any of its fact ids appears in a script under `queue/` (decision D3), steering away from recently covered topics.
3. Gemini (JSON mode) generates **N scripts** in the 65 s format of section 4 (N = `SCRIPTS_PER_BATCH`, 4 per run; two runs a week give 8 scripts against 7 published, so the queue keeps a small buffer, and each run's scripts are due from 3 days later; two runs fit the writer's free limit of 20 requests a day where one run of 7 did not; up to 28 for "vacation mode" via a `workflow_dispatch` input, deferred by decision D8):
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
4. Run the two-layer fact-check (§5).
5. Commit to `queue/approved/` on a branch (merging the PR is the approval, decision D2) → **open a PR** with a readable summary: hook, full narration, sources, ⚠️ flags.

### You — Review (~15 min/week)
- Read the PR on the GitHub mobile app. Edit any line directly in the JSON, delete scripts you don't like, then **Merge**.
- A merge action moves the scripts to `queue/approved/`.

### Workflow B — Daily render + publish
1. Pick the oldest approved script whose `publish_after` ≤ today. If the queue is empty → alert ("queue empty") and exit cleanly.
2. Voice: Kokoro → `voice.wav`. A voice failure stops the run with an alert; it never continues with an empty or silent file. From p3i-voice-wire: a separate `voice` job, the only one with `GEMINI_API_KEY`, voices the script with Gemini TTS and hands `voice.wav` to the keyless render job, which checks the spoken words and mixes the signature tune under the voice.
3. Timing: `stable-ts` aligns the **known script text** to the audio → per-word timings.
4. Visuals: the template router plans the shots from the paintings already committed in `queue/images/<id>/` and draws the diagrams and overlays as libass events. No API is called at render time. Stock b-roll is retired (owner, 2026-12-05). All of this is being removed (owner, 2026-12-26): Phase 3i draws every script from its whiteboard plan in `visuals/board/` as one continuous take, also with no API call, and until that renderer merges no video can be rendered.
5. Captions: build `captions.ass` (word pop/highlight, safe zones away from the platform UI). The whiteboard look has one plain grey line instead (`docs/DESIGN.md`).
6. Render with FFmpeg: visuals + voice + SFX + captions → `final.mp4`.
7. **QA gate:** duration in range, no silence > 1.5 s, every script word aligned once, in order, with timings inside the audio, file size in range. Fail → skip, alert, try the next script.
8. Publish:
   - **YouTube:** upload public, or private with `publishAt` for a scheduled time.
   - **Instagram:** Reels container with `upload_type=resumable` → upload the bytes → poll until `FINISHED` → publish.
   - **TikTok:** inbox upload. Catch `spam_risk_too_many_pending_share` → alert "clear your TikTok drafts", keep the video file for the next day.
9. Commit: move the script to `queue/published/`, update the ledger, save platform video IDs.
10. Save `final.mp4` as an Actions artifact (short retention) for debugging; no permanent video storage needed.

### Workflow C — Daily analytics
- Pull engaged views, average percentage viewed and retention for Shorts at 3 and 7 days old (data lags 48–72 h, so day 1 is empty) → update `data/hook_stats.json` → used by the next batch.

---

## 8. Vacation Mode

1. Before leaving: trigger Workflow A manually with `count: 21` (3 weeks at 1/day) or a matching number for your cadence.
2. Review and merge in one sitting.
3. While away:
   - YouTube + Instagram publish automatically every day.
   - TikTok drafts arrive daily; tap **Post** from your phone, or let them expire (the 5-pending cap means the pipeline just keeps the backlog and alerts).
   - The queue-low alert fires when fewer than 3 approved scripts remain.

---

## 9. Repo Structure

```
shorts-pipeline/                  # private GitHub repo
├── .github/workflows/
│   ├── weekly_scripts.yml        # A — schedule + workflow_dispatch (count input deferred, D8)
│   ├── daily_publish.yml         # B
│   ├── daily_analytics.yml       # C
│   ├── on_merge_approve.yml      # moves pending → approved
│   └── refresh_ig_token.yml      # weekly Instagram token refresh
├── pipeline/
│   ├── schema.py, constants.py   # locked contracts: data shapes and every number
│   ├── render_one.py             # one script JSON → final.mp4
│   ├── ingest/                   # rss.py, apis.py
│   ├── script/                   # generate.py, prompts/
│   ├── factcheck/                # exact.py, semantic.py, normalise.py
│   ├── voice/                    # kokoro.py, align.py (stable-ts)
│   ├── visuals/                  # router.py, diagram.py, overlays.py, flux_cf.py
│   ├── render/                   # captions_ass.py, compose.py, qa.py
│   ├── publish/                  # youtube.py, instagram.py, tiktok_inbox.py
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
| YouTube changes its upload rules again | No longer locked private (since 2 Nov 2026). Phase 4 starts with one test upload; if it lands private, fall back to "private + manual flip" and apply for the audit |
| Gemini free quota too small | Flash-Lite for the meaning check, batches spread over days, fallback provider; never a paid tier |
| Instagram token lapses | Weekly scheduled refresh well inside the 60 days; alert on failure (a lapsed token needs a human login) |
| TikTok private/draft-only | Accept one tap per video; 1 draft/day; handle the pending-cap error |
| Free tier cut (Gemini, Cloudflare) | Provider interfaces with fallbacks; alerts on repeated failure |
| Kokoro breaks (only voice) | Pinned package and cached weights; a failure stops the run and alerts |
| Gemini TTS fails or its free daily limit runs out (voice from p3i-voice-wire) | One request a video plus one retry; the run fails red and that day publishes nothing. The key stays in the voice job only |
| GitHub Actions minutes / delays | $12/month allowance, no payment method so it can never bill; Linux only; cache dependencies and models. Scheduled workflows can start late, so nothing is time-critical |
| OAuth refresh token revoked/expired | Stored in GitHub Secrets; alert on auth failure. Publish your Google OAuth consent screen to "production": tokens in "testing" mode expire after 7 days |
| Hallucinated facts | Exact layer for numbers/names + meaning layer + your merge review |
| Stale queued content | Evergreen niche; `publish_after` dates; optional fast lane |
| Silent failures | Every workflow alerts on failure and on "queue empty"; weekly digest |
| Copyright | Licensed sources only (YouTube Audio Library); Flux paintings covered by one standing paragraph in `assets/LICENSES.md` (owner, 2026-12-03); per-video asset log |
| Demonetisation | Template variety, custom visuals, human approval, moderate cadence |

---

## 11. Rollout

| Phase | Goal | Done when |
|---|---|---|
| 0 · Admin (week 1) | Create the Google Cloud project (OAuth consent screen "In production"), IG Business account linked to a Facebook Page + Meta app with Facebook Login for Business, TikTok dev app with `video.upload` scope requested, Cloudflare account. No payment method anywhere | All keys stored in GitHub Secrets; TikTok scope approved |
| 1 · Core render | Hand-written script JSON → voice → aligned .ass captions → FFmpeg MP4, **inside GitHub Actions** | A good 65 s video produced as a workflow artifact |
| 2 · Scripts + fact-check | Workflow A opens a real PR with flagged scripts | A PR with up to 4 scripts, any left out flagged with the reason; flags readable on mobile |
| 3 · Visual templates | Diagram (chart, steps) + Flux painting (story, map) templates; stock b-roll retired (owner, 2026-12-05) | Two videos on similar topics look clearly different. Evidence (owner, 2026-12-05): the M1 renders of sample-65s (run 47336044746) and paint-demo (run 47336099195) and the M1b render of diagram-demo (run 47346241028) |
| 3i · Whiteboard look | Old looks removed first, `weekly-scripts` writing and checking scripts only; then one look for every video, drawn by code from the director's plan (`docs/DESIGN.md`) | A second, different script renders well with no hand edits (gate G3) |
| 4 · Publishing | Workflow B publishes to YouTube, IG, TikTok inbox; weekly Instagram token refresh | Full loop runs with your PC off |
| 5 · Analytics loop | Workflow C feeds hook stats | Hook choice shifts based on data |
| 6 · Scale | Raise cadence; standalone long-form YouTube videos (10 min or more, one story each, not compilations) fed by the shorts audience | Retention holds at the higher cadence; a long video renders and publishes at $0 |

---

## 12. Success Metrics (first 60 days)

- Pipeline: ≥ 90% of daily runs publish without intervention
- Average view duration on 65 s videos: **target to be set by the owner after the first 30 days of data**
- Zero factual corrections needed after publishing
- Weekly human time ≤ 20 min (excluding TikTok taps)
- At least one template + hook combination clearly outperforming the others
