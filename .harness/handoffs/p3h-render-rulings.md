# Handoff: p3h-render-rulings (Architect, rulings on p3h-render)

## Goal
Rule on p3h-render's `CONTRACT_CHANGE.md`, its open contract questions and the findings of its Gate 2 and
security reviews.

## Status
done for this branch. p3h-render itself stays open: it has the changes below to make.

## What changed (and why)
Rulings, against `task/p3h-render` at f8abb7f:

1. **`test_wire.py` counts parameters: approved.** The test was out of date, not the task. It now accepts 9
   arguments, or 10 with `COMPOSE_TIMEOUT_S` last, so it passes before and after p3h-render.
2. **No CLI entry point: approved.** `shots/__main__.py` is in `paths_allowed`; a test runs the module.
3. **Captions over the figure: `ACT_GROUND = int(TOON_FIT_BOTTOM)` = 1168** (was 1400), changed here. That is
   the existing rule for subjects, TOON_SUBJECT_GAP (40 px) over a two-line caption. The proposed 24 px gap
   lets the run puffs into the captions, and the bare formula is a float, which breaks `range` in the skyline.
   Over 6 poses the figure spans y 480 to 1205 (safe zone from 288, captions from 1208). No figure scale or
   caption move: the size is the one the owner approved. The road dash now falls inside the caption band, so
   it moves below it.
4. **Street sky: now, without `Ctx`.** `Picture.back` may be partly opaque already, so the street leaves its
   sky clear and `look.compose` shows the plan's setting there. It removes code; `types.py` is unchanged.
5. **Critic misses dates and numbers: burn them in.** `jpeg(frame, over, t)` burns the shot texts with FFmpeg,
   which already runs there. Telling the critic about the text was rejected: it could then not see text that is
   cut off or misplaced. `critic.py` is unchanged. Captions are not burned.
6. **JPEG over the cap: quality steps.** `CRITIC_FRAME_JPEG_QUALITIES` (4, 8, 16, 31) replaces
   `CRITIC_FRAME_JPEG_QUALITY`; only a JPEG that is too big is made again.
7. **Process pool: ProcessPoolExecutor approved instead of `imap`, but frames go through files.** The Gate 2
   hang is real: under WSL (Python 3.12.3), killing workers that send 8 MB results hung `shutdown` in 10 of 15
   tries, its manager thread stuck in `recv`; with 100 byte results 0 of 15. Workers write to a
   TemporaryDirectory and return the name. The test measures the largest message on the pipe (at most 4096
   bytes), so it needs no timing and also fails on Windows. `pool.submit` errors become the ToonError too.
8. **Ink-dark sprite edge: confirmed, p3h-render owns it.** `sprites.key` raises ToonError when there is no
   background. Today it is `ValueError: cannot convert float NaN to integer`.
9. **Parse error on one line: confirmed, p3h-render owns it.** A field name with a newline printed a line that
   starts with `::error::`.
10. **For p3h-workflow-a**, whose YAML another branch is changing, so it was not edited here:
    - a short `timeout-minutes` on `frames` and `frames-final`;
    - only scripts that pass `validate.problems` reach them;
    - a fresh OUT_DIR per job, so stale frames cannot be judged;
    - a frame cap (`-frames:v 1`) and an output cap on the sprite decode (`toon/sprites.py` 69 to 81), which is
      outside that task's paths today;
    - from ruling 5: these jobs need FFmpeg with libass and `assets/fonts`, and run from the repo root.

Files: `pipeline/constants.py`, docstrings and the `jpeg` signature in `shots/__init__.py`, `13_render.yaml`,
`test_wire.py`, `test_act.py`, `test_render.py`, new `tests/visuals/toon/test_sprites_ink_edge.py`, `lessons.md`.

## Decisions made
- `test_act.py` no longer asks for an opaque street sky, only for the street from the ground down and the lab
  all over, so it passes before and after p3h-render.
- Tests that need p3h-render code sit in files that task owns, so they skip on main until it is active or done.

## Tried and abandoned
- A road dash left where it was: stills show it running behind the caption text.

## Known risks
- The text burn and real JPEG sizes have never run: both heavy tests wait for CI on p3h-render's PR.
- Frame files add about 16 GB of short-lived writes for a 65 s video, at most about 66 MB at a time. The effect
  on the render budget is not measured.
- The pool tests ran on Windows only (WSL has no numpy); CI is their first Linux run.

## Next step
Merge this, then p3h-render rebases, keeps main's docstrings and signatures in `shots/__init__.py`, deletes
`CONTRACT_CHANGE.md` and follows the "Architect rulings" in `13_render.yaml`. Gate 2, the security review and
visual QA of the act shot run again on the new diff.

## Docs
- `.harness/backlog.md` row "p3h-act review: captions ...": closed by p3h-render (close-out).
- spec.md render section, `architecture.md` 1b: as listed in p3h-render's handoff (close-out).

## Evidence
- This branch: `ruff check .` clean, `mypy --strict pipeline/` no issues in 58 files, `tests/docs_check.py`
  passed. Full `pytest`: 3124 passed, 277 skipped (heavy, and tests of tasks not marked done, `test_render.py`
  and `test_sprites_ink_edge.py` among them). `test_act.py` with `LOOM_TASK=p3h-act`: 11 passed.
- New tests against f8abb7f with this branch's tests and constants: 12 failed, 30 passed, 2 skipped (heavy). One
  failure was a mistake in the test (dates in JSON); corrected, it still fails there, for the right reason.
  With `ACT_GROUND` back at 1400 all 6 caption tests fail.
- The failed-drawer and dead-worker tests already pass at f8abb7f on Windows; they guard the behaviour, and the
  pipe-size test is the one that catches the hang.
- With an uncommitted scratch fix in the same tree: `test_render.py`, `test_sprites_ink_edge.py`,
  `test_sprites.py` and `test_render_one_shots.py` 79 passed, 4 skipped (heavy); `test_act.py` 11 passed; mypy
  clean in 59 files. Six act stills on both stages were looked at with the caption band marked.
