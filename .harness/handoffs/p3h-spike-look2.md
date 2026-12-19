# Handoff: p3h-spike-look2 (implementer)

## Goal
Owner review of the second reel (2026-12-19): remove the glow everywhere, lower the grain from 8 to 3, keep edges crisp, keep the hard shadow and the vignette.

## Status
Done. Committed, not pushed. `tests/spike/test_spike_shots.py` and `test_spike_act.py`: 18 of 18 green. `ruff check spike tests/spike` clean. `mypy --strict -p spike.shots -p spike.act` reports 34 errors, all in lines this task did not touch (untyped helpers, `TUNE` dict typed as `object`, `Popen` generics); not fixed here.

## What changed (and why)
- `spike/shots/look.py`: deleted `_box_blur`, `_glow`, `add_glowing`, the glow blend in `compose`, `GLOW_SCALE`, and the `glow`, `glow_blur` and `halo` TUNE entries. `grain` is now 3.0 (still one seeded noise plane added equally to R, G and B). Docstrings no longer mention glow.
- `spike/shots/shots.py`: `locate` draws the highlighted country and region straight onto the map layer instead of a separate `lit` layer plus `add_glowing`. Same fill and white outline, no halo.
- `spike/act/act.py`: the quarter-resolution blur and screen blend in `_composite` are gone, and so is the `box_blur` import. `spike/act/raster.py`: `box_blur` deleted (its only caller was the glow). `spike/act/look.py`: `glow` removed, `grain` 3.0.
- Stills regenerated and recommitted: 6 in `spike/shots/frames/` (22 to 46 KB), 3 in `spike/act/frames/` (39 to 43 KB), all 540 px wide. `frames.json` files are unchanged.
- No glow was left in the question mark, gears or subject halos: the only glow code was the whole-frame bloom and the locate highlight, both removed.

## Decisions made
- Edges: no change needed. Sprites and the globe outlines stay sharp without the bloom, and there is no blur in the hard shadow, so no resize or blur fix was made.
- Deleted `box_blur` from `raster.py` rather than leaving it unused (YAGNI, same folder as the task).

## Tried and abandoned
none

## Known risks
- Hero gears and xray at full size show the sprite's own thin inner lines as slightly jagged (source art, not the look code). Not touched.
- Grain 3 is still visible as slight texture on flat backgrounds. Clip size fell a lot: act previews are 1.0 to 1.5 MB for 10 s (was about 73 MB at grain 8), shot previews about 5 MB for 4 s.

## Next step
Owner re-check of the regenerated stills and mp4 previews.

## Docs
- `.harness/handoffs/p3h-spike-look.md` describes the highlight glow and `TUNE["halo"]`; it is history, no edit.
- `.harness/handoffs/p3h-plan.md` (look decision): note that glow is removed, grain is 3, hard shadow and vignette stay (owner, 2026-12-19). Applied at close-out.
- Production port (p3h-contracts): do not carry over any glow, halo or `add_glowing`; the earlier handoff line asking for the lit-region glow is superseded. Grain 3 equal in R, G and B, seeded from `t`.

## Evidence
- `pytest -q tests/spike/test_spike_shots.py tests/spike/test_spike_act.py`: 18 passed.
- `ruff check spike tests/spike`: all checks passed.
- `python -m spike.shots out/look2/shots` and `python -m spike.act out/look2/act` (local FFmpeg, argument lists, gitignored `out/`) ran clean.
- Looked at, full size 1080x1920: `hero-gears.png`, `locate-greece.png`, `xray.png`. Looked at the 540 px act still `detective_street.jpg`.
- Did not look at: `hero-question`, `hero-check`, `hero-cross`, `locate-antarctica` full size, the doctor and sailor act stills, any mp4 frame other than the stills, or a full-size act frame (the act preview writes only 540 px stills and mp4s).
