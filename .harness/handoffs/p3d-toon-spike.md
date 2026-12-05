# Handoff: p3d-toon-spike (Architect)

## Goal
Show the owner Funcheta-style line-art animation driven by a per-scene spec of fixed primitives, and prove it generalises: a second script rendered with zero code change after a recorded freeze. Plan: `.harness/handoffs/p3d-toon-plan.md`. Task: `.harness/tasks/phase3d/01_toon_spike.yaml`.

## Status
partial, awaiting CI render. Plan steps 1 to 5 are done on branch `spike/p3d-toon` (from `plan/p3d-toon-spike`), committed, not pushed. Next: the owner pushes the branch, CI renders, and the Architect fills Results from the artifact.

## What changed (and why)
- `spike/toon/render.py`: the renderer. Grown from the diagram spike (`a19b0b0f`: frame spans, the frame method, dark captions, results.json). It imports `diagram.statement_events` and recolours the output from D3 to D1, plus `overlays.count_up_events` with a D1 palette, `build_ass`, `compose`, and the font metrics behind `diagram._fit`. It never edits `pipeline/`. The voice is `kokoro.synthesize` with its defaults (`VOICE_NAME` am_liam at `VOICE_SPEED`).
- Primitives: 13 glyphs as `\p1` paths (Catmull-Rom beziers and polygons, black outline, off-white or accent fill, inner lines as thin quads); 8 motions; trails (sampled every 5 frames); `spread` rings; 6 grounds in side and top views; 7 particle kinds; the counter (count-up plus an upper-case label under the art); the grid (cells carry the first actor's glyph and light up in the accent). The shots are wide, close (1.8x about the accent actor) and top (footprint ellipses, ground pattern). A scene over 6 s cuts once at its midpoint (wide to close, close to wide, top to wide). There is no camera move inside a shot, and every art event is clipped to the art area (y 470 to 930).
- `spike/toon/spec.schema.json`: flat objects, enums, short strings and integers, using only the keywords the writer schema uses (type, enum, properties, required, items, maxItems). The statement is the scene's `on_screen_text`.
- `spike/toon/paint-demo.spec.json` and `spike/toon/sample-65s.spec.json`: one spec scene per script scene.
- `spike/toon/preview.py`: a rough numpy rasteriser of scenes.ass drawings (even-odd fill, 1 px edges, no text and no clip), so geometry could be checked locally before the freeze without FFmpeg.
- `spike/toon/freeze.sha`: the freeze commit. Reading it from a file avoids a `git log --grep` that could match a later commit.
- `.github/workflows/spike_toon.yml`: the workflow. It runs on a push to `spike/p3d-toon`, with `contents: read`, `persist-credentials: false`, pinned action shas (copied from render.yml), `fetch-depth: 0` for the freeze diff, no credentials, and zero Flux and zero Gemini calls. It runs the dry checks, then renders T1 (paint-demo, current captions), T1d (paint-demo, dark captions) and T2 (sample-65s, dark captions). It uploads the mp4s, `<tag>_shots.png`, `<tag>_strip_s<N>.png` (8 frames 0.25 s apart per scene), results.json and logs.
- Checks, run in dry mode and in CI: schema; ranges (count 1 to 60, grid at most 100 cells); cited numbers and words (counter value, label and grid fill must appear in the scene's narration or on_screen_text, plus the hook for scene 1); events inside their scene window; no control bytes; counters never go down and end on the value; label sizes not under `DIAGRAM_LABEL_MIN_PX`; a statement-colour guard; a coverage build of 14 synthetic scenes covering every enum value, trail and accent on and off, counts 1 and 60, the grid, the counter formats "3,219", "95%" and "224 m", cut and short scenes; the freeze diff.
- The accent-motion check (CI only): per scene, the accent-pixel bounding box across the strip, measured inside the art area only. That excludes the statement's accent word, the dark-caption highlight and the counter. It also records changed pixels per step.

## Decisions made
- The counter kind is a spec enum (`counter`, `percent`, `none`), as the writer's `overlay_kind`, not inferred from a `%`.
- A grid scene draws no ground and no actors. Its first actor only supplies the cell icon.
- Fixed particle colours: splash and bubbles in the accent, the rest in the line colour. Ripples and bubbles are outlines, and ripples lie under the subjects.
- The close shot frames the first accent actor, found by the preview: framing the first actor pushed the paint-demo rock off-screen in scene 6.
- All three videos use the D1 palette. T2 has dark captions (D2), as the plan's default.

## Tried and abandoned
- A separate verbatim-copy commit of the diagram spike: dropped. The lineage is in the module docstring instead.
- Particles as filled shapes for ripples: the preview showed solid black ovals. Changed to outlines before the freeze.

## Known risks
- Tuning was blind apart from the rough preview, which has no text, no clip, no libass borders and no bezier antialiasing. The first true look is the CI run. Any `.py` fix after CI means a new freeze commit and an updated `freeze.sha`, and the sample-65s spec must not change in that commit.
- The grid is not used in paint-demo: its scenes cite no number that suits a grid, apart from the 60 already used by the top view. The grid's look is first judged in T2 (scene 7, 95 of 100 cells). It is covered by the coverage build, but untuned. In the preview the cell icons (drops) were small.
- Surface glyphs (ship, ice panels) are small when there are several of them: four ice panels about 88 px wide and 14 px tall.
- Cost: paint-demo scenes.ass is 9,657 events and 30.7 MB (60 rocks with trails in scene 5 dominate). sample-65s is 6,172 events and 8.9 MB. Compose time is not measured yet. The plan's fallback (`\move` segments) is not built.
- `ruff check spike/toon` reports one E501 that remains after `ruff format`. ci.yml does not run on this branch.
- Locally `pytest tests/test_workflow_safety.py` cannot collect: a site-packages `tests` package shadows the repo's. `workflow_rules.directory_problems()` was run directly instead and returned no problems. actionlint is not installed locally.
- The accent check is recorded, not enforced. Scene 4 of T2 is short (5.5 s), so its strip gap stays 0.25 s.

## Next step
1. The owner pushes `spike/p3d-toon` and downloads the artifact: `gh run download <id> -D out/spike-toon`.
2. The Architect views the shots and strips, fills Results here from results.json, and the handoff alone goes to main on `docs/p3d-toon-spike`.
3. The owner gives a go or no-go from the plan's list.

## Results
Pending the CI run.

Dry run (local, fake timings 0.42 s a word):

| Video | Events | scenes.ass | Spec chars (compact scenes JSON) |
|---|---|---|---|
| T1 and T1d (paint-demo) | 9,657 | 30.67 MB | 1,426 |
| T2 (sample-65s) | 6,172 | 8.87 MB | 1,599 |

The coverage build made 14 scenes and 8,405 events. Freeze: sha 142aefcdd90f90cae8c4c93c8903e4c84d6c33aa, and the diff of `spike/toon/*.py` since then is empty.

## Docs
none. This is a throwaway spike. The docs owed at close-out and on a go are listed in `.harness/handoffs/p3d-toon-plan.md`.

## Evidence
- `python -m spike.toon.render out/spike-toon-dry --dry`: before the freeze, T1 and T1d passed and T2 failed only because its spec did not exist yet. After the sample-65s spec: all three passed and the freeze was ok with an empty diff.
- `python -m spike.toon.preview ...`: frames viewed for paint-demo (9 times, then 5 after the fixes) and sample-65s (8 times).
- `workflow_rules.directory_problems()` returned [] with spike_toon.yml present.
- No FFmpeg and no torch were run locally.
