# Handoff: p3h-shots-fix

## Goal
Renderer fixes after the first preview: real counts, a date ruler, a silent stickman.

## Status
partial: awaiting CI (the heavy shot tests skip locally), then Gate 2 and visual QA.

## What changed (and why)
- `posed.py`: `many` draws exactly `count` copies; over `SHOT_MANY_MAX` is a `ToonError`.
- `moving.py`: the calendar page is gone; `timeline` draws the `SHOT_RULER_*` ruler with an optional subject
  over it, and `timeline_texts` gives one still year label per stop. Years come only from
  `validate.timeline_years`; the labels are its parsed `label`, never the model's `start` or `end` strings.
- `act.py`, `act_figure.py`: no speaking mouth; the resting mouth and blink stay.

## Decisions made
- Years are white (`LOOK_RGB["text"]`), as the `many` number is.
- Line width 2 x `SHOT_LINE_PX`, ticks `SHOT_LINE_PX`, outlines half of `SHOT_LINE_PX` a side.
- A year sits `TOON_SUBJECT_GAP` under the tick ends. Two years may each be as wide as the stop distance
  minus that gap; a lone year as wide as the ruler.
- The ruler drops in with the same fall as the subject, so their spacing holds during the entrance.

## Tried and abandoned
- Preview stills from a scratch script in the temp folder: the lock hook refuses task writes outside the
  project, so none were made.

## Known risks
- No frame was looked at by eye. Gate 2 and visual QA need the stills listed in the task YAML.
- Label widths are estimated from font advances; real libass text has not been rendered.

## Next step
Push, open a PR, wait for CI, then Gate 2 and visual QA.

## Docs
- `pipeline/constants.py` (not in my paths): the comments naming the timeline page (`SHOT_LINE_PX`,
  `SHOT_FLIP_S`) are stale. `SHOT_FLIP_S` and `Ctx.words` are now unused; `20_retire.yaml` removes them.
- At close-out: workflow.md row, status.yaml id, CLAUDE.md Status.

## Evidence
- `LOOM_TASK=p3h-shots-fix pytest tests/visuals/shots`: 191 passed, 2 skipped (heavy).
- Full suite: 3510 passed, 399 skipped (heavy and other skips).
- ruff on the four files, `mypy --strict pipeline/`, `tests/docs_check.py`: clean.
- Python: the `p3h-look` worktree venv with `PYTHONPATH=.`.
