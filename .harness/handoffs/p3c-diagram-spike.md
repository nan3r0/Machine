# Handoff: p3c-diagram-spike (Architect)

## Goal
Make a rough diagram-video render for owner gate G6 before any diagram contract or polish (`.harness/handoffs/p3c-replan-animation.md`, "Diagram scenes"). The method is Python computing every moving thing per frame and writing it as libass vector events in one `scenes.ass`, which the production `compose()` burns on a solid background. The render uses the five kinds (title, counter, percent, compare, steps) on demo-data, five variants for look and cost, and D1n if particles cost too much.

## Status
partial: the code is committed and was checked in dry mode. It is waiting for the owner push and the CI run.
- Branch `spike/p3c-diagram` is throwaway and never merged. The push runs `.github/workflows/spike_diagram.yml`.
- Nothing in Results below is measured yet. The run's `results.json` fills it in.

## What changed
- **Throwaway branch `spike/p3c-diagram` only:**
  - `spike/diagram/render.py`:
    - one module, imported from pipeline and not editing it: `ass_kit`, `captions_ass.build_ass`, `compose`, `kokoro` and `align`;
    - Kokoro and alignment are imported only on the runner;
    - `--dry` writes every `.ass` and runs the checks, with fake word timings and no FFmpeg.
  - `spike/diagram/demo.json`: one diagram key per scene of `tests/fixtures/scripts/demo-data.json`.
  - `.github/workflows/spike_diagram.yml`:
    - a copy of the spike-motion render job: pinned action SHAs, `contents: read`, no secrets and no Flux;
    - model cache key suffix `-am_liam`;
    - uploads `out/spike/` as artifact `spike`, even on failure.
- **Branch `docs/p3c-diagram-spike`:** this handoff only.

## How the spike renders
- **Voice:**
  - am_liam, lang "a", speed 0.75, sha256 from spike/p3c-voice-liam.
  - It is set at runtime on `pipeline.voice.kokoro` the way spike/p3c-voice did (provisional; G1b may change it).
  - The voice is synthesized and aligned once. Every variant reuses `voice.wav` and the word timings.
- **Scene windows:** scene 1 starts at 0 and holds the hook. Scene k starts at its first word, and the last scene holds the loop line. This is the motion spike's rule.
- **Layout** (1080 x 1920, inside the safe zone):
  - The statement sits at y 400: the scene's `on_screen_text` in bold black, last word in the accent.
  - The diagram box is x 84 to 888, y 500 to 980, above CAPTION_BAND_TOP_PX (1048).
  - Captions stay where `build_ass` puts them (y 1240).
- **Kinds per scene** (demo.json):

  | Scene | Kind | What moves |
  |---|---|---|
  | 1 | title "RACETRACK PLAYA" | The label pops in. A `\clip` underline draws in over 0.6 s. Particles drift up |
  | 2 | counter 300 "HEAVIEST STONE, KG" | A per-frame count-up over 1.5 s (ease out), and a container fill rising per frame to 75%. Particles fall into the container |
  | 3 | steps WIND? / MAGNETS? / PRANKS? | Boxes fade in one after another. Arrows draw down with an animated `\clip`. Particles flow along each arrow once it is drawn |
  | 4 | percent 40% | A 10 x 10 grid: exactly round(40) cells light in order over 1.5 s while the number counts. No particles |
  | 5 | steps THIN ICE FORMS / SUN BREAKS IT / WIND PUSHES PANELS | As scene 3 |
  | 6 | compare 2 vs 5 m a minute | Two horizontal bars grow per frame to their relative lengths (the ratio is capped at 0.2 so the small one stays visible), each with its own count-up. Particles stream along each bar, in proportion to the values |
  | 7 | title "JUST ICE" | As scene 1 |

- **Particles:**
  - There is one seeded simulation per scene, as a list of particle groups.
  - Each particle loops on a period that is a multiple of 0.5 s, and falling particles ease in like gravity.
  - The variants draw that same simulation three ways, so the only difference between them is the method:
    - **frame** (D1, D2, D3, D1p): one event per frame per group, with every particle of the group in one `\p1` path.
    - **move** (D1m): one event per particle per 0.5 s, a straight `\move` between the simulated end points. Cycle wraps land on segment boundaries, so no segment runs backwards across the box.
    - **numpy** (D1n): discs stamped into raw rgb24 frames and piped to FFmpeg. It uses compose's own argument list, with the lavfi colour source swapped for stdin and the loudnorm measure pass included. The libass layers and the captions burn on top.
- **Per-frame events:** each one is centred on its frame, spanning (k ± 0.5) / FPS. Centisecond rounding then never shows a frame twice or skips one.
- **Variants:**
  - **D1:** light palette (F4F1EA background, 1A1A1A lines, E8501E accent) with the current captions.
  - **D2:** D1 with dark captions. The `build_ass` style is rewritten to a 1A1A1A fill with outline 0, and the yellow highlight becomes the accent (yellow vanishes on off-white).
  - **D3:** teal palette (12302F background, F1E6CF lines, E3A332 accent) with the current captions.
  - **D1p:** D1 with 3 times the particles.
  - **D1m:** D1 with the move method.
  - **D1n:** runs only if D1p's measured compose seconds exceed RENDER_BUDGET_S / 2 (150 s). `results.json` records that decision under `d1n`.
- **Background:** `pipeline.constants.BACKGROUND_COLOR` is set before each compose call, because compose reads it at call time. No full-frame shape is drawn, so the cost numbers are not skewed.
- **Recorded per variant in `results.json`:**
  - compose seconds, timed around the whole `compose.compose()` call, measure pass included;
  - share of RENDER_BUDGET_S and the Dialogue event count of `scenes.ass`;
  - mp4 MB, video and audio stream seconds;
  - `sync_ok`: both streams within 2 frames of the voice;
  - a compose error or timeout, which is recorded as a measurement and does not stop the run.
- **Evidence per variant:**
  - `<tag>_shots.png`: one settled frame per scene, 0.4 s before each scene ends;
  - `<tag>_strip_counter.png`: 8 frames spread evenly across the scene 2 count-up;
  - `<tag>_strip_particles.png`: 8 consecutive frames mid scene 3, for particle flow;
  - `<tag>.mp4`.

## Results
Not measured yet. After the run, fill this table from `results.json` and view the PNGs.

| Variant | compose s | share of 300 s | events | mp4 MB | sync |
|---|---|---|---|---|---|
| D1 | | | 3639 (dry) | | |
| D2 | | | 3639 (dry) | | |
| D3 | | | 3639 (dry) | | |
| D1p | | | 3639 (dry; the same count, 3 times the path length) | | |
| D1m | | | 4249 (dry) | | |
| D1n | runs only if D1p > 150 s | | 1026 (dry; no particle events) | | |

The event counts come from the dry run, which uses fake word timings (0.42 s a word, 76.5 s). The real voice at 0.75 changes the windows, so the counts will differ somewhat.

## Label widths (measured from the font, lessons.md 2026-11-26)
- `render.py` reads Montserrat-Bold.ttf's `cmap` (format 4), `hhea` and `hmtx` with `struct`. It needs no Pillow and no new package.
- The capital mean is 0.735 em, which matches the lessons.md value, and the run asserts it to within 0.005.
- **Finding: the widest capital is W at 1.163 em, not A.** lessons.md 2026-11-26 says the widest is "A" at 0.756 em. A measures 0.766 em here, and M is 0.955.
  - So `charts._CHAR_WIDTH = 0.76` and the 0.76 em fit undersize any label heavy in W or M by up to 35%.
  - A 24-character all-caps label has room in its box only because the box is wide.
- **Fitted sizes for a 24-character all-caps label** (every kind's label box is 804 px wide, steps 764 px):
  - widest letter, 24 W: 28 px (steps 27 px), under the 30 px floor the spike set for readability;
  - mean capitals: 44 px (steps 43 px).
  - Every label is sized with the measured advances, so nothing runs past its box. The question is only how small it gets.
- **For p3c-contracts-diagram-render:** measure per-glyph advances (this parser, or a table of the 95 ASCII advances in constants). Then either accept about 27 px as the worst case, or let a label wrap to two lines.

## Decisions made
- **demo.json holds only the diagram keys,** as a list in scene order, and the script still comes from the fixture. This keeps demo-data and the schema untouched; the real data model (`visual.data.diagram`) belongs to p3c-contracts-diagram-script.
- **Scene 4's percent (40%) is derived, not cited.** demo-data cites no percent. 40% is slowest over fastest (2 / 5) from fact 6, and it sits on a scene whose narration is about the 2013 cameras. It shows the kind, not a claim the narration makes; demo.json says so.
- **The statement is per scene** (`on_screen_text`). Funcheta changes the statement every 2 to 3 s, in sync with the voice. That needs statement timing per phrase, which is a contracts question, not a look question.
- **Particles are one event per frame per group, not per particle,** in the frame method. It is the cheapest per-frame form, so D1p against D1 measures path length, and D1m against D1 measures per-frame paths against cached `\move` glyphs.
- **Compare uses horizontal bars stacked in two rows,** not side-by-side shapes. Two labels side by side would leave each one 390 px, about 21 px for a long label.
- **The source credit line** (Funcheta's "USDA, 2019: ...") is left out. The box above the caption band has no room for it.

## Tried and abandoned
- **Checking the font parse against "A = 0.756 em" from lessons.md:** A is 0.766 em, so the check moved to the capital mean of 0.735, which lessons.md also records and which matches.
- **Failing the run when the widest label's size is under 30 px:** that would have turned the push red over a finding meant for contracts, so the result is recorded as `label_fit.widest_ok` instead.

## Known risks
- **Unverified rendering.** No FFmpeg was run locally (CLAUDE.md), so libass placement has not been checked against a frame. The points to look at (lessons.md 2026-11-27) are:
  - an `\an7\pos(0,0)` drawing in absolute coordinates;
  - an `\an7\move` particle drawn from (0,0);
  - an animated `\clip` on the arrows and the underline.

  Look at the `_shots.png` first.
- **Evidence frame selection** uses `select` plus `tile`, as the motion spike did. If a strip comes out with repeated frames, add `-fps_mode passthrough` to `grab`.
- **D1n** pipes about 6 MB a frame. If it runs, its time includes the numpy work, so it is a fair total but not a libass-only number.

## Next step
1. Owner: push both branches (`git push -u origin spike/p3c-diagram docs/p3c-diagram-spike`). The spike push runs spike-diagram.
2. Orchestrator or Architect: download artifact `spike`, fill Results from `results.json`, view the PNGs, and update this handoff on `docs/p3c-diagram-spike`.
3. Owner, G6: watch the mp4s and choose:
   - the palette (D1 or D3);
   - the captions (D1 or D2);
   - the kinds to keep;
   - the particle density and method (D1, D1p, D1m or D1n);
   - one look per video, or mixing per scene.
4. After G6, delete `spike/p3c-diagram` on origin and locally.

## Docs
- **lessons.md:** correct the 2026-11-26 entry ("card text fit was guessed"). The widest Montserrat Bold capital is W at 1.163 em, not A at 0.756 em (A is 0.766), and the 0.76 em fit undersizes W- and M-heavy labels. Apply at close-out.
- **workflow.md:** mark p3c-diagram-spike done once the run is in and G6 is answered. Apply at close-out.
- **p3c-contracts-diagram-render** (task YAML or plan): measured glyph advances, not one em constant, with the 27 to 28 px worst case above. Carry it in when that task is planned.
- Nothing else.

## Evidence
- `python -m spike.diagram.render <tmp> --dry` (local, Windows, Python 3.11) passed every check:
  - each scene's events lie inside its window to within one frame;
  - no event text has a character below 0x20;
  - counters never go down and end on the exact value;
  - the percent lights exactly 40 cells;
  - item counts and the 24-character label cap hold per kind;
  - the font parse matches the capital mean.
- Dry scene windows: title 0 to 17.2 s, counter to 26.5 s, steps to 33.2 s, percent to 41.2 s, steps to 52.9 s, compare to 61.7 s, title to 76.5 s.
- D2's caption style line was checked in the dry output: `&H001A1A1A` fill, outline 0. All 181 highlights were replaced with the accent.
- `ruff check spike/`: all checks passed.
- actionlint is not installed locally. The workflow copies the spike-motion render job, with no paint job and a different cache suffix.
- Not run: FFmpeg, Kokoro, alignment (CI only).
