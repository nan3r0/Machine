# Handoff: p3c-wave1b-plan (Architect)

## Goal
Close out wave 1 of Phase 3c and plan what the owner's answers on 2026-11-28 opened:
- G1: bm_lewis at VOICE_SPEED 0.9 (slow narration).
- G2, in part: K1 at 4x, F1 centre crop, T1 xfade zoomin, the Flux stills and FLUX_STYLE_PREFIX approved.
- Feedback 1: the ring looks pasted on. No ring and no box. Try large type set into the painting's own space, and a fog or darkness reveal for a percent. Test render first.
- Feedback 2: the video must not feel like a row of stills. Chained scenes: the prompts form one journey, the camera carries across each cut. A list story is the exception. Recurring settings, palette and silhouettes, never recurring characters (no seed).
- Feedback 3: the owner wants real animation (a diver swimming). Keep the $0 baseline (stills, Ken Burns, FFmpeg motion layers, chained scenes) as the path that always works, and spike free image-to-video services for 2 or 3 hero scenes a video.

## Status
done, on branch `plan/p3c-wave1b` (committed, not pushed). The two spikes are planned, not built.

## What changed
- `.harness/handoffs/p3c-plan.md`:
  - the look table (motion layer row, overlay without a ring);
  - render budget with the measured numbers, F1 decided;
  - a new "Chained scenes" section;
  - OVERLAY_KINDS ("counter", "timer", "percent"), an optional `motion` key pending G2b, the value-matching finding;
  - the writer's chained rule;
  - Flux facts (quota body, no seed, 173 calls a day at 4 steps confirmed);
  - the bm_lewis numbers;
  - the normaliser correction;
  - the wave table (1b, 2, 3, 3b), gates G1 and G2 answered, new gates G2b and G5.
- `.harness/handoffs/p3c-voice-samples.md`: Results (bm_lewis row, af_heart control, lang "b" works), status done. Brought over from `docs/p3c-voice-samples`, which is now superseded.
- `.harness/handoffs/p3c-render-spike.md`: Results (G2 answers, timings, Flux facts), status done, and the RING_* and overlay layout constants marked superseded. Brought over from `spike/p3c-paint` (only this file, none of the spike code).
- New task YAMLs: `.harness/tasks/phase3c/01b_motion_spike.yaml` (p3c-motion-spike) and `01c_i2v_spike.yaml` (p3c-i2v-spike).
- Updated task YAMLs:
  - 03 p3c-contracts-script: needs p3c-motion-spike and G2b; the kinds are "percent" instead of "ring"; value matching; the chained rule; paint-demo takes the chained prompts.
  - 04 p3c-validate-images: sample-65s takes the chained prompts; its ring becomes "percent".
  - 05 p3c-contracts-voice: the bm_lewis constants, the exact counting rules, the speller spec, the residual check, the regression case sized from short-words. It drops the silent-e rule and normalise.py.
  - 06 p3c-contracts-render: needs p3c-motion-spike and G2b, not G5; the approved K1, F1 and T1 constants; chained camera tests; it may split compose-stills; the heavy test runs at bm_lewis length.
  - 07 p3c-writer-images: the chained rule, clear space for numbers, an optional `motion` enum.
  - 08 p3c-overlays: no ring; the look from G2b.
  - 10 p3c-compose-stills: the carry-over, motion layers and fog reveal from G2b.
  - 11 p3c-syllables: writes the speller in validate.py.
  - 12 p3c-router-paint: the chained carry-over unless the template is "steps".
- `workflow.md`, "Phase 3c module order": waves 1b, 2, 3 and 3b.

### Constants recorded for the contract tasks
| Constant | Value | Source |
|---|---|---|
| VOICE_NAME, VOICE_LANG_CODE, VOICE_SPEED | "bm_lewis", "b", 0.9 | G1 |
| VOICE_FILE_SHA256 | `voices/bm_lewis.pt`: b5204750dcba01029d2ac9cec17aec3b20a6d64073c579d694a23cb40effbd0e | HF tree, p3c-plan |
| SPEECH_WPM, TIKTOK_WORDS, TARGET_WORDS | 147, (152, 220), 159 | voice spike fit |
| SPEECH_SYLLABLES_PER_MIN, full-stop pause | 275.9, 0.212 s | voice spike fit |
| TIKTOK_SYLLABLES, syllable target | (264, 381), 276 | voice spike fit |
| Ken Burns, KB_UPSCALE | K1, 4 | G2 |
| IMAGE_FIT | "crop" (F1) | G2 |
| TRANSITION, TRANSITION_S | xfade "zoomin" (T1), 0.5 | G2, at the spike's value |
| Shot zooms, SHOT_MIN_S | from p3c-render-spike "Proposed constants" | spike; the chained carry-over may change the push numbers at G2b |
| Overlay layout, motion layers, carry-over | from p3c-motion-spike | G2b |

## Decisions made
- **p3c-contracts-script waits for G2b**, so wave 2 is now p3c-flux-client and p3c-contracts-voice. Neither needs wave 1b, so they can run while the spikes wait on the owner. contracts-script locks the overlay kinds, a possible `motion` key, the writer's prompt rules and the paint-demo prompts. Locking them before the motion spike would mean contract changes a few days later. A one-spike delay is cheaper.
- **Overlay kinds name the value type**: counter, timer, percent. The look is a render choice, so a change of look never changes the script contract again.
- **The list exception keys off the existing `template: "steps"`.** That avoids a schema change. p3c-contracts-script confirms it is the only list-shaped template.
- **The chained camera is a render rule, not a script field.** The router applies it at each picture change of a non-"steps" script, with numbers from the motion spike.
- **Nothing waits for p3c-i2v-spike.** It depends on outside services that may be fragile. A "go" is a new third-party integration: its own plan, a CSO and Auditor review, a fallback to the baseline, and owner review in Workflow A before publishing.
- **One-off starter credit (deAPI's $5, say) is a no-go.** Seven videos a week need a recurring free quota, or the $0 rule breaks once the credit is spent.
- **The two spikes use disjoint paths** (`spike/motion/**` with `spike_motion.yml`, `spike/i2v/**` with `spike_i2v.yml`) so they can run in parallel. Both wave 1 spikes had `spike/**`, which broke the no-shared-path rule. They ran on separate branches, so nothing collided, but it is not repeated.
- **The Antarctica-style story is sample-65s itself**, with chained prompts. M1 can then re-render it with the approved stills, and no new narration needs a fact check.
- **The motion spike times the full stack at bm_lewis's real 90 s length.** The render spike's 0.29 share was af_heart at 80 s, linearly scaled.
- **The two wave 1 handoffs go to main on this branch**, not on their own branches: one PR instead of three. The contract tasks list them as context_files, and they were only on unmerged branches.
- I disagree with nothing in PLAN.md or HARNESS.md. PLAN.md section 3 (blurred fill) changes at phase close-out, because F1 was chosen. Section 6 or 11 gains motion layers, and possibly hero clips after G5.

## Tried and abandoned
- Keeping contracts-script in wave 2 and swapping the prompts and kinds later from contracts-render: that needs locked fixture edits and a contract change for the kinds. Rejected for the one-spike wait.
- A `chained: bool` script field: `template: "steps"` already carries the list distinction.
- Counting the text rate from `text_sheet.png` now: the owner approved the stills, and the PR review of every painting is the control.

## Known risks
- **Plan gap, now fixed in the docs:** no digits-to-words normaliser exists in `pipeline`. `factcheck/normalise.py` only goes from words to numbers. p3c-plan's "through the existing normaliser" line and the p3c-syllables YAML said otherwise. Both now say p3c-contracts-voice specifies the spike's speller and p3c-syllables writes it inside validate.py.
- The bm_lewis fit's largest residual is 3.46 s, the second largest of the 12 voices. p3c-contracts-voice checks the per-text residuals before it locks.
- **Budget:** 0.29 of RENDER_BUDGET_S before motion layers, the fog reveal and the slower voice. FFmpeg noise and blur layers at 1080x1920 can be costly. The spike records the share per layer, and a layer that does not fit is dropped.
- **Clear space for the number** depends on Flux honouring a composition hint, which schnell does loosely. The spike tries two placements and reports which holds.
- **The image-to-video candidates are unverified search results.** All of them may fail the desk check. If none survive, the result is G5 "no-go on all", and the baseline ships.
- **Spike secrets** (SPIKE_I2V_*) are repo secrets that any branch workflow can read. They are spike-only and get deleted after. They must never reach a pipeline workflow without the CSO's review.
- The motion spike copies from `spike/p3c-paint`, so that branch must not be deleted before p3c-motion-spike has committed its copy.
- Cloudflare's 10,000 daily neurons are shared: the motion spike's 20 Flux calls (about 1,200 neurons) and any Workers AI video call. The two YAMLs keep them on separate UTC days.

## Next step
Exact owner steps, in order:
1. Push and merge this plan. From the main checkout:
   ```
   git push -u origin plan/p3c-wave1b
   gh pr create --base main --head plan/p3c-wave1b --title "Phase 3c wave 1b plan: G1 and G2 answers, motion and i2v spikes" --fill
   ```
   Merge once CI is green. It holds only docs and task YAMLs.
2. Drop the superseded docs branch, which was never pushed: `git branch -D docs/p3c-voice-samples`.
3. Delete the voice spike branch, which nothing needs any more:
   ```
   git push origin --delete spike/p3c-voice
   git branch -D spike/p3c-voice
   ```
   Keep `spike/p3c-paint` until the p3c-motion-spike session has committed its copy of `spike/flux.py` and `spike/paint.py`. Then:
   ```
   git push origin --delete spike/p3c-paint
   git branch -D spike/p3c-paint
   ```
4. Orchestrator, before any launch: mark p3c-voice-samples and p3c-render-spike done. Add both ids to `done` in `.harness/status.yaml`, and add a row for each to the `### Phase 3 status` table in workflow.md (the docs check reads only `### Phase <n> status` headings, so there is no Phase 3c table). Wave 1b and p3c-contracts-voice depend on them. Then launch wave 1b (p3c-motion-spike and p3c-i2v-spike, both Architect sessions) and wave 2 (p3c-flux-client, p3c-contracts-voice). If you have reference screenshots for the look, give them to the p3c-motion-spike session as look targets.
5. **G4, still open:** answer (a) paintings made in Workflow A (recommended, every painting reviewed in the scripts PR) or (b) in Workflow B. p3c-contracts-render (wave 4) cannot start without it.
6. Motion spike, once built: `git push -u origin spike/p3c-motion`. Do not open a PR. Then:
   ```
   gh run list --branch spike/p3c-motion --limit 1
   gh run download <run-id> -D out/spike-motion
   ```
   **G2b:** watch the mp4s and approve O1, O2 or both, each motion layer (M1 fog, M2 ripples, M3 particles), and C1 (camera carries across cuts) or C0.
   Then the Architect writes the results into the motion spike's handoff, on its own branch `docs/p3c-motion-spike` (the .md only). Push and merge it **before wave 3**: p3c-contracts-script reads it.
7. Image-to-video spike, stage 1 is a desk check in the session, with no owner step. For each provider it clears (at most 3):
   - Make a free account with **no payment method**. If sign-up asks for a card, stop and mark that provider no-go.
   - Add the key without pasting it on a command line: `gh secret set SPIKE_I2V_<PROVIDER>_KEY`, then paste it at the prompt.
   - Push the spike: `git push -u origin spike/p3c-i2v`, then `gh run download <run-id> -D out/spike-i2v`.
   - Do not run it on the same UTC day as the motion spike's Flux calls if it tests a Workers AI video model.
8. **G5:** watch the diver clips and the go or no-go table, and answer go or no-go per provider. Its handoff goes to main on `docs/p3c-i2v-spike` (the .md only).
9. After each spike's handoff is on main: delete its branch the same way as step 3, and the spike secrets with `gh secret delete SPIKE_I2V_<PROVIDER>_KEY`.

## Docs
- Applied here: p3c-plan.md, the two wave 1 handoffs (Results), the phase3c task YAMLs, and workflow.md "Phase 3c module order".
- Owed at close-out (orchestrator or Scribe):
  - CLAUDE.md Status: wave 1 done (G1 bm_lewis at 0.9; G2 K1 4x, F1, T1, prefix); next is wave 1b (p3c-motion-spike, p3c-i2v-spike) and wave 2 (p3c-flux-client, p3c-contracts-voice).
  - `.harness/handoffs/orchestrator.md` State: the same.
  - Phase 3c status table in workflow.md, if one is added, gets the two spike ids.
- Owed by tasks: PRD.md section 7 rows for the G1 and G2 answers (p3c-contracts-voice for G1, p3c-contracts-script for G2 and G2b). PLAN.md sections 3, 6 and 11 at phase close-out (F1, motion layers, any hero clips).
- lessons.md: none. The spike handoffs not reaching main is a process slip, fixed here, not a code mistake.

## Evidence
- Read: CLAUDE.md, lessons.md, p3c-plan.md, p3c-render-spike.md (from `spike/p3c-paint`), p3c-voice-samples.md (from `docs/p3c-voice-samples`), every phase3c YAML, HARNESS.md section 8, `pipeline/schema.py` (Template literal), and constants.py (voice, speech rate, Flux, RENDER_BUDGET_S).
- From the owner's downloaded artifacts:
  - `out/spike-voice/table.md`: the bm_lewis row and the af_heart control at 69.83 s.
  - `out/spike-run/spike/results.json`: all 8 methods kept sync with no timeouts; K1 at 4x with F1 and T1 took 86.9 s, a 0.29 share.
  - `out/spike-run/paint/flux.json`: 14 stills, 1.26 to 2.15 s a call, at steps 4.
  - `out/spike-run/quota/quota.json`: 84 ok calls at steps 8.
- Arithmetic checked: ceil(62 × 147 / 60) = 152, floor(90 × 147 / 60) = 220, round(65 × 147 / 60) = 159. Neurons: 34 paid calls at 4 steps (the 3 seed calls and the bad-token call were refused) × 57.6, plus 84 × 96, is 10,022, about the 10,000 allowance.
- Every phase3c YAML parses with `yaml.safe_load` and has an id and paths_allowed.
- `python tests/docs_check.py`: passed.
- `pytest .harness/tests -q`: 90 passed.
- `pytest tests/test_docs_check.py tests/test_scope_check.py -q`: 72 passed, in the `p4b-drop-cottingley` worktree venv. The system Python fails collection on the known site-packages `tests` shadowing (lessons 2026-11-15).
- Not run: the full suite. No code, contract or test changed.
