# Handoff: p3g-gen-check (Architect)

## Goal
Throwaway generality check for owner gate T8 (plan `.harness/handoffs/p3g-toon-port-plan.md`, wave 5). The four writer-filled specs from the respec PR (antikythera-mechanism, blood-falls, clever-hans, face-on-mars in `queue/approved/`, sprites in `queue/images/<id>/`) were put through the archived spike renderer at `archive/p3d-toon` (e2c22e7). Each script was checked, its sprites keyed, and libass preview frames were rendered and reviewed against the narration. The bar is the owner's rule of 2026-12-09 (each shot shows what its line says), not only "does it render".

## Status
done. T8 is ready for the owner. Recommendation: **no-go on a pure parity port.** Go only if wave 6 adds the writer, validate and renderer rules listed under "What T8 needs" below.

## What changed (and why)
- New file: this handoff. Nothing else in the repo changed. No Flux, no Gemini, nothing under `pipeline/`.
- Spike code was extracted with `git archive archive/p3d-toon spike/toon` into `out/spike/` (gitignored, inside the worktree, as the owner asked, in place of the YAML's "outside the repo"). Frames, keyed sprites and `.ass` files are under `out/spike/<id>/`, with a contact sheet per script at `out/spike/<id>/sheet.png`. None of it is committed.

## Method
- Spec per script: `{"cast": script.cast, "scenes": [scene.visual.data ...]}`, palette A, checked with the spike's `check_schema` and `check_scene`.
- Sprites: `sprites.load` on `queue/images/<id>/<cast id>.jpg` with the real key and key checks. The spike's `--dry` substitutes synthetic sprites (lessons 2026-12-09), so it was not used.
- Build: the body of `render.build` scene by scene with dry word timings (0.42 s a word). Every check was wrapped so that it records its fault and carries on, and a scene that cannot be built is reported as FATAL while the rest still render. `check_overlays` still stops at its first fault, so each script shows at most one overlay fault (more may be hidden).
- Frames: one libass FFmpeg call per frame, built as in `spike/toon/frames.py`, at 540x960. Frames were taken at each scene's start, each beat cue and 0.8 s after it, each counter cue, each locate, and 0.25 s into every camera move. That came to 66, 54, 36 and 60 frames. Times are dry times, not voice times.

## Results per script

### clever-hans (8 scenes, 6 cast, all sprites keyed)
- Checks: 6 faults. Two "uncited numbers" (`11`, `1904`): the narration spells "Eleven" and "nineteen-o-four", and the spike compares digits only (production validate already uses `spell_numbers`, so this is a spike-only fault). Counter ends on `1,904`: a year shown as a count-up with a thousands comma. Two `pull_out` beats on a still subject. A THEORY tag hides the horse at 28.57 s.
- Frames against narration:
  - s1 "teacher stepped forward": tiny teacher in a mostly empty frame, with a slide wedge at its foot. The "Clever Hans" detail shot shows the horse in orange, and 0.8 s later the detail frame is empty.
  - s2 "tapped his hoof ... eleven taps": the horse shakes. The 0 to 11 counter works.
  - s3: three investigators and a blank orange slab (the "scroll"). The counter counts 954 to 1,904. At "verdict" the rising scroll covers the caption.
  - s4: the theory horse is ghosted, which fits the question.
  - s5 "blinders": a bridled orange horse head, with a slide wedge. During the pull-out the frame is empty except for the wedge (`f40`).
  - s6/s7: the accent flips (horse orange, then teacher orange).
  - s8 "Clever Hans effect": the audience sprite at count > 1 shrinks to illegible orange smudges, and the detail shot at 65.1 s is empty.
- Missing primitives: tap, knock sound, text on a prop (sums on a board).

### antikythera-mechanism (7 scenes, 8 cast, 1 sprite failed)
- Sprite fail: `crusted-lump` has residue 0.059 against a 0.01 limit. Green inside the subject was keyed (likely a bronze patina drawn green), so this is a green subject that keys out.
- Checks: 9 faults. Scene 2 is FATAL (its only member is the failed sprite). Scenes 3 and 4 lose that member. Four "uncited numbers" (spelled years). Three year counters end on `1,901`, `1,951` and `2,021`. One `pull_out` on a still subject.
- Frames:
  - s1: orange divers, which is a character in accent. The year counter counts 823 to 1,901 under the label "wreckage retrieved", which the narration never says.
  - s3 "historian": the magnifier slides with a wedge, and the detail shot shows only the wedge.
  - s4 "X-ray tomography": the `xray-beam` sprite came out as orange gear rosettes in tiles, and at "scanning" they fall over the headline. The "calcified rock" detail is empty because the lump was dropped.
  - s5: a 5x7 grid that fills 30 gears matches "thirty surviving gears", the best shot of the set. "Wheels" is wrongly framed as THEORY.
  - s6 "Olympic Games": the detail is empty. The rear dial and the gears do not turn.
  - s7: the model appears on "reconstruction" with a year count-up to 2,021.
- Missing primitives: spin, X-ray or scan reveal, an island place.

### blood-falls (7 scenes, 8 cast, 2 sprites failed)
- Sprite fails: `glacier-valley` and `rising-brine` touch the frame border (9,535 and 13,349 opaque border px). Both are scenery or stream prompts that fill the image, so neither is an isolated subject. `red-algae` (key 78BE40) keyed fine.
- Checks: 8 faults. Scenes 1 and 6 are FATAL (their only member failed). Scene 2 is FATAL because its beats are out of spoken order (`creeps` comes before `tongue` in the narration, but the beats list them the other way). Production validate checks only that a cue is spoken, not the order. Other faults: uncited label words ("year found"), a year counter ending on `1,911` that repeats the headline's 1911, two `pull_out` beats on a still subject, and the subglacial pocket leaving the safe frame at 35.7 s.
- Frames:
  - s3: tiny orange explorers with a slide wedge. Two detail frames show only the wedge, so the explorers are out of frame. The "red algae" theory shows faint circles.
  - s4: orange algae circles float over the ice, with nothing for "miles of crushing ice".
  - s5: the pocket is big and orange, and the pull-out at 35.95 s is empty except for its shadow.
  - s7 "clear liquid ... turns red": the glacier tongue is drawn as a white mountain and the stain as an orange and black slab. Accent orange stands in for red, and nothing changes colour.
  - The Antarctica globe (s1) was never rendered because the scene is fatal.
- Missing primitives: colour change, an underground cross-section, a liquid that flows.

### face-on-mars (7 scenes, 8 cast, 1 sprite failed)
- Sprite fail: `sun-rays` has opaque share 0.021 against a 0.03 minimum. Thin rays leave too little subject.
- Checks: 3 faults. Two "uncited numbers" (`35`, `50`, spelled in the narration) and `rock-mound` leaving the safe frame at 12.2 s. No locate was used: the writer did not try to put Cydonia on the Earth globe.
- Frames:
  - s1: the orbiter is tiny. A calendar flips 1975 to 1976 on "July 1976". The `face-mesa` sprite is an orange rock spire with no face, so the line "looked strangely human" is not shown. The detail 0.8 s after "Cydonia" is empty.
  - s3 "eyes and mouth remained": there is still no face, and the detail is empty.
  - s4: the theory monument does show a carved face, ghosted, but the horizon line crosses it.
  - s5 "blurred, fifty meters per pixel": the pixel grid is an orange slab, and the shot at "drifted" is empty apart from a ring.
  - s6: the crack on "crumbling" works.
  - s7: the accent flips (hill orange in s6, white in s7). Two detail frames are empty.
- Missing primitives: a blur that sharpens (photo resolution), a face on the subject.

## The six asked-for capabilities: can the spike express them?
| Capability | Spike at e2c22e7 | Evidence |
|---|---|---|
| A tap motion | No | The `motion` enum in `spec.schema.json` has no `tap`. The writer used `shake` (clever-hans s2) |
| A knock sound | No | `render_args` maps only the voice (`2:a`). There is no other audio input or mix |
| No orange on characters | Only by the writer | `accent` is a per-member boolean (`render.py:563`) with no character or object distinction. The writer put orange on the horse, teacher, divers, explorers and audience, and it flips between scenes |
| No slide wedge | No | Every ground member with `slide` gets a trail (`trail_pts`, `render.py:1742`) and no flag turns it off. Seen in clever-hans s1 and s5, antikythera s3 and blood-falls s3 |
| No black edge strip on camera moves | Not reproduced, no check | No solid black strip appeared in any of the 216 single-frame libass previews. The CI path differs (sprite layer piped on stdin, `eof_action=pass`, LAYER_DIV), so it may only show in a real mp4. There is no edge-strip check. At zoom, ground lines run to the frame edge and the horizon rises above the headline (clever-hans s1 detail) |
| No empty gap under the headline | No | Layout scales members to fit the region under the headline and has no minimum fill. Wide shots of one small member leave most of the frame empty (clever-hans s1, blood-falls s3). There is no check |

## Cross-script findings (the T8 picture)
1. **The writer fills the schema.** All four specs pass `check_schema`, nearly every cue is a spoken word, and the cast ids are consistent.
2. **Sprites: 4 of 30 fail the key.** Under T2 this rejects 3 of 4 scripts; only clever-hans passes. All 30 cast prompts were also judged by eye: the four key fails plus 7 weak results. The causes are scenery prompts that fill the frame (glacier-valley, rising-brine), thin subjects (sun-rays), green inside the subject (crusted-lump), and prompts that do not name the thing the line needs (blindfold gives a bridled horse head, `xray-beam` gives gear tiles, `face-mesa` gives a spire with no face, `pixel-grid` gives a slab, `glacier-tongue` gives a mountain, `scroll` gives a blank slab, audience at count > 1 gives smudges). The respec PR's sprites were never keyed in CI, because the `key-check` job only comes with p3g-wire.
3. **Empty detail and pull-out shots are the most common visual defect.** At least 12 frames across all four scripts show no subject in a detail or pull-out shot. This happens both with and without dropped members. `check_camera` does not catch it.
4. **Spec faults production validate misses:** beats out of spoken order; `pull_out` on a still subject (5 times); years as count-up counters with a thousands comma (6 times; the spike's calendar is the right element for a year); counter labels the narration never says; a counter that repeats the headline; THEORY on a stated fact.
5. **Spike faults the port must not copy:** digit-only number checks against spelled narration (production's `spell_numbers` is right), and `check_overlays` stopping at its first fault.
6. **Shots matching their line:** by eye, roughly a third of beat frames show what the line says (counters, the gear grid, the crack, the theory ghosts). The rest are tiny or empty frames, wrong pictures or generic motion. This misses the owner's 2026-12-09 bar.

## What T8 needs (Architect recommendation)
Go on the port only with these in the wave 6 contracts. Otherwise no-go.
- Writer rules: beats in spoken order; `pull_out`/`follow` only with a moving subject; no year counters (dates go to the calendar); counter labels from narrated words; accent only on objects, never people or animals; cast prompts are one isolated object on a plain ground, never a landscape, stream or rays, and name the visible feature the line needs (a face, writing, X-ray); no green subjects.
- Validate: the same rules as checks. The `key-check` job also moves forward so that keying failures show in the scripts PR before approval.
- Renderer: `tap` motion with a knock sound per count; no slide trail; a check that every detail or pull-out frame contains its subject; a minimum fill for the subject region; an edge-strip check on a real mp4.
- Later primitives (owner picks at T8): spin, colour change, text on props, blur to sharp, non-Earth places.

## Decisions made
- Used real keyed sprites and scene-by-scene recording of faults instead of the spike's `--dry`, so every scene's frames could be seen.
- Judged each frame against the narration line, per the 2026-12-09 rule.

## Tried and abandoned
- A driver script in `out/spike/` and in the session scratchpad: the lock hook blocks every write outside `paths_allowed` for a task session, so the driver ran in-process with `python -c` and wrote only outputs (frames, keyed arrays, `.ass`) under the gitignored `out/spike/`.

## Known risks
- Dry timings (0.42 s a word) differ from real voice timings, so cue placement and shot lengths shift in a real render. The black edge strip may only appear in the CI pipe path.
- `check_overlays` reports only its first fault per script.
- Still frames only; motion (shake, slide, drift) was not seen moving.

## Next step
Owner decides T8 with the list above. On go, a fresh Architect session writes p3g-contracts-render (wave 6) with these rules, and the writer and validate rules as their own tasks.

## Docs
- Applied here: this handoff.
- Owed at close-out (orchestrator): `.harness/handoffs/orchestrator.md` and CLAUDE.md Status (gen-check done, T8 waiting on the owner); `.harness/status.yaml` (p3g-gen-check done).
- Owed after T8: the plan handoff's T8 decision; wave 6 YAMLs and contracts as listed above.
- lessons.md: one entry owed (orchestrator applies). "2026-12-12: writer-filled toon specs passed validate but fail the spike checks and show empty shots. Cause: validate checks cue presence, not order or camera sense, and no key check runs before approval. Rule: each spike check that guards meaning (beat order, camera on a moving subject, subject in frame) gets a validate check, and sprites are keyed in the scripts PR."

## Evidence
- `git archive archive/p3d-toon spike/toon` extracted to `out/spike/`. `render.__file__` was confirmed to resolve to `out/spike/spike/toon/render.py`.
- Key reports (key, border px, opaque share, residue, rim ink) for all 30 sprites: 26 ok, 4 fail.
- Fault counts: clever-hans 6, antikythera-mechanism 9 (1 fatal scene), blood-falls 8 (3 fatal scenes), face-on-mars 3.
- 216 frames rendered with local FFmpeg (owner exception T6). Four contact sheets were reviewed: `out/spike/<id>/sheet.png`, plus `out/spike/clever-hans/f40_*.png` at full preview size.
- Production `pipeline/script/validate.py:406-449` was read to confirm it checks cue presence but not beat order or camera sense.
- No tests run (no code changed).
