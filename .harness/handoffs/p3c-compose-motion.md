# Handoff: p3c-compose-motion (implementer)

## Goal
compose draws the M1 to M3 motion layers and the O2 fog reveal over the painted shots.

## Status
partial, awaiting CI. The heavy tests (`test_compose_motion.py`, FFmpeg) skip locally; the graph has never run in FFmpeg.

## What changed
- `pipeline/render/compose.py` only. Ported from the spike's `spike/motion/render.py` (fog, ripples, particles, iris), numbers from constants.py.
- `_painted_graph`: the camera clip is now `[k<i>]`; `_layer` turns it into `[c<i>]` (pass-through `null` when `shot.motion` is None). Each texture is made once at low resolution, looped for the clip's frames (`_held`) and scrolled with `crop`; no per-frame geq at full size.
- M1 `_fog`, M2 `_ripples` (gbrp displace, calm top share), M3 `_particles` (snow, dust, bubbles) share `_over` (flat colour with the mask as alpha).
- O2 `_iris`: geq at quarter size, scaled up, setpts-shifted to `reveal.start`, overlaid after the xfade chain with `eof_action=pass`, so it shows only for its Reveal's frames. Collected from every `shot.reveals`.
- Added `settb=1/FPS` after zoompan (as the spike did) so the layer overlays share a time base.
- Unknown motion name or a reveal with no frames raises ComposeError.

## Decisions made
- Spike recipe numbers that constants.py does not hold (fog lut and blur, particle threshold and blur, iris mask scale, noise seeds, ripple wavelengths) are private constants at the top of the compose.py block, because paths_allowed is compose.py only. Move them to constants.py in a later task if the owner wants every number there.
- Seeds vary with the clip index so neighbouring shots do not repeat a texture.

## Tried and abandoned
none

## Known risks
- Never run in FFmpeg here. The spike's graphs ran on the runner, but they now sit inside the stills graph (`settb`, xfade over overlay output, filter label names `k`, `c`, `mm`, `mc`, `ml`, `rx`, `ry`, `kg`, `il`, `o`). Expect possibly one fix round from CI.
- The reveal overlay relies on `overlay` passing the main stream through before the iris stream's first frame (same as the spike).
- Ripples converts each frame to gbrp and back, the costliest layer (spike +0.07 of budget every shot).

## CI follow-up round 1 (run 46919350410)
Only `test_every_motion_layer_moves_pixels...` failed: `calm top` 3.354 >= 2.0 (ripples, rows 336 to 456, above RIPPLE_CALM_TOP). The displace map is exactly 128 there, so the change most likely came from the yuv420p to gbrp to yuv420p round trip of the whole frame (unverified, no FFmpeg locally). Fix: `_ripples` splits the clip, runs only the rows below the calm cut (even row, 672) through gbrp and displace, and overlays them back onto the untouched clip, so the calm top is bit-identical to the bare render. Still awaiting CI.

## Next step
Push and run CI for the heavy `test_compose_motion.py` and `test_compose_stills.py`; send the numbers if a pixel check fails.

## Docs
none.

## Evidence
- `pytest tests/render` (repo tests preloaded as `tests`, LOOM_TASK set): 137 passed, 21 skipped (heavy).
- `ruff check pipeline/render/compose.py` clean; `mypy --strict pipeline/` no issues.
