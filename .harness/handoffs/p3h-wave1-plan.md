# Handoff: p3h-wave1-plan (Architect, Phase 3h wave 1 task graph)

## Goal
Turn the plan's wave 1 (`.harness/handoffs/p3h-plan.md`, "Task graph") into task YAMLs with one light
smoke test each, with the owner's 2026-12-17 updates: the palette is open, and the `act` shot gets its
own spike.

## Status
Done. YAMLs in `.harness/tasks/phase3h/`, smoke tests in `tests/spike/`. Branch `plan/p3h-wave1`.

## What changed
- `01_spike_shots.yaml` (`p3h-spike-shots`, Sonnet): `hero`, `xray` and `locate` in the look, numpy
  only, real antikythera and blood-falls sprites, local preview, committed stills for the probe.
- `02_spike_act.yaml` (`p3h-spike-act`, Sonnet): stickman on a flat stage, 3 outfits, 2 stages, 6
  poses, the five ported ideas, a cue list instead of hand timing, a 10 s clip per outfit, numpy only.
- `03_spike_director.yaml` (`p3h-spike-director`, Sonnet): beat split, director dry run on
  clever-hans, critic probe on the committed stills, dispatch-only `spike_director.yml` with the key
  in one step. Security review.
- `tests/spike/test_spike_{shots,act,director}.py`: behaviour only (frames move, cues switch actions at
  their word, the palette is the only colour source, beats are whole sentences). They import spike
  code inside each test, so they collect and skip on main until their task is done.
- `tests/workflow_rules.py`: `SECRET_JOBS` gains `("spike_director.yml", "probe"): {"GEMINI_API_KEY"}`.
  It widens who holds the key, so the owner approves it with this PR.

## Order (at most 2 in parallel)
1. `p3h-spike-shots` with `p3h-spike-act`: no shared path (`spike/shots/**`, `spike/act/**`), neither
   needs the other, and they are the owner's G1 look check, so they go first.
2. `p3h-spike-director` after both: its probe sends their committed stills, and the dispatch needs
   the workflow on main.
3. Architect, alongside: read the Gemini rate-limits and vision pages (dated, into PRD.md section 7)
   and fill the plan's quota table before p3h-contracts.

## Decisions made
- Each spike keeps one `PALETTE` block in its own `look.py` (parallel tasks cannot share a file);
  p3h-contracts moves the look into one `LOOK_*` block in `pipeline/constants.py`.
- The spikes merge to main (unlike earlier throwaway spikes): the director workflow must be on the
  default branch to dispatch, and it reads the other two spikes' stills. p3h-retire deletes
  `spike/`, `tests/spike/` and the allowlist entry.
- The probe sends committed stills instead of rendering in CI, so the key job never decodes an image
  and needs no FFmpeg.
- Act uses numpy only: Pillow is not in spec.md section 7 (owner answer 6). `puppet2.py` uses PIL,
  so the numpy rasterizer is that task's main risk (50 turns).
- `locate` draws the globe's `paths` in numpy with the palette instead of overlaying libass, so the
  globe gets the look's shadow, glow and grain and the smoke test stays local. This answers the
  plan's "does the ASS globe mix with the raster look" risk by sidestepping it; the handoff compares
  the two.
- Spike frames are pure functions (seeded noise) and motion is measured on block averages, so grain
  cannot pass for motion (lessons.md 2026-12-05 and 2026-12-17).
- Workflow named `spike_director.yml` to match the repo's underscores (the plan wrote a dash).

## Tried and abandoned
- A keyless `frames` job rendering the shots in CI before the key job: more moving parts than
  committing a few small stills.

## Known risks
- Plan conflict for p3h-contracts: the plan says ellipses are not sentence ends, but
  `validate.sentence_pauses` (which the voice uses) splits at "...". The director spike follows the
  pause rule and counts lowercase-start beats on the 8 queued scripts.
- The checker model may not take images, or its daily limit may not fit; the probe records it.
- CLAUDE.md's local FFmpeg exception names `spike/toon/` only; the YAMLs extend it to `spike/shots/`
  and `spike/act/` on the strength of the owner-approved plan. Owner, please confirm.
- `spike/**` matches no `visual_qa` glob, so the orchestrator runs visual QA by hand for shots and act.

## Next step
Owner reviews this PR (and the allowlist entry); the orchestrator launches shots and act.

## Docs
- CLAUDE.md Commands: the local FFmpeg exception should name `spike/shots/` and `spike/act/` too
  (close-out, after the owner confirms).
- CLAUDE.md Status and the orchestrator State block: Phase 3h wave 1 planned (close-out).
- docs/threat-model.md: new key holder `spike_director.yml` `probe` (p3h-cso, or the security review).

## Evidence
See the commit: `python tests/docs_check.py`, `pytest .harness/tests -q --tb=short`, ruff, and the new
spike tests collected and skipped.
