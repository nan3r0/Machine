# Handoff: p3d-toon-r3 (Architect)

## Goal
Toon spike round 3, the look (backlog, owner request 2026-12-06). Borrow techniques from two TikTok maths explainers without copying their look: a dark base with a glowing orange accent and a big orange number (Numeris), a bold headline, soft shadows, a hero object and word captions in a pill (connordavis.ai). Keep the Flux sprites, word-timed beats and the globe. Render paint-demo in three palettes side by side, plus sample-65s in palette B, in one push and one paint.

## Status
Done locally, awaiting the owner's push. Branch `spike/p3d-toon-r3` (from `spike/p3d-toon-r2d` c60d63f). Code commit 8980eeb, then the commit that records `freeze.sha` = 8980eeb. The owner lifted the old freeze for this round.

Push command (fast-forward, since `origin/spike/p3d-toon` is an ancestor): `git push origin spike/p3d-toon-r3:spike/p3d-toon`

When: not 2026-12-06 UTC, because push B already spent Flux that day. Monday 2026-12-07 or later, never on a Wednesday or Saturday, and no other Flux spend that UTC day. Flux: 12 calls, 691.2 neurons (the cache does not persist between pushes, so the whole cast repaints: paint-demo 4 plus sample-65s 8). Counted with the secrets unset.

This push also carries round 2d's fix that was never pushed: the hydrophone prompt reworded and the ship added to scene 2 (c60d63f).

## What changed (and why)
- **Palettes** (`spike/toon/sprites.py`): `PALETTES` A, B and C, with `use_palette()` switching `PAL` in place, because render and preview import the same dict. Keys:
  - bg, line, accent, ghost;
  - fill (the sprite's white);
  - ground (floor lines and grid frames, dimmed on B);
  - trail and ice (they were constants before);
  - pill and text (captions);
  - glow (a darker accent bloom, B only);
  - shadow.

  The palettes:
  - A is D1 unchanged.
  - B: bg 1A1D24, off-white line F2EDE4, accent FF7A1A, sprite fill 262A33.
  - C: bg EEF2F6, ink 1B2430, blue accent 1F6FE5, white fill.

  `Sprite.mips` takes line and fill from `PAL`, so the recolour happens after the paint and one paint serves all palettes. The mip build moved into `mip_chain()`, which the shadow blob also uses.
- **Palette selection**: the spec schema has an optional `palette` (A, B or C; default A). `VIDEOS` entries gained a fourth field that overrides it. `render_video` switches the palette before any sprite is built, since sprites cache their colours. Each video record in results.json has a `palette` field; the summary-level `palette` is gone.
- **VIDEOS**: PA, PB and PC (paint-demo; one voice, one paint) and B (sample-65s, `"palette": "B"` in its spec). Ph was dropped: P passed at a 0.40 budget share in push B. After the loop, `side_by_side()` writes:
  - `P_palettes.png`: one row per palette, each scene's settled frame;
  - `P_palettes.mp4`: the three videos side by side at half size, with PA's audio.

  If either fails, the error goes into `results.json` `compare.error` and the videos still count.
- **Big number**: the counter is centred at (540, 575) at 190 px (it shrinks to fit the safe width), and its label sits at (540, 685) at 48 px. On B its halo is the glow colour, with a wider blur. In a counter scene, the grid and any hero stay below `COUNTER_CLEAR_Y` 730.
- **Headline**: the statement is in capitals. It was already Montserrat Bold at the zone's largest size (the dry run shows no line cut).
- **Hero**: a scene's only member, with one instance, grows up to `HERO_SCALE` 1.6. Its top stays below `HERO_TOP` (or `COUNTER_CLEAR_Y` in a counter scene); if the larger size will not fit, it keeps its old size. This affects paint-demo scene 2 (the rock) and sample-65s scene 6 (the iceberg).
- **Shadows**: a soft ellipse (`shadow_chain`, 45% peak) is drawn in the numpy sprite layer under each instance on horizon, ground and on_water. It is not drawn under theory ghosts or in grid scenes. It stays on the instance's base line during fall and rise.
- **Glow (B)**: the spread rings get a blurred, half-clear twin underneath in the glow colour (`glow()`).
- **Pill captions** (`pill_captions`, replaces `dark_captions`):
  - the production `build_ass` output is restyled to no outline, in PAL text, with the accent as the word highlight;
  - every caption event gets a rounded pill on the layer under it, plus a blurred shadow pill 8 px lower;
  - pill width comes from the font's measured advance (`diagram._px`);
  - a line wider than the safe zone wraps, so it gets a two-line pill at the full safe width.
- **Grid frames follow the camera**: before this, the auto detail shots zoomed the icons but not the frames (a round 2 bug, seen in the B preview at scene 7).
- **Keying**: `RIM_INK_MIN` dropped from 0.3 to 0.2. Push B's submarine (thin lines, white fill) read 0.306 on a Pillow decode and was missing from CI's `keyed/`. An unkeyed card reads 0.0, so the check still catches it. The key_check synthetic cases are unchanged.
- **sample-65s grid icon**: `wave` became `droplet` ("a single large round water droplet with a thick outline and a small shine, front view"). The push B wave failed the key check (opaque share 0.018, residue 0.049: thin lines) and is scene 7's only member, so it would have failed B again.
- **Dry check**: for each video, the dry run asserts that the sprite layer contains the palette's line colour, which catches a palette leak before the push.
- **preview.py**: new `--palette X` option. It also paints the caption pills, and draws each text event as a solid box of its measured size so collisions show.
- **Workflow**: no change. The upload globs (`*.mp4`, `*.png`) already pick up PA, PB, PC, B and `P_palettes.*`.

## Decisions made
- The techniques apply to all three palettes; only the colours differ, so the owner compares colour alone. "A" means the current colours, not the round 2 layout.
- Shadows are drawn in the numpy layer, not in under.ass, so they show in the local preview and cost no ASS events. The cost is small: draws of a blob at most 128x32.
- The counter glow is an opaque, softer halo in a darker orange (A8460E), not a half-clear halo. The overlay fade's `\alpha` sets every alpha, so a `\3a` would be overridden.
- B's background channels sum to 91 (over 60), so `evidence`'s black-edge check does not fire on it.

## Tried and abandoned
- A glow halo in the accent itself with `\3a` half clear: the fade's `\alpha` made it opaque, a fat orange blob (seen in the dry run's events). It became the darker glow colour, opaque, with blur 18.
- B ice at 7FA3B5: in the preview it read as a solid blue-grey slab. It is now 3E5563.

## Known risks
- **Never verified locally** (no FFmpeg or libass here):
  - pill shape, alignment and wrap under libass;
  - the counter glow and size;
  - the capitals headline fit;
  - the hstack mp4.

  The preview draws text as boxes and ignores blur.
- **Overlaps**: the big number overlaps tall subjects in counter scenes. Examples: the ship's mast in sample-65s scene 2 (the ship is not a hero, so it is not pushed down), and the rock in paint-demo scene 6 on a follow shot.
- **Sprites still unknown**:
  - the reworded hydrophone (scenes 1, 2, 4 and 5; scene 2 now also has the ship);
  - the new droplet (scene 7's only member: if it fails, B fails with "no member left");
  - Flux has no seed, so every repaint differs, and the submarine may still fail (scene 3 keeps three others).
- **Cost**: four full renders where push B had two. P took 120 s to compose. Expect about 8 to 10 minutes of compose inside the 45-minute step, plus the shadow draws (dry layer timing 68 to 85 ms a frame, against 57 to 63 before).
- **Dark sprites**: on B a sprite with little ink and lots of fill reads as a dark shape on a dark ground. Locally, the CI-keyed push B sprites (rock, ridge, ufo, camera, ship, squid, whale, creature, iceberg) all read in the B preview.
- `tests/workflow_rules.directory_problems()` still reports the accepted spike secret case (unchanged).

## Next step
1. The owner pushes on 2026-12-07 UTC or later (see Status). Before pushing, check spike_toon.yml against the CSO control list (it is unchanged from push B).
2. The owner checks these artifacts:
   - `spike-toon/P_palettes.png`: palettes A, B and C, one row each, a settled frame per scene. Pick the palette.
   - `spike-toon/P_palettes.mp4`: the same three videos side by side, in motion with sound.
   - `spike-toon/B.mp4` and `B_shots.png`: sample-65s in palette B, end to end.
   - In each video, look at:
     - whether every sprite reads on dark (B) and on the light blue (C);
     - the big orange number and its glow (scenes with a counter: P scenes 2, 5 and 6; B scenes 2 and 7);
     - the capitals headline;
     - the pill captions (rounded ends, the highlighted word, two-line pills where a line wraps);
     - the soft shadows under the rocks, ridge, camera and ship;
     - the hero rock (P scene 2) and the hero iceberg (B scene 6);
     - the B ice sheet (P scenes 4 and 6);
     - the grid with droplets (B scene 7).
   - `results.json`:
     - `freeze.ok` true with an empty diff;
     - `paint` (12 calls, flags);
     - per video: `palette`, `sprites_real`, `dropped`, `sync_ok`, `budget_share`, `evidence_error`;
     - `compare` (or `compare.error`).
3. The owner picks a palette and gives a go or no-go on the toon look.

## Docs
- Owed at close-out: CLAUDE.md Status and `orchestrator.md` (round 3 built, push pending), and the backlog row "Toon round 3, look" marked built once reviewed.
- lessons.md (outside this work's paths): an overlay's fade `\alpha` overrides any `\1a` or `\3a` set before it, so a half-clear halo needs its own event or a darker opaque colour.
- None else.

## Evidence
- `python -m spike.toon.render out/dry-r3b --dry`: exit 0.
  - PA, PB and PC pass every check: 4,715 under and 3,517 over events, longest shot 3.4 s, dry layer 68 to 71 ms a frame.
  - B passes: 412 under and 2,097 over events.
  - Coverage: 13 scenes, 8,785 events.
  - The palette line-colour assert passes for all four videos.
- `freeze_report()` after writing `freeze.sha`: `{'sha': '8980eeb...', 'diff': '', 'ok': True, 'frozen': True}`.
- `python -m spike.toon.key_check`: every synthetic case as before. With Pillow on the push B JPEGs:
  - submarine: ok, rim 0.306;
  - wave: fails (opaque 0.018, residue 0.049), hence the droplet.
- Previews viewed (CI-keyed push B sprites, `--keyed out/r2d-art/spike-toon/keyed`):
  - `out/pv_PA.png`, `out/pv_PB.png` and `out/pv_PC.png` (paint-demo, all palettes);
  - `out/pv_B.png` and `out/pv_B2.png` (sample-65s in B, with `--drop hydrophone`);
  - `out/pv_PB2.png` (B ice).
- `paint_sprites` with the secrets unset, on an empty folder: calls 12, neurons 691.2.
- `ruff format` and `ruff check spike/toon/*.py`: clean.
- No FFmpeg, no torch, no Flux calls locally. The push B artifacts were downloaded read-only with `gh run download 47604249894`.
