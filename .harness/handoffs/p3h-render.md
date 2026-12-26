# Handoff: p3h-render (implementer, Phase 3h wave 6)

## Goal
Render a script with `shots` through the shot library: drawer tables, windows, frames from worker processes,
critic frames, `render_one` routing and the render budget.

## Status
partial, awaiting CI. Review round 1 is done: every Architect ruling in `13_render.yaml` is implemented and
`CONTRACT_CHANGE.md` is deleted. Still open:
- heavy tests: the two JPEG tests have never run anywhere (`test_render.py::test_jpeg_burns_the_text_of_its_time_into_the_frame`,
  `test_render.py::test_jpeg_fits_a_busy_grainy_frame`), and the compose tests not on this branch.
- the visual QA run of `render.yml` with painted sprites has not been made.

BASE of the first round is `b4a2452dc11051398bce187e5c9539cc11a923f3`. Round 1: BASE2 is
`48aba49aabf313587b29d03e5d0aa6eb7a6da182`, the merge of `architect/p3h-render-rulings`; the fixes are BASE2..HEAD.
In that merge `shots/__init__.py` has the Architect's docstrings and `jpeg` signature over the old bodies, so BASE2
alone does not work. Nothing is pushed.

## What changed (and why)
- `pipeline/visuals/shots/__init__.py`: `DRAWERS`, `TEXTERS` and every function to its docstring.
  - `over.ass` and `under.ass` start with `ass_kit.header()`, which holds the Card style both texters use.
  - `jpeg` gives the piped frame the time `t`, burns the shot texts, sets the time back to 0 and scales. The timebase
    is made finer first, because raw video counts in 1/25 s. Only a JPEG over the cap is made again, at the next
    quality; a failed FFmpeg raises at once. `critic_frames` writes `over.ass` once, to a temporary folder.
  - `_frames` draws in `SHOTS_WORKERS` processes, in order. The script, windows and sprites are sent once per
    worker, so the look's sprite cache holds. A worker writes its frame to a file and returns the name; the parent
    reads and deletes it. At most 2 x `SHOTS_WORKERS` frames (about 66 MB) are drawn ahead.
  - A failed frame, a dead worker or a failed submit raises ToonError such as "beat 0 (hero) at 0.00 s: ...", for
    the first frame not delivered. A frame not done by `SHOTS_RENDER_TIMEOUT_S` raises ComposeError. The folder is
    removed last, after the workers have stopped, on every way out.
  - A script that does not parse is reported on one line, so its text cannot start a workflow command.
- `pipeline/visuals/shots/__main__.py`: new, so `python -m pipeline.visuals.shots` runs.
- `pipeline/visuals/shots/act_stage.py`: the street starts clear, so the plan's setting is its sky; the road dash is
  at `SAFE_BOTTOM_PX` + 40, under the captions; the first window row is 40 px under each roof. `act.py`: docstring.
- `pipeline/visuals/toon/sprites.py`: `key` raises ToonError when there is no background (an ink-dark edge), and `load`
  adds the cast id, as its docstring promises, so the frames CLI line says which sprite to repaint.
- `pipeline/render/compose.py`: `compose_toon(..., timeout_s=COMPOSE_TIMEOUT_S)`, used by the deadline and by the
  watchdog that kills an FFmpeg which stops reading stdin. The loudnorm pass keeps `COMPOSE_TIMEOUT_S`.
- `pipeline/render_one.py`: `shots` goes to `shots.render`, a cast alone to `toon.render`, the rest as before.
  A local named `shots` hid the imported module; it is now `painted`.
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
Handled: the Card style, worker and FFmpeg failures, the budget, captions over the act figure, the street sky, the
CLI entry point. Already true: `posed.many` draws `min(count, SHOT_MANY_MAX)` copies, and nothing in the shot path
reads `visual.data`.

## Known risks
- No real FFmpeg has run on this path. The text burn, its timing and the size of a JPEG with grain are unproven
  until the heavy tests run in CI.
- The render budget above was measured before frames went through files. The file writes (about 16 GB for 65 s) are
  not in it.
- The pool was run on Windows only; CI is its first Linux run. An error travels on the result pipe with its
  traceback: a missing sprite is about 1.7 KB against the 4,096 bytes that are safe, but a very long message could
  pass that and bring the Linux hang back.
- Visual, small: the figure's hard shadow and the run puffs' shadow reach up to about 30 px into a two-line
  caption's band, and with the setting "space" the skyline is close to the colour of the sky.

## Next step
Push and open the PR (a draft is enough), read the heavy tests, run Gate 2 and the security review again on
BASE2..HEAD, then visual QA of a `render.yml` run on blood-falls after p3h-repaint.

## Docs
None of these files is in `paths_allowed`; all are for close-out.
- `architecture.md` line 52 says a script with a `cast` goes to `toon.render`, and line 73 that `render_one.py` "will
  send" one there. Now a script with `shots` goes to `shots.render` and only a cast without shots to `toon.render`.
- `architecture.md` 1b, Phase 3h paragraph: frames travel through temporary files, and critic frames carry the dates
  and numbers but not the captions.
- spec.md, render section: the same routing.
- `.harness/backlog.md` row "p3h-act review: captions ...": closed by this task.
- workflow.md and CLAUDE.md Status: p3h-render's state.

## Evidence
Round 1, on the final code:
- `ruff check .`: clean (it does check files in this worktree: it found two long lines first).
  `mypy --strict pipeline/`: no issues in 59 files. `tests/docs_check.py`: passed.
- `test_render.py`, `test_sprites_ink_edge.py`, `test_wire.py`, `test_compose_toon.py`, `test_render_one_*.py`:
  71 passed, 6 skipped (heavy). `test_act.py` skips under `LOOM_TASK=p3h-render`; with `LOOM_TASK=p3h-act`: 11 passed.
- Full `pytest`: 3153 passed, 272 skipped (37 heavy, 136 workflow shell steps that need Linux or jq, 99 of tasks not
  marked done), 0 failed. Run before the last edit (`sprites.load` names the cast id); after it the sprite, render,
  preflight and act tests ran again.
- BASE2..HEAD against `paths_allowed`: only `CONTRACT_CHANGE.md` (deleted) and this handoff are outside the list, and
  CLAUDE.md allows both.
- Stills, uncommitted, in `out/qa/`, drawn by `frame_at` from the fixture with blob sprites and no FFmpeg, so no
  dates, numbers or captions: `act-<stage>-<setting>` (street and lab, ice and land), `act-pose-<pose>` at the critic
  time, `act-run-early` (0.4 s, space), one per other kind, and `sheet.png`. Each act still has a `-band` copy with
  y 1208 to 1440 in red. Looked at: the figure stands clear of the band in every pose, the dash is under it and the
  sky follows the setting. The lab is opaque, so its two settings look the same.

First round: uncommitted pool checks on Windows showed that a passed deadline raises ComposeError and that an FFmpeg
which stops reading stdin is killed at the timeout. Not repeated on the new code.
