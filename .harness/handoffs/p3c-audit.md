# Handoff: p3c-audit

## Goal
Read-only audit of the Cloudflare Workers AI free plan, the FLUX.1 [schnell] licence and hosted-model terms, YouTube's synthetic content disclosure and inauthentic content policy, and the provenance log for committed paintings (task `.harness/tasks/phase3c/17_audit.yaml`).

## Status
done, pending owner approval of this report. Run 2026-12-03 by an Opus session with web access, following `.claude/agents/auditor.md`, read-only. The orchestrator saved the report here.

## What changed
No code or doc changes. This report only.

## Decisions made
None by the Auditor. Owner decisions are listed under Next step.

## Findings

### 1. Cloudflare Workers AI free plan
- PASS, daily allowance and limit behaviour. "10,000 Neurons per day at no charge"; "All limits reset daily at 00:00 UTC"; past the free allowance "further operations will fail with an error", and the free-plan price cell reads "N/A - Upgrade to Workers Paid". The limit is a hard stop, not a bill. Flux costs 4.80 neurons per 512x512 tile and 9.60 per step, which matches `pipeline/constants.py:137-140` (57.6 neurons per image, about 173 a day) and `FLUX_MAX_IMAGES_PER_BATCH = 56` (`:158`). Source: https://developers.cloudflare.com/workers-ai/platform/pricing/ (read 2026-12-03).
- PASS, model still free. The 2026-07-28 changelog moved some models to Workers Paid only (403, error 5035); flux-1-schnell is not among them, and the 2026-12-01 spike used it on the free plan. Source: https://developers.cloudflare.com/changelog/post/2026-07-28-models-require-workers-paid/ (read 2026-12-03).
- LOW. If Flux later moves to Workers Paid only, a 403/5035 does not match `_QUOTA` (`pipeline/visuals/flux_cf.py:116-117`); each scene fails fast (`:118-119`) and becomes a "painting failed" flag (`pipeline/visuals/paint.py:48-49`), so the batch falls back to flat sets. Up to 56 wasted calls, fails soft. No change needed.
- NOT CONFIRMED, "no payment method needed". No fetched official page states it (product page, plans.md, pricing page, read 2026-12-03). The $0 guarantee does not depend on it, since free-plan overage errors instead of billing. Owner check: confirm the Cloudflare account has no payment method and is on Workers Free.
- PASS, terms on output. Developer Platform Service-Specific Terms (updated 2026-09-28): the customer retains rights in Inputs and Outputs and is solely responsible for them; third-party models may carry the provider's own terms, and a suspected breach may lead to suspension. No commercial-use restriction or disclosure duty. Sources: https://www.cloudflare.com/service-specific-terms-developer-platform/ and https://developers.cloudflare.com/workers-ai/platform/privacy/ (both read 2026-12-03). Outputs are Customer Content and are not used for training.

### 2. FLUX.1 [schnell]
- PASS, weights licence: apache-2.0, usable for commercial purposes. Source: https://huggingface.co/black-forest-labs/FLUX.1-schnell (read 2026-12-03).
- PASS with conditions to keep, hosted-model terms. Cloudflare links https://bfl.ai/legal/terms-of-service (revised 2026-08-01, read 2026-12-03); treat it as binding. BFL claims no ownership of output. Restrictions that matter: no real identifiable individuals (1.2(c); the prefix asks for distant silhouettes only, `constants.py:152-154`); no misleading output and output must not be presented as entirely human-made (1.3(m)); no removing AI labels (1.3(p)). Met today because `containsSyntheticMedia` is True. Keep it True and never describe the art as hand-made.
- LOW, copyright. Pure AI output may not be protected by copyright in some places (including the US). Others could reuse the paintings; nothing stops this project from using them.

### 3. YouTube
- PASS, disclosure (PLAN.md section 6 item 7). Disclosure is required for realistic scenes that did not occur, not for non-realistic AI content. Set anyway: `YOUTUBE_SYNTHETIC_MEDIA = True` (`constants.py:301`) sent as `containsSyntheticMedia` on every insert (`pipeline/publish/youtube.py:78`, `:168`). Disclosure alone does not limit reach or monetisation. Source: https://support.google.com/youtube/answer/14328491 (read 2026-12-03). Low note: the comment at `constants.py:301` names only the voice; the credit line (`:307-308`) could add "Visuals generated with AI" (optional, helps BFL 1.3(m)).
- MEDIUM, owner accepts (not a code defect), inauthentic content monetisation. The policy (latest notice 2025-07-15) excludes image slideshows and templated storylines with little narrative value, and AI content from generic templates; AI backgrounds that serve the creator's own vision are allowed. Source: https://support.google.com/youtube/answer/1311392 (read 2026-12-03). One fixed style prefix and Ken Burns stills on every video, with fewer visual templates than PLAN.md section 6 item 1 planned (`.harness/handoffs/p3c-plan.md:203`), look more templated. In favour: per-video fact-checked narration, programmatic diagram scenes, human approval of every script and image, moderate cadence.

### 4. Provenance of committed paintings
- PASS, current files. `assets/LICENSES.md:17-34` covers all 12 tracked files in `queue/images/` with model, run id, date, sha256 and prompt source.
- LOW, doc edit owed. `assets/LICENSES.md:19` still says the output licence terms are "for the p3c-audit task to confirm"; replace with the confirmation and the URLs above.
- MEDIUM, not blocking, future weekly paintings get no record. The weekly workflow commits new `queue/images/<id>/<n>.jpg` (`.github/workflows/weekly_scripts.yml:269-299`, `:328`) with no LICENSES.md row; the paint report records only flags (`paint.py:78-79`). LICENSES.md's rule covers only `assets/` (`assets/LICENSES.md:3`), so nothing is broken.

## Tried and abandoned
none

## Known risks
The inauthentic content policy risk above (medium). Cloudflare's "no payment method" claim is unverified from official pages.

## Next step
Owner:
1. Confirm the Cloudflare account has no payment method and is on Workers Free.
2. Accept or reject the inauthentic content risk; if accepted, keep 3 to 4 videos a week until monetisation is approved.
3. Pick how future paintings are recorded: (a) one standing paragraph in LICENSES.md saying every file under `queue/images/` comes from the `paint` job with the model and terms above, the approval PR and commit being the record (simplest), or (b) the PR body names the model and run id.
4. Approve this report.

## Docs
- `assets/LICENSES.md:19`: replace "for the p3c-audit task to confirm" with the confirmed terms and URLs (plus option (a) if chosen).
- `pipeline/constants.py:301` comment: optionally name AI imagery as a second reason (contracts-owned file).

## Evidence
Official pages fetched 2026-12-03 (URLs above); repo files read at main 5d6e019; `git ls-files queue/images` returns 12 files.
