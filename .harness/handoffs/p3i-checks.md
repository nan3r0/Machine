# p3i-checks

## Goal
`pipeline/visuals/board/checks.py`: `problems(scene)` checks the owner's rules of `checks.RULES` on a built
scene (marks, boxes, letterings, camera keys; no pixels) before the first frame is drawn.

## Status
done (non-heavy). Gate 1 locally: `tests/visuals/board/test_checks.py` 28 passed; ruff and mypy --strict clean.

## What changed (and why)
- `pipeline/visuals/board/checks.py` only. Rules follow the `RULES` docstring one for one: camera, paper,
  stays, stray, date, count, figure, name, reveal.
- One pass over the frames of each thing (`_thing_problems`), so no frame's marks are kept in memory: a
  15-beat video with 12,000-point copies would otherwise hold hundreds of MB. Scenery is drawn once, at
  `scene.duration`, where it is whole; its box feeds paper, its letterings feed the name rule.
- A rule reports at most once a thing (stray, stays, count, name), so a broken drawing gives a short list
  that still names the beat and rule for the render's error.
- The done frame is the first frame more than 1 ms after cue + done (`floor(x x FPS) + 1`), as `RULES` says.

## Decisions made
- Sampling strides are module constants in `checks.py` (`STRAY_STRIDE` 3 frames, `COVER_STRIDE` 6 frames),
  not in `constants.py`: they are speed knobs, not owner numbers, and `constants.py` is outside
  `paths_allowed`. Move them if the owner wants every number there.
- The loop check uses `math.isclose` (1e-6) on x, y and zoom, not exact equality, so float error in a
  layout's key never fails a scene that meets its contract.
- A figure with no `pose` is reported as a figure problem (layout bug), not skipped.
- A channel-name lettering on a non-scenery thing is a name problem at any frame; zero name surfaces is
  allowed (RULES says "at most").

## Tried and abandoned
none (the throwaway `checks_impl.py` from p3i-scene-contracts was the starting point, rewritten to stream
frames and split by rule).

## Known risks
- Test time: `test_checks.py` takes about 170 s (about 6 s a `problems` call on the 14 s clean scene). A
  profile shows about 90 percent of it is the library drawing (`globe` 5 s, `figure` 1.8 s), called every
  frame; the checks themselves are about 1 s. A real 65 s, 15-beat scene costs about 4.5x the frames and
  more things, so `problems` may take minutes in the render job; p3i-render should time it. If it matters,
  the fix is a coarser stride for stays and count (not in this task's scope) or caching in the library.
- `stray` and the name cover test are sampled every 3 and 6 frames, so a mark that crosses a station edge
  or the name for under 0.1 or 0.2 s could pass. No contract case needs finer.
- Not run against real layout output: `test_layout.py` and `test_render.py` still skip until p3i-layout and
  p3i-render merge. The first real scene through `problems` is p3i-render's visual QA render; a problem
  there is a contract contradiction to raise in `CONTRACT_CHANGE.md`.
- `prof.out` (a cProfile dump) is left untracked in the worktree root; it is not committed.

## Next step
p3i-render (and p3i-layout in parallel) merge, then run `checks.problems` on the real antikythera scene.

## Docs
For close-out (outside `paths_allowed`): workflow.md line 383 (wave 6 row) can name
`tests/visuals/board/test_checks.py::test_acceptance` as the R25.4 and R25.7 proof for p3i-checks, and
status.yaml marks p3i-checks done. `checks.RULES` and the `problems` docstring are unchanged and still true.

## Evidence
- `.venv/Scripts/python.exe -m pytest tests/visuals/board/test_checks.py -q`: 28 passed in 168.8 s.
- `ruff check` on checks.py and test_checks.py: clean. `mypy --strict pipeline/visuals/board/checks.py`: clean.
- `python tests/docs_check.py`: passed. `pytest .harness/tests`: 90 passed.
- `tests/visuals/board/test_render.py` and `test_layout.py`: 46 skipped (await p3i-layout and p3i-render), not a pass.
