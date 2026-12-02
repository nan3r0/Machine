# Handoff: p3c-overlays

## Goal
Implement `pipeline/visuals/overlays.py` (counter, timer, percent as libass events, no box, no ring) against the locked `tests/visuals/test_overlays.py`.

## Status
done for code (Gate 1 below). Visual QA of the real frames is still owed (look, halo, fades); no heavy test covers it.

## What changed (and why)
- `pipeline/visuals/overlays.py`: `count_up_events` and `overlay_events` built from ass_kit `dialogue` and `ass_colour`, label through `escape_ass_text`.
- Number: COUNTER_STEPS-step cubic ease-out, equal neighbours merged, one font size for all steps sized from the widest shown text, no wrap (`\q2`), `\move` drift up, halo as the event's own `\3c`/`\bord`/`\blur`.
- Fades are `\alpha` plus `\t` per event (a count step is shorter than the fade, so `\fad` per event would flash). Label is one event.
- Fit: a small stdlib reader of `assets/fonts/Montserrat-Bold.ttf` (cmap + hmtx) in overlays.py. Pillow is not in the approved list and `ass_kit` has no width helper; the test-side reader cannot be imported.

## Decisions made
- `\bord` uses `OVERLAY_HALO_BLUR` (8) as well, as there is no halo-border constant and I could not add one (paths_allowed). Owner or visual QA may want a separate constant.
- Number and label share one drift path span (`start + OVERLAY_DELAY_S` to `end`).
- Counter and percent regex: optional `$`, digits with commas, optional decimals, rest is the unit kept verbatim (so " m" keeps its space). Percent is not comma grouped.

## Tried and abandoned
- `\fad` per step event: restarts each step. Replaced by alpha with `\t`.
- Width guess per character (as charts.py): fails the 24 x "W" test and shrinks normal labels. Replaced by the font reader.

## Known risks
- Font reader duplicates ~40 lines of `tests/visuals/font_widths.py`. A shared helper in pipeline would need a task with wider paths.
- An event that spans both fade ramps within a step (scene shorter than 2 x OVERLAY_FADE_S) gets approximate alpha.
- Look is unverified on real frames.

## Next step
Visual QA of overlay frames; p3c-diagram reuses `count_up_events`.

## Docs
none (module docstring already matches).

## Evidence
- `tests/visuals/test_overlays.py`: 19 passed (repo tests dir preloaded as `tests`, LOOM_TASK set).
- `ruff check pipeline/visuals/overlays.py` clean; `mypy --strict pipeline/` clean.
