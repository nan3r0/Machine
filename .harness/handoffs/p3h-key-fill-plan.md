# Handoff: p3h-key-fill-plan (Architect)

## Goal
Rule on how the sprite key treats background green inside the ink outline, and define one small task,
p3h-key-fill, that changes it.

## Status
Done. Contract, tests and task only; no pipeline code. Proven with a scratch fix that is not committed.

## What changed (and why)
- `.harness/tasks/phase3h/22_key_fill.yaml`: the task. It edits `toon/sprites.py` only and depends on
  p3h-shots-polish, which edits `decode` in the same file.
- `tests/visuals/toon/test_key_fill.py` (new, owned by the task, so it skips until the task is active or done).
- `tests/visuals/toon/test_sprites.py`: the `tinted_pocket` case and its test are gone. They said that green
  enclosed by the outline must fail residue, the opposite of this ruling. The new file holds the new rule.
- `pipeline/constants.py`: `SPRITE_GAP_PX` 3, `SPRITE_EDGE_PX` 2, `SPRITE_LEAK_PX` 15, `SPRITE_STROKE_PX` 6,
  `SPRITE_HOLLOW_MAX` 0.04. No existing number changed.
- `.harness/backlog.md`: three rows, one on the Flux prompt.

## Decisions made
The direction is right: enclosed green, painted or a true hole, adds over 10% to the opaque area of 23 of the
66 sprites.
1. Leaks. A gap of up to 6 px counts as closed. At 12 px the ground between the historian's desk and his legs
   filled up, so no more than that. A wider gap floods, and two checks refuse the result:
   - residue now also counts painted areas the flood reached: another colour than the background, behind a gap
     of up to 30 px. Real background between two legs has the background's colour. All good sprites
     measure under 0.001. 20 px gaps cut into the polar explorer, the audience member and the radio dish give
     0.011 to 0.115, except one gap whose flood stayed tiny.
   - hollow (new) counts ink strokes with nothing beside them. Good sprites reach 0.019 at most, a wholly
     cleared body 0.05 to 0.93.
   Not caught: one part of the body in exactly the background's green, opened by a gap over 6 px. It cannot be
   told from background, and today it is cleared as well, even without a gap. None in the 66 sprites.
2. True holes are filled with the tint. A gear's hole and a painted lake hold the same green. The cost shows on
   bronze-gear, magnifier (solid lens), mechanism-frame (opaque share 0.22 to 0.46) and the gap between
   the onlookers' legs. They look like solid drawings, not like faults.
3. Residue keeps its limit. It is no longer about enclosed green, but about tint that is not cut off from the
   background: half-keyed edges and flooded paint. Border, opaque share and rim ink are untouched.
4. Edges next to the background keep today's formula. No pixel that is opaque today turns clear, in any of the
   66 sprites. Enclosed pixels skip the 1 px erosion, so no clear hairline opens beside the ink.
5. Dark green inside (the mannequin's chessboard) is ink. Today those squares are holes.
6. Speed: 0.7 to 1.5 s for a 1024 px sprite, 2.3 s for the worst beam (0.4 to 1.9 s today). numpy only.
7. `repaint-list`, `key-check` and the renderer already share `sprites.key`; a test holds them together.
8. No heavy test: the synthetic sprites have soft edges, noise and halved chroma like a decoded JPEG, and
   the painted files get repainted, so a test on them would break.

Verdicts that turn from fail to pass, all looked at: polar-explorer and algae-cluster of PR #422, and on main
crusted-lump, subglacial-lake, audience-member, teacher, operator and pixel-grid. Three need a word:
- crusted-lump: its patches are orange, not green, and tinted enough to become fill.
- pixel-grid: a blank square outline. It failed opaque share only because its inside was clear. Filled, it is a
  solid square, a valid but dull sprite. No rule can refuse it and still accept the lake.
- algae-cluster: the white dashes on the green are lost, since both become fill.
No sprite turns from pass to fail.

## Tried and abandoned
- A 12 px gap: it fills real background between a figure and its surroundings.
- Finding leaks by what `background` did not grow into: it walks through a soft gap, and the sampled key colour
  bends with it. The colour is now compared with the background away from the gap.
- Hollow alone: one flooded sleeve measures no more than the straps of the blinders.

## Known risks
- The uncaught leak in ruling 1.
- A pale coat behind a gap over 30 px that also fades softly into the background is caught only when most of the
  body is lost (hollow).
- Colour detail on green is lost: ripples and glints drawn in white without ink.
- The merged-but-unlisted period: until the task is done, main has the new constants without the code. Nothing
  reads them yet.

## Next step
After p3h-shots-polish merges, launch p3h-key-fill. Gate 2 and visual QA. Then run the key check on PR #422 again.
p3h-retire should also depend on this task; PR #420 changes that line, so add it after that merge.

## Docs
- lessons.md: none. PRD, spec.md and architecture.md do not describe the key checks.

## Evidence
- Scratch fix, `LOOM_TASK=p3h-key-fill`: test_key_fill, test_sprites and test_preflight 93 passed, 2 skipped
  (heavy). ruff and `mypy --strict pipeline/` clean.
- Without it: 22 of the 35 new tests fail; the 13 others are guards (6 pins of today's results). test_sprites
  passes.
- Full suite without the fix and without LOOM_TASK: 3204 passed, 349 skipped; `tests/docs_check.py` passed.
- Measured on 66 painted sprites (60 on main, 6 changed by PR #422), decoded with System.Drawing:

| Sprite | Opaque before | after | Residue before | after | Hollow after | Verdict before | after |
|---|---|---|---|---|---|---|---|
| PR #422 blood-falls/algae-cluster | 0.0907 | 0.1706 | 0.0111 | 0.0000 | 0.002 | residue | ok |
| PR #422 blood-falls/polar-explorer | 0.0626 | 0.1847 | 0.1802 | 0.0000 | 0.000 | residue | ok |
| PR #422 blood-falls/subglacial-lake | 0.0827 | 0.1030 | 0.0031 | 0.0000 | 0.000 | ok | ok |
| PR #422 clever-hans/teacher | 0.1319 | 0.2227 | 0.0155 | 0.1769 | 0.051 | border, residue | border, residue, hollow |
| PR #422 face-on-mars/orbiter | 0.0710 | 0.0812 | 0.0001 | 0.0000 | 0.002 | ok | ok |
| PR #422 face-on-mars/sun-beam | 0.0049 | 0.0052 | 0.5757 | 0.2458 | 0.024 | opaque_share, residue | opaque_share, residue |
| antikythera-mechanism/bronze-gear | 0.2737 | 0.3335 | 0.0000 | 0.0000 | 0.001 | ok | ok |
| antikythera-mechanism/crusted-lump | 0.3388 | 0.3388 | 0.0592 | 0.0000 | 0.001 | residue | ok |
| antikythera-mechanism/diver | 0.3730 | 0.3744 | 0.0000 | 0.0000 | 0.001 | ok | ok |
| antikythera-mechanism/historian | 0.1478 | 0.1485 | 0.0002 | 0.0000 | 0.004 | ok | ok |
| antikythera-mechanism/magnifier | 0.1030 | 0.1378 | 0.0001 | 0.0000 | 0.001 | ok | ok |
| antikythera-mechanism/mechanism-dial | 0.2688 | 0.2688 | 0.0003 | 0.0000 | 0.000 | ok | ok |
| antikythera-mechanism/mechanism-frame | 0.2178 | 0.4618 | 0.0004 | 0.0000 | 0.000 | ok | ok |
| antikythera-mechanism/mechanism-model | 0.1230 | 0.1375 | 0.0010 | 0.0000 | 0.003 | ok | ok |
| antikythera-mechanism/rear-dial | 0.0869 | 0.2941 | 0.0003 | 0.0000 | 0.000 | ok | ok |
| antikythera-mechanism/rock-lump | 0.1878 | 0.1878 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| antikythera-mechanism/shipwreck | 0.1421 | 0.1463 | 0.0023 | 0.0003 | 0.005 | ok | ok |
| antikythera-mechanism/xray-beam | 0.1075 | 0.1368 | 0.0040 | 0.0000 | 0.000 | ok | ok |
| blood-falls/blood-plume | 0.2294 | 0.2294 | 0.0000 | 0.0000 | 0.002 | ok | ok |
| blood-falls/brine-droplet | 0.1268 | 0.1268 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| blood-falls/early-explorer | 0.0968 | 0.1165 | 0.0003 | 0.0000 | 0.002 | ok | ok |
| blood-falls/glacier-cliff | 0.1088 | 0.1088 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| blood-falls/glacier-tongue | 0.1415 | 0.1416 | 0.0000 | 0.0000 | 0.002 | ok | ok |
| blood-falls/glacier-valley | 0.0964 | 0.0981 | 0.0007 | 0.0001 | 0.019 | border | border |
| blood-falls/oxidized-stain | 0.2411 | 0.2765 | 0.0016 | 0.0000 | 0.000 | ok | ok |
| blood-falls/oxygen-particle | 0.0412 | 0.0412 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| blood-falls/polar-explorer | 0.3568 | 0.3568 | 0.0000 | 0.0000 | 0.000 | border | border |
| blood-falls/red-algae | 0.0474 | 0.0502 | 0.0041 | 0.0000 | 0.001 | ok | ok |
| blood-falls/red-plume | 0.1456 | 0.1456 | 0.0000 | 0.0000 | 0.001 | ok | ok |
| blood-falls/rising-brine | 0.4135 | 0.4184 | 0.0058 | 0.0001 | 0.000 | border | border |
| blood-falls/subglacial-lake | 0.3293 | 0.3520 | 0.0107 | 0.0000 | 0.000 | residue | ok |
| blood-falls/subglacial-pocket | 0.1944 | 0.1944 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| clever-hans/audience | 0.2168 | 0.2232 | 0.0000 | 0.0000 | 0.005 | ok | ok |
| clever-hans/audience-member | 0.0816 | 0.1232 | 0.0723 | 0.0000 | 0.002 | residue | ok |
| clever-hans/blinders | 0.0349 | 0.0359 | 0.0000 | 0.0000 | 0.018 | ok | ok |
| clever-hans/blindfold | 0.1038 | 0.1041 | 0.0047 | 0.0000 | 0.018 | ok | ok |
| clever-hans/commissioner | 0.1473 | 0.1482 | 0.0000 | 0.0000 | 0.001 | ok | ok |
| clever-hans/horse | 0.1894 | 0.1897 | 0.0000 | 0.0000 | 0.001 | ok | ok |
| clever-hans/investigator | 0.1335 | 0.1361 | 0.0000 | 0.0000 | 0.002 | ok | ok |
| clever-hans/researcher | 0.0872 | 0.0873 | 0.0000 | 0.0000 | 0.002 | ok | ok |
| clever-hans/scroll | 0.1183 | 0.1183 | 0.0000 | 0.0000 | 0.001 | ok | ok |
| clever-hans/teacher | 0.0224 | 0.1118 | 0.0012 | 0.0000 | 0.001 | opaque_share | ok |
| face-on-mars/alien-monument | 0.5292 | 0.5292 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| face-on-mars/ancient-monument | 0.1735 | 0.1736 | 0.0001 | 0.0000 | 0.004 | ok | ok |
| face-on-mars/face-mesa | 0.0543 | 0.0543 | 0.0000 | 0.0000 | 0.005 | ok | ok |
| face-on-mars/modern-orbiter | 0.1549 | 0.1557 | 0.0002 | 0.0000 | 0.001 | ok | ok |
| face-on-mars/natural-hill | 0.3039 | 0.3039 | 0.0000 | 0.0000 | 0.001 | ok | ok |
| face-on-mars/orbiter | 0.0265 | 0.0265 | 0.0000 | 0.0000 | 0.004 | opaque_share | opaque_share |
| face-on-mars/pixel-grid | 0.0176 | 0.3354 | 0.0000 | 0.0000 | 0.000 | opaque_share | ok |
| face-on-mars/rock-mound | 0.1211 | 0.1212 | 0.0000 | 0.0000 | 0.002 | ok | ok |
| face-on-mars/scientist | 0.0767 | 0.0815 | 0.0000 | 0.0000 | 0.003 | ok | ok |
| face-on-mars/space-camera | 0.1915 | 0.1915 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| face-on-mars/sun-beam | 0.0728 | 0.0738 | 0.0000 | 0.0000 | 0.003 | rim_ink | rim_ink |
| face-on-mars/sun-rays | 0.0197 | 0.0222 | 0.0055 | 0.0154 | 0.159 | opaque_share | opaque_share, residue, hollow |
| face-on-mars/viking-orbiter | 0.0435 | 0.0439 | 0.0000 | 0.0000 | 0.002 | ok | ok |
| mechanical-turk/cabinet | 0.2219 | 0.2568 | 0.0099 | 0.0000 | 0.001 | ok | ok |
| mechanical-turk/chess-piece | 0.1255 | 0.1317 | 0.0026 | 0.0000 | 0.005 | ok | ok |
| mechanical-turk/journal | 0.3297 | 0.3297 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| mechanical-turk/lever-system | 0.1792 | 0.1995 | 0.0009 | 0.0000 | 0.002 | ok | ok |
| mechanical-turk/mannequin | 0.1804 | 0.1839 | 0.0035 | 0.0000 | 0.001 | ok | ok |
| mechanical-turk/onlookers | 0.0902 | 0.1090 | 0.0000 | 0.0000 | 0.004 | ok | ok |
| mechanical-turk/operator | 0.2268 | 0.3785 | 0.0100 | 0.0001 | 0.002 | residue | ok |
| perytons/microwave-oven | 0.1961 | 0.3237 | 0.0000 | 0.0000 | 0.000 | ok | ok |
| perytons/radio-dish | 0.0592 | 0.2022 | 0.0064 | 0.0000 | 0.002 | ok | ok |
| perytons/signal-wave | 0.0102 | 0.0102 | 0.0000 | 0.0000 | 0.160 | opaque_share | opaque_share, hollow |
| perytons/spark | 0.0078 | 0.0079 | 0.1711 | 0.0010 | 0.116 | opaque_share, residue, rim_ink | opaque_share, rim_ink, hollow |
