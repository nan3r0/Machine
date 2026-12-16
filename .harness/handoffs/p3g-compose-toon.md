# Handoff: p3g-compose-toon

## Goal
Implement the toon sprite layer, the toon compose with the tap knock and the plain toon captions
(wave 10 of the toon port) against their locked contracts and tests.

## Status
partial: code is complete and the light tests are green. Awaiting CI for the two heavy compose tests,
then Gate 2, the security review and visual QA. Stacked on `task/p3g-scene`, which is not merged.

## What changed (and why)
- `pipeline/visuals/toon/layer.py`: the spike's sprite layer at full size, with the water row capped
  through `effects.line_w`.
- `pipeline/render/compose.py`: `build_toon_measure_args`, `build_toon_args`, `compose_toon` and their
  private helpers. The knocks are one `aevalsrc` input mixed under the voice before loudnorm, in both
  passes. FFmpeg's stderr goes to the log file.
- `pipeline/render/captions_ass.py`: `build_toon_ass`. `build_ass` now shares a private `_build` with it,
  and `_header` and `_line_text` take the colours and y as arguments. `build_ass`'s output is unchanged.
- `build_ffmpeg_args` and `compose` are untouched.

## Decisions made
- The knock gate is `gte(t,ti)*lt(t,ti+S)`, not `between`, which includes its end; the contract's window
  is half open.
- `compose_toon` also starts a `threading.Timer` that kills FFmpeg at COMPOSE_TIMEOUT_S. The deadline
  check between frames cannot run while a write to a hung FFmpeg blocks.

- `captions_ass` has its own small `_ass_colour`. `ass_kit.ass_colour` returns `&HBBGGRR&`, and the locked
  caption tests need the `&H00BBGGRR` form.

## Tried and abandoned
none

## Known risks
- Render time: 40 full-size frames spread over the sample-65s dry build (blob sprites) took 80 ms each
  for `draw_frame` plus `straight_bytes` on the owner's machine, about 169 s for its 2120 frames before
  any encoding, against COMPOSE_TIMEOUT_S 600. CI runners are slower and the heavy test feeds a constant
  frame, so green CI does not show a full render fits. p3g-wire's first real render should time this.
- No FFmpeg has run this code. The aevalsrc quoting, the amix of a 24 kHz voice with the knock source,
  the loudness of the mix and the edge strip are proved only by the heavy tests in CI.
- The watchdog's kill of a really hung FFmpeg has no test. `test_a_slow_layer_times_out` covers the
  between-frames deadline only.
- The crack piece's placement has no locked test. Checked once by hand: at tilt 0 and drop 0, main plus
  piece covers the same pixels as the whole cracked sprite, at rot 0 and 0.3. Nothing was looked at with
  a non-zero tilt or drop.
- Visual QA (strips at each knock and shot cue) has not been done. No frames were viewed. A real toon
  render also needs p3g-wire and painted cast sprites (p3g-contracts-render, Known risks).
- `test_golden.py[paint-demo]` fails under `LOOM_TASK=p3g-scene`. That is p3g-scene's open
  `CONTRACT_CHANGE.md`; this task did not touch it or the file.

## Next step
1. Get p3g-scene ruled on and merged, then merge main into this branch.
2. Push and open a PR; confirm CI runs `test_compose_toon.py::test_acceptance` and
   `test_a_late_knock_keeps_the_head_audible` green. Both are skipped until this task counts as done or
   is the running task, so check they are not skipped.
3. Gate 2, security review (FFmpeg calls), visual QA.

## Docs
- Applied here: this handoff.
- Owed at close-out (outside paths_allowed): workflow.md wave 10 row for p3g-compose-toon
  (tests/visuals/toon/test_layer.py, tests/render/test_compose_toon.py, tests/render/test_captions_toon.py);
  spec.md section 4 for TOON_SHADOW_*, TOON_CAP_BORD and TOON_KNOCK_* if not already applied from
  p3g-contracts-render; docs/threat-model.md is for p3g-cso (new FFmpeg call fed on stdin, lavfi source
  built from tap times); CLAUDE.md Status (p3g-compose-toon merged).

## Evidence
- `LOOM_TASK=p3g-compose-toon`, preload runner (stray `tests` package, lessons 2026-11-27), the three
  locked files: 41 passed, 2 skipped (heavy, CI only).
- Same runner, full light suite (`tests` and `.harness/tests`): 2942 passed, 350 skipped. Run before a
  docstring re-wrap in captions_ass.py and the last compose.py edits (no asserts, log tail on timeouts).
- After those edits, the three locked files plus test_captions_ass.py and test_captions_exact.py:
  75 passed, 2 skipped (heavy).
- `LOOM_TASK=p3g-scene`, test_golden.py: 1 passed, 1 failed (paint-demo scene 1 frame 139 cam), the known
  failure.
- `ruff check` on the three files by path: clean. `mypy --strict pipeline/`: no issues in 46 files.
  `python tests/docs_check.py`: passed.
