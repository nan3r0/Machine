# Handoff: p3h-render (implementer, Phase 3h wave 6)

## Goal
Render a script with `shots` through the shot library: drawer tables, windows, frames from worker processes,
critic frames, `render_one` routing and the render budget.

## Status
partial. The code is complete and the task's own tests pass, but:
- blocked on `CONTRACT_CHANGE.md`: `tests/visuals/toon/test_wire.py::test_render_writes_the_documents_and_composes_them`
  fails because it counts `compose_toon`'s parameters and this task must add one.
- awaiting CI: `test_render.py::test_jpeg_is_a_small_critic_frame` and the compose tests are heavy and skipped here.
- the visual QA run of `render.yml` with painted sprites has not been made.

BASE is `b4a2452dc11051398bce187e5c9539cc11a923f3` (origin/main plus `task/p3h-shots-a` and `task/p3h-shots-b`).
This task's diff is BASE..HEAD. Nothing is pushed.

## What changed (and why)
- `pipeline/visuals/shots/__init__.py`: `DRAWERS`, `TEXTERS` and every function to its docstring.
  - `over.ass` and `under.ass` start with `ass_kit.header()`, which holds the Card style both texters use.
  - `_frames` draws in `SHOTS_WORKERS` processes, in order. The script, windows and sprites are sent once per
    worker, so the look's sprite cache holds. At most 2 x `SHOTS_WORKERS` frames (about 66 MB) are drawn
    ahead, so a slow FFmpeg cannot fill the memory.
  - A failed frame or a dead worker raises ToonError such as "beat 0 (hero) at 0.00 s: ...". A frame not done
    by `SHOTS_RENDER_TIMEOUT_S` raises ComposeError. `render` closes the generator, which kills the workers.
- `pipeline/render/compose.py`: `compose_toon(..., timeout_s=COMPOSE_TIMEOUT_S)`, used by the deadline and by the
  watchdog that kills an FFmpeg which stops reading stdin. The loudnorm pass keeps `COMPOSE_TIMEOUT_S`.
- `pipeline/render_one.py`: `shots` goes to `shots.render`, a cast alone to `toon.render`, the rest as before.
- `render.yml`, `daily_publish.yml`: the render job's `timeout-minutes` 45 to 60, nothing else.

## Decisions made
- `concurrent.futures.ProcessPoolExecutor`, not `multiprocessing.Pool.imap` as the YAML notes say. `imap` has no
  limit on frames drawn ahead, and a `Pool` whose worker is killed (out of memory) waits forever.
- Workers are spawned on Linux too. A fork would copy the voice models' threads and hold FFmpeg's stdin open.
  Nothing in the code relies on spawn, but fork itself was not run.
- Critic frames are numbered from 0, as `tests/script/test_shots_job.py` reads them.

## Tried and abandoned
none

## Render budget
Measured here, one process, 1080x1920, blob sprites, seconds a frame: locate 0.8 to 1.9 (eight places), timeline
and detail 0.4, the other kinds 0.1 to 0.4. The beats of the fixture (58 s of its 63 s) take about 510 core-seconds.

| Case | Core-seconds | 4 workers, ideal |
|---|---|---|
| Fixture, runner assumed 2x slower than here | about 1,100 | about 4.5 min |
| 65 s (1,950 frames), half locate at 3 s, half at 0.9 s | 3,800 | 16 min |
| 90 s (2,700 frames), same mix | 5,265 | 22 min |

Half locate is the worst plan, because no kind repeats back to back. `SHOTS_RENDER_TIMEOUT_S` is 30 min, so the
worst case has 8 min to spare before x264's share of the same 4 cores. That margin is unproven until CI.
Job: about 5 min setup (estimate), 2 min for voice, alignment and QA (constants.py: a whole 69.6 s render step
took 125 s), 30 min frames at most, so 37 of 60 min. With the loudnorm pass also at its 10 min limit, 47.

## Carried points
Handled: the Card style, worker and FFmpeg failures, the budget. Already true: `posed.many` draws
`min(count, SHOT_MANY_MAX)` copies, and nothing in the shot path reads `visual.data`.

Not handled, outside `paths_allowed`:
- Captions over the act figure. A two-line caption covers y 1208 to 1440 (centre 1324) and the figure stands on
  1400, so it covers the coat's hem, the legs and the shoes (`out/qa/act-caption-band.png`). Proposal, in
  `pipeline/constants.py`: `ACT_GROUND = TOON_CAPTION_TOP - 24` (about 1184). The stage is drawn from
  `ACT_GROUND`, so it moves up too; the lab wall and the street need a new look.
- Street sky is always sea blue (the fixture's setting is ice). Proposal: `setting: str = "sea"` on `Ctx`
  (`shots/types.py`, locked), `stage(name, scroll, setting)` in `shots/act_stage.py`, passed by `shots/act.py`, and
  `script.shots.setting` passed to `Ctx` in `frame_at`. `test_render.py::test_acceptance` builds its own `Ctx` and
  has to pass the setting as well.
- `python -m pipeline.visuals.shots` does not run without a new `pipeline/visuals/shots/__main__.py`. Contents in
  `CONTRACT_CHANGE.md`. It blocks p3h-workflow-a's frames job.

## Known risks
- The critic does not see dates or numbers: they are ASS text, and critic frames are numpy only. A timeline beat
  reaches it as a blank calendar page (`out/qa/timeline.png`), so it may fail good plans. Architect to decide.
- No real FFmpeg has run on this path. The size of a JPEG with grain is unknown; the heavy test uses a flat frame,
  and one over `CRITIC_FRAME_MAX_BYTES` drops the whole script's critic frames.
- The process pool has no committed test (tests are locked). It was checked by an uncommitted script, below.
- `subprocess` timeouts, dead workers and cleanup were checked on Windows only.

## Next step
Architect: rule on `CONTRACT_CHANGE.md`. Then push, a CI run with the heavy tests, Gate 2, the security review
(compose.py, workflows) and visual QA of a `render.yml` run on blood-falls after p3h-repaint.

## Docs
- `architecture.md` line 52 and spec.md's render section: `render_one` sends a script with `shots` to `shots.render`,
  and only a cast without shots to `toon.render` (close-out, check against the 1b text).
- `pipeline/constants.py` line 111, comment: "render.yml's 45 minute job limit" is now 60.
- workflow.md and CLAUDE.md Status: p3h-render's state (close-out).

## Evidence
- `ruff check .`: clean. `mypy --strict pipeline/`: no issues in 58 files. `tests/docs_check.py`: passed.
- `test_render.py`, `test_render_one_shots.py`, `test_render_one_toon.py`, `test_compose_toon.py`,
  `test_render_constants.py`: 45 passed, 3 skipped (heavy).
- Full `pytest`: 3137 passed, 265 skipped, 1 failed (the `test_wire.py` test above).
- Uncommitted pool check, 2 workers: the first 6 pooled frames equal `frame_at` with alpha 255; a missing sprite and a
  killed worker each raise ToonError naming the beat; a passed deadline raises ComposeError; no child process is
  left in any case. Through the real `render`, with a Python child in place of FFmpeg: one that never reads
  stdin is killed at the timeout (12.0 s of 12), one that exits at once raises ComposeError in 1 s.
- Stills, uncommitted, in `out/qa/`: one PNG per kind at its critic time, `act-caption-band.png` (red: caption band,
  yellow: its centre, green: `ACT_GROUND`) and `sheet.png`. Blob sprites, no ASS text.
