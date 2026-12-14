# Handoff: p3g-sprites-test

## Goal
Rule on the CONTRACT_CHANGE.md that p3g-sprites raised against the locked heavy test
`tests/visuals/toon/test_sprites.py::test_decode_reads_a_real_jpeg`, and fix the test if approved.

## Status
done. The changed test is heavy, but it cannot run in CI before p3g-sprites exists (the module is a
stub), so "awaiting CI" does not apply to this ruling; the heavy run on the p3g-sprites PR is the
confirmation.

## Ruling
**Approved.** The request is correct. The test encoded `cases()["lime"]`, which is
`ellipse(420, 300, 60)`: 540 px high and 420 px wide. The p3g-sprites task notes say `decode` wraps
`flux_cf.image_size`, and that function rejects any side outside `FLUX_IMAGE_SIDE_PX = (512, 2048)`.
A `decode` that follows the contract therefore raises on the test's own input, so no correct
implementation could pass. The contract stays as it is: real sprites are Flux paint-job JPEGs, and
checking the Flux bounds at decode time is the intended guard. Only the test input changes.

## What changed (and why)
- `tests/visuals/toon/test_sprites.py`, `test_decode_reads_a_real_jpeg`: the JPEG is now built from
  its own `ellipse(420, 300, 120)` (660 x 540, both sides inside the Flux bounds) with the same
  `paint` and `soften` as the lime case. The assertions are unchanged and still hold:
  `got.shape == (h, w, 3)` uses the new h and w, the mean error bound is unaffected by size,
  `sprite.h > 400` holds (the subject is 420 px tall plus the crop pad), and `report.ok` holds:
  the opaque share drops from 0.44 to 0.28, still inside `SPRITE_OPAQUE_SHARE = (0.03, 0.75)`, and
  the subject sits 120 px from every edge, so the border check is clear.
- `cases()` and `subject()` are untouched, so every other test keeps its inputs.

## Other sprites tests checked for the same conflict
None has it. Every other test that reaches `load` (`test_acceptance`, `test_load_keys_and_crops`,
`test_load_refuses_a_failed_key`) monkeypatches `decode`, so `image_size` never runs.
`test_load_refuses_a_missing_file` fails before decoding. The other heavy test,
`test_decode_refuses_a_file_that_is_not_an_image`, expects a ToonError either way.

## Decisions made
- Keep the Flux size bound inside `decode` (the request's recommended option) instead of a second
  JPEG header reader without bounds.
- Build a separate image in the heavy test rather than enlarging `subject()`, which would shift the
  inputs of a dozen non-heavy key tests for no reason.

## Tried and abandoned
none

## Known risks
- `sprites.py` is still the contract stub here and on `task/p3g-sprites`, so the production `key`
  could not run. The spike's `key` (`spike/toon/sprites.py` at e2c22e7, which p3g-sprites ports) was
  run on the pre-JPEG pixels instead. Old lime image: ok, opaque share 0.4314, border 0, residue 0.0,
  rim ink 1.0. New image: ok, opaque share 0.2745, border 0, residue 0.0, rim ink 1.0, cropped
  sprite 426 x 306 (so `sprite.h > 400` holds). JPEG round trip effects stay unmeasured until CI.

## Next step
Re-run p3g-sprites from its handoff on top of this test change (rebase `task/p3g-sprites` on main
after this merges, and drop its CONTRACT_CHANGE.md).

## Docs
- `.harness/status.yaml`: mark p3g-sprites-test done (close-out).
- `CLAUDE.md` Status: note the ruling (approved, heavy decode test uses a 660 x 540 image) and that
  p3g-sprites resumes (close-out).
- `lessons.md`: add an entry: a locked test's inputs must satisfy every bound the contract's wrapped
  helpers enforce (here `FLUX_IMAGE_SIDE_PX` via `flux_cf.image_size`); check sizes against
  constants when writing a heavy test whose input skips the monkeypatch (close-out).

## Evidence
- `git show task/p3g-sprites:CONTRACT_CHANGE.md` read; shape confirmed: `ellipse(420, 300, 120)`
  gives (660, 540) with subject share 0.278; `FLUX_IMAGE_SIDE_PX == (512, 2048)`.
- `ruff check tests/visuals/toon/test_sprites.py`: all checks passed.
- Tests not run locally: the module under test is a stub and the changed test is heavy (CI only).
