# Handoff: p3h-spike-shots (Implementer, hero, xray and locate in the chosen look)

## Goal
Three shots (`hero` with marks, `xray`, `locate`) in the look the owner picked on 2026-12-18: cartoon
base with cinematic dust and glow, style 4a. Numpy only, spike code in `spike/shots/`, plus the stills
the director spike's critic probe reads.

## Status
Done, awaiting review. `tests/spike/test_spike_shots.py`: 10 passed locally. Ruff check and format clean
on `spike/`. `tests/docs_check.py` passes. Nothing pushed.

## What changed (and why)
- `spike/shots/look.py`: `PALETTE` (every colour, read at render time) and `TUNE` (every number); sprite
  refill from the keyed alpha and line mask with a two-stop tint at 30 degrees (reuses
  `sprites.mip_chain` and `sprites.draw`); `compose` = gradient, hard shadow, glow (quarter-size box
  blur, screen), dust, vignette, grain. Grain is a fixed noise table shifted by an offset seeded from
  the frame number, equal in R, G and B, so `frame` is a pure function of `t`.
- `spike/shots/draw.py`: capsule strokes, discs and rings (marks, globe rim), even-odd ring fill by row
  crossings and ring outlines (globe), a 3x3 soften as the antialiasing.
- `spike/shots/shots.py`: `frame(kind, t, sprites, params)`.
  - `hero`: drop-in with a back-ease pop, 3 percent per second push, marks question, check, cross that
    pop in at 0.8 s.
  - `xray`: inner subject shows, the shell closes over it as two halves (`Sprite.piece` split), a scan
    line sweeps down and the shell turns to flat x-ray colour with the inner subject inside.
  - `locate`: `globe.find` and `globe.paths` as is, the "m ... l ..." strings parsed back to rings and
    filled and stroked in numpy with palette colours.
- `spike/shots/__main__.py`: `python -m spike.shots <out dir>` writes a 4 s mp4 and a still per shot,
  prints ms per frame, and refreshes `spike/shots/frames/` (6 JPEGs, 540 px wide, 30 to 56 KB each, and
  `frames.json` with the narration line each one illustrates).
- No `spike/__init__.py` (namespace package, as asked).

## Decisions made
- PALETTE holds the owner's start values. Three names are mine: `dust` (255, 210, 140, from the look
  preview), `shadow` (0, 0, 0, the hard shadow) and `alert` (236, 84, 72): the cross mark needs a red the owner's list
  lacks. Owner, change it if you want another.
- `text` is the lit country outline on the globe, `hot` the question mark, `stroke` its outline.
  Captions stay libass in the pipeline, so no caption text is drawn here.
- The globe ocean is the `xray` colour, land `rock` gradient, lit place `gold` gradient.
- Test palette check forced `shadow` and `dust` into PALETTE too, since a hard-coded black or yellow
  would fail "every colour comes from the palette".

## Tried and abandoned
- Rotating the fill gradient with a per-pixel rotated ramp per frame: now cached per sprite and tint.
- An ASS (libass) overlay for the globe: sidestepped on purpose, as the task says.

## Known risks
- Speed is the plan's numpy risk and it is real. ms per frame (1080x1920, one core, local):

  | shot | ms per frame | 65 s render (1950 frames) |
  |---|---|---|
  | hero (none, check, cross, question) | 405 to 435 | about 14 min |
  | xray | 557 | about 18 min |
  | locate (Greece, Antarctica) | 893 to 914 | about 29 min |

  Hero profile: layer 92 ms, `compose` 287 ms (glow alone 71 ms, the rest is full-frame float32
  passes). Cheap wins not tried: work in uint8 or crop to the layer's bounding box, glow at 1/8 size,
  cache the background plus vignette, a 540 px render upscaled for glow. The CI render budget is
  `p3h-render`'s question, this is the number to size it with. Locate cost is mostly `globe.paths`
  string building, parse, fill and outline of the world rings every frame; one globe per shot, so it
  is the worst case.
- Globe against the libass globe: judged on the stills only. Edges are 1 px antialiased by a 3x3 blur,
  slightly softer than libass; the disc, rim, shadow, glow and grain match the sprites, which was the
  point. No libass toon render exists locally to put next to it, so no side-by-side was made.
- Ring fill uses even-odd on the clamped limb points; a ring that crosses the limb fills to the limb as
  it should. Seen on Greece and Antarctica only. Marine places (the cap path) have not been run.
- Zoomed locate (3.5 s) is mostly map with no globe edge in frame; the director probe frames show that.

## Next step
Orchestrator: visual QA by hand on the stills (spike is outside the `visual_qa` globs), then the
director spike takes `spike/shots/frames/`. Queued sprites that fail the key check (not used): antikythera
`crusted-lump` (residue); blood-falls `glacier-valley`, `polar-explorer`, `rising-brine` (border),
`subglacial-lake` (residue). Used: `bronze-gear`, `rock-lump` (antikythera), `red-algae`,
`glacier-cliff` (blood-falls). `glacier-cliff` looks cut off at both sides (the sprite itself).

## Docs
- CLAUDE.md Commands: the local FFmpeg exception should name `spike/shots/` (same note as the wave 1
  plan, owner to confirm).
- PRD.md or the orchestrator State: the numpy speed figures above feed the p3h-render budget.
- spec.md (at p3h-contracts): `PALETTE` and `TUNE` move into `pipeline/constants.py` as `LOOK_*`.
- Otherwise none.

## Evidence
- `python -m pytest tests/spike/test_spike_shots.py -q`: 10 passed.
- `ruff check spike tests/spike/test_spike_shots.py` and `ruff format --check spike`: clean.
- `python tests/docs_check.py`: passed.
- `python -m spike.shots out/shots`: 7 mp4s, 7 PNGs, 6 JPEGs written, timings above.
- Looked at: stills of hero question, xray (end), locate Greece (end), and a contact sheet of locate at
  1.4 s (Greece, Antarctica), xray at 0.5, 1.0 and 2.4 s, hero check at 0.25 s.
- Not looked at: the mp4s played back (motion judged from frame samples only), hero-gears, hero-check
  and hero-cross stills at full size, `locate` on a marine or state place, any frame after a palette
  change.
