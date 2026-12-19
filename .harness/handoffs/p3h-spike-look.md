# Handoff: p3h-spike-look (implementer)

## Goal
Apply the four look fixes from the owner's G1 review (2026-12-19) to the shots and act spikes: dust off by default, lighter locate maps with a glow on the highlight, an ice tint for the glacier, and act stills re-paired with sentences the pictured outfit can show.

## Status
Done. Not pushed. `tests/spike/test_spike_shots.py` and `test_spike_act.py`: 18 of 18 green. `ruff check spike` clean. `mypy --strict` on the spike folders stops on the `__main__.py` module path (a package-base error that was there before this task), so the new code was not type-checked by mypy.

## What changed (and why)
- `spike/shots/look.py`: `compose(layer, t, dust=False)`. Dust is drawn only when asked for, and now behind the subject (before the layer is composited). New PALETTE entries `ice_a`, `ice_b` (pale blue to white), `land_a`, `land_b` (light green land). New tint `ice` in `TINTS`. `add_glowing(layer, lit)` draws a highlight layer over the map with its own soft glow (`TUNE["halo"]`, same box-blur glow the sprites use).
- `spike/shots/shots.py`: `frame` passes `dust=True` only for `hero` and `xray` when `params["dust"] == "on"`; `locate` never gets dust. `hero` reads `params["tint"]` (default `gold`). `locate` fills land with `land_a`/`land_b` (sea stays the dark xray colour) and draws the highlighted country and region on their own layer through `add_glowing`.
- `spike/shots/__main__.py`: `hero-question` (glacier) uses `tint: ice`. Gears, algae and the x-ray gear stay gold. No shot in the list sets dust, so hero and xray previews and stills are dust-free.
- `spike/act/act.py`, `look.py`: dust loop and `LOOK["dust"]` removed, plus an unused `Canvas`.
- `spike/act/__main__.py`: stills are paired by a fixed `STILL_SENTENCES` map instead of the narration at the still time; `sentence_at` removed (no longer used).
- Re-paired stills (sentences from `queue/approved/antikythera-mechanism.json`): doctor + street: "Decades passed in silence. Then, in 1951, science historian Derek de Solla Price began to suspect it was not a simple relic."; sailor + lab: "Among the ruins lay a crusted lump of rock and bronze."; detective + street: "What was hiding inside this calcified rock?". Outfits, stages and poses unchanged. `spike/act/frames/frames.json` updated.
- Stills regenerated and committed: 6 in `spike/shots/frames/` (26 to 51 KB), 3 in `spike/act/frames/` (49 to 54 KB), all 540 px wide.

## Decisions made
- Dust is a param (`dust: "on"`), not a TUNE flag, so one shot can opt in. Nothing opts in today, matching the owner's guess that it is rarely needed.
- Highlight glow is additive on the layer, so it also shows over the sea next to the coast.
- Land colours are new PALETTE entries rather than a recolour of `rock_*`, because the rock tint is still used by the x-ray shell.
- Sailor + lab is the weakest pairing: a seated sailor in a lab cannot show the lump. No pose or prop was added (the task said not to change the 6 poses).

## Tried and abandoned
none

## Known risks
- The Greece halo reads yellow-white on the light land and may look strong next to the coast. It is one number: `TUNE["halo"]` (2.0).
- A tint other than `gold` and `ice` (for example rock or water for a future hero) works through `TINTS`, but only `ice` was added.
- `hero-check` and `hero-cross` still show red algae in gold (the owner only flagged the glacier).

## Next step
Owner G1 re-check of the regenerated stills and mp4 previews, then the critic probe can re-run on the new stills.

## Docs
- `.harness/handoffs/p3h-spike-shots.md` and `p3h-spike-act.md` describe "cinematic dust"; they are history and need no edit.
- `.harness/handoffs/p3h-plan.md` (look decision) should note: dust is off by default and per-shot on plain backgrounds only (G1, 2026-12-19). Applied at close-out.
- Production port (p3h-contracts): carry over the `dust` and `tint` params, the `ice` tint and the lit-region glow; `locate` and `act` never get dust.

## Evidence
- `pytest -q tests/spike/test_spike_shots.py tests/spike/test_spike_act.py`: 18 passed.
- `ruff check spike`: all checks passed; `ruff format --check spike`: clean.
- `python -m spike.shots out/shots` and `python -m spike.act out/act` (local FFmpeg, argument lists, output in gitignored `out/`) ran clean.
- Looked at: `locate-greece.png`, `locate-antarctica.png`, `hero-question.png`, `xray.png` (full size), and the three act stills.
- Did not look at: `hero-gears`, `hero-cross`, `hero-check` frames, any mp4 (only the stills), or the dust-on path (no shot uses it, so `dust="on"` was never rendered or tested).
