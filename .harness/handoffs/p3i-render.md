# p3i-render

## Goal
Fill the whiteboard renderer: `board.build`, `frame_at`, `critic_frames`, `render`, the board command
line, `captions_ass.build_board_ass`, and `render_one`'s refusal of a script with no `board`. Time
`checks.problems` and the build, and record the render wall time against `RENDER_BUDGET_S`.

## Status
partial: awaiting CI (the heavy `test_acceptance` is skipped locally) and one owner decision on the
render time (Known risks, first item). Locally: `tests/visuals/board/test_render.py` 16 passed, 1 skipped
(heavy); ruff clean; `mypy --strict` clean on `pipeline/visuals/board`, `pipeline/render`,
`pipeline/render_one.py`.

## Session 2: silent voice fix
CI failed `test_acceptance`: the dry voice wav is silent, loudnorm pass 1 printed `-inf`, and pass 2
refused `measured_I=-inf`. `compose.parse_loudnorm_json` (its only caller is `compose_toon`) now returns
an empty dict when any measured value is not finite, so `build_toon_args` runs loudnorm in one pass
without `measured_*`. Non-JSON output still raises `ComposeError`. No new test: `test_acceptance` (heavy,
CI only) is the regression test and fails without the fix. Locally: `tests/render` 141 passed, 6 skipped;
ruff and `mypy --strict` clean on `compose.py`. Docs: none beyond the line above.

## What changed (and why)
- `pipeline/visuals/board/__init__.py`: `build` (no board raises ToonError before any load; each drawn id
  loaded and traced once via `dict.fromkeys`; layout; checks; every problem on its own line in the
  ToonError), `frame_at`, `critic_frames`, `render`.
- `render` builds once in the main process before writing any file, writes `under.ass` and `over.ass`
  from `ass_kit.header()` (no events), `captions.ass` from `build_board_ass`, then calls
  `compose.compose_toon` with `timeout_s=SHOTS_RENDER_TIMEOUT_S` (as the old shot renderer did) and
  frames from `frames.frames`, closed on every way out with an `ExitStack`.
- `pipeline/visuals/board/__main__.py`: the command line. The no-board refusal comes before the output
  folder or `voice.wav` exists. Errors print on one line (untrusted text could otherwise start a
  workflow command).
- `pipeline/render/captions_ass.py`: `build_board_ass` through `_header` (new `size` parameter, `border`
  now a float) and `_build` with `highlight=None`, which marks no word.
- `pipeline/render_one.py`: `ScriptRejected(["no whiteboard plan (board)"])` after `validate.problems`
  and before the output folder or any step.

## Decisions made
- The frame function is a small picklable class `_Drawer`, not the `functools.partial` the docstring
  suggested. A partial of a module function has nowhere to keep the scene per worker without a module
  global that would leak between tests and renders. `_Drawer` drops its scene when pickled, so each
  worker builds once, on its first frame. Behaviour is what the docstring and the test ask for.
- `render` passes `list(timings)` to `build_board_ass` (the function takes a list).

## Tried and abandoned
- Skipping `checks.problems` in the workers (the main process already ran it). `build` takes four
  arguments and the locked test needs the worker to go through `board.build`, so the only way is a
  module flag, a hidden side effect. Left to the owner (below).
- A timing script under `.harness/reviews/` and then the scratchpad: the lock hook blocks both for this
  task, so the timing ran as `python -c` and the numbers are below.

## Known risks
- **Render time is far over `RENDER_BUDGET_S` (300 s).** Measured on this PC (the Windows dev machine,
  single process) on the antikythera fixture, dry timings, 68.1 s, 2044 frames, 161 words:
  load and trace 3.3 s, layout 0.9 s, **`checks.problems` 222.3 s**, so one `build` is about 226 s;
  `frame_at` 1.17 s a frame (mean of 30 spread over the video), so frames alone are 2044 x 1.17 / 4
  workers = about 600 s. Estimated render: main build 226 s, then each of 4 workers builds again
  (226 s, in parallel), then frames 600 s, about 1050 s (17.5 min). The frames deadline
  (`SHOTS_RENDER_TIMEOUT_S` 1800 s) starts after the main build, so it holds (about 830 s), but that is
  3.5 times `RENDER_BUDGET_S`. A CI runner may be faster or slower; the heavy run of `test_acceptance`
  uses `tiny` (6.4 s), so it will not show this. Two fixes, both outside my `paths_allowed`:
  (1) workers skip `checks.problems` (saves about 226 s) by a contract change to `build`/`render`;
  (2) `ink.frame` (the 1.17 s) and `checks.problems` need profiling and speeding up. The owner decides
  whether `RENDER_BUDGET_S` is meant for this look or needs raising. The antikythera render for visual
  QA still fits the job limits as it stands.
- The heavy `test_acceptance` has not run; CI is its proof. A skipped heavy test is not a pass.
- Visual QA render of antikythera is not done by me (needs CI's FFmpeg run); name the run for visual QA
  once CI is green.

## Next step
Open a draft PR so CI runs the heavy test, then dispatch the antikythera render (dry or Kokoro voice)
for visual QA and the security review of the compose path. Orchestrator to decide the render-time
follow-up task above.

## Docs
- `CLAUDE.md` Status: p3i-render merged means a script with a board can render again (the line "No video
  can be rendered until p3i-render" goes). Add the render time finding.
- `architecture.md` section 7 (weak points): `checks.problems` takes 222 s on a 68 s video and is run in
  the main process and in every worker; `frame_at` costs 1.17 s a frame.
- `workflow.md` status: p3i-render done pending CI.
- `PRD.md` R20.5 wording covers the old looks only; the whiteboard look's budget is open (above).
- `lessons.md`: a budget constant (`RENDER_BUDGET_S`) needs a heavy test on a full-length script, not
  `tiny`, or a 17 minute render passes CI unnoticed.

## Evidence
- `.venv/Scripts/python.exe -m pytest -q tests/visuals tests/test_render_one.py tests/test_render_one_e2e.py
  tests/test_render_one_board.py tests/test_render_one_validate.py tests/render`: 771 passed, 68 skipped.
- `ruff check pipeline tests`: clean. `mypy --strict` on board, render and render_one: clean.
- Timing: `python -c` over `tests/fixtures/board/antikythera-mechanism.json` with `queue/images/antikythera-mechanism`:
  numbers above, `checks.problems` found 0 problems on the real scene.
