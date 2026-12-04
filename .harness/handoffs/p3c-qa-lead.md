# Handoff: p3c-qa-lead

## Goal
Phase 3c test quality review (HARNESS.md 6b) of the painted and diagram paths: flux_cf, paint, overlays, router, compose (stills and motion), validate (images, diagrams, syllables, statement check), generate, batch and diagram, using the CI reports from run 47346800257 on main (2443 passed). Focus: Flux failures and quota, image validation, the statement number check, diagram text caps, the compare one-unit rule, scene clearing, compose filter-graph arguments and batch globs.

## Status
done (read-only). The owner decides whether the proposed tests become a locked-test task.

## What changed (and why)
none (read-only review). The orchestrator added three backlog rows and marked the task done.

## Decisions made
- Coverage of the in-scope files is 87 to 100%. Lines never run: flux_cf.py 122, 124-127, 132, 139-140, 142, 186, 189-190, 192-193, 196, 204; paint.py 63-64, 95; compose.py 66-67, 179, 186, 255; overlays.py 74, 104; validate.py 80, 190; batch.py 394.
- mutmut runs with `-m "not heavy"` (pyproject.toml:61). The `no tests` ids (`_fog`, `_ripples`, `_particles`, `_iris`, `_over`) are reached only by heavy tests and were judged from coverage. The compose `_painted_graph`, `_camera_expr` 2-14, `_layer` 2-23, `build_ffmpeg_args` 22-45 and diagram `_shape`, `_steps`, `_counter`, `_percent` layout survivors are likely killed in the heavy renders, so they rank MED at most.
- `mutmut.txt` lists ids only, so survivors were mapped to functions and lines by order. Confirm every id with `mutmut show <id>` before writing its test.
- overlays `_glyph` 1-130 all survive, crash mutants included. That points to the `@cache` on `_advance_em`/`_font_tables`, or one-sided width tests. Confirm before treating it as a real gap.
- "Batch globs": batch.py has none. The globs are `paint.py:72`, `sources.py:20` and `sources.py:33`, and the weekly workflow's image copy filter (weekly_scripts.yml:287-300, already backlog row 43a).
- No survivors in `batch._statement_misses`. The validate boundary tests for DIAGRAM_TEXT_MAX_CHARS, IMAGES_PER_VIDEO and VISUAL_DATA_SCENES_MAX are exact. Scene clearing is pinned by `tests/visuals/test_router_diagram_clear.py`.
- Overlaps not proposed again: paint `_flag_line` and `main` report survivors (backlog 43b), the quota check on codes under 500 (row 39), `_iris` with zero frames at compose.py:186 (row 55), the cwd-relative test_render_one (row 57, the only flake candidate), statement number words and units (row 76).

## Tried and abandoned
none

## Known risks
- Refuted after review (see `.harness/handoffs/p3c-voice-end-plan.md`): `align.to_word_timings` clamps every word end to the voice length, so the gap below cannot open while timings come from the same wav. Original finding: MED, probable real bug. `router.plan_shots` (router.py:78, 86) keeps a last picture change when `timings[-1].end - start >= SHOT_MIN_S`; `compose._check_shots` (compose.py:74-76) measures the last shot against the wav length (compose.py:287). qa allows timings to end up to ALIGNMENT_SLACK_S (0.05 s) after the voice (qa.py:55), so a change in that window passes the router and raises ComposeError. The render goes red and that day publishes no video. Fix hint: give plan_shots the wav length, or compare against `min(timings[-1].end, voice_s)`.
- LOW. weekly_scripts.yml:132 runs `rm -rf queue/images` before paint writes `queue/images/<id>/<n>.jpg`. paint.py:52 does `mkdir(parents=True, exist_ok=True)`, so this works today, but no test covers it (every test uses an existing `tmp_path`).

## Next step
A tests-only task from the ranked list below. Rank 1 needs an owner or Architect decision first, since the fix changes code.

1. Dropped (refuted, see Known risks). Was: HIGH, router to compose shot contract (router.py:78-89, plan_shots survivors 9, 13, 16-17, 38-41). Hypothesis property: for random word counts and timings, a random set of present `<n>.jpg` files and a voice length from `timings[-1].end - 0.05` to `timings[-1].end`, `compose._check_shots(plan_shots(...), voice_s)` never raises. Fixed case: a picture change at `end - SHOT_MIN_S - 0.01` with `voice_s = end - 0.04`. Fails today.
2. HIGH, flux_cf double timeout and URLError (flux_cf.py:120-127, uncovered; `_send_with_one_retry` 46-69). A mutant there falls through to `AssertionError("unreachable")` at :132; paint catches only FluxError, so the job dies after spending calls and writes no report. Tests: `TimeoutError, TimeoutError` gives FluxError "timed out twice", 2 requests, one sleep; `URLError(TimeoutError())` then an envelope is retried once; `URLError(ConnectionRefusedError())` gives FluxError naming `ConnectionRefusedError`, 1 request, no sleep.
3. HIGH, paint into a missing images folder (paint.py:52, paint_batch 17-18). Call `paint_batch` with `images_dir = tmp_path/"queue"/"images"` not created and assert the files exist; same through `main`.
4. HIGH, `image_size` parser (flux_cf.py:179-206; 40 survivors; 186-204 uncovered), the only gate on what Flux returns. Fill bytes (FF FF) and standalone 01 or D0-D7 markers before the SOF still read the size; SOS or EOI before any SOF, a truncated SOF and a non-FF byte at a marker position raise; C3, C5-C7, C9-CB, CD-CF are read, C8 and CC skipped; exactly FLUX_IMAGE_MAX_BYTES passes and one byte more is rejected. Hypothesis fuzz over `b"\xff\xd8\xff" + binary()`: in-bounds sides or FluxError, never IndexError or struct.error. Second property: random APPn segments around a SOF of random w and h give (w, h) if in bounds, else FluxError.
5. MED, flux error text and request (`_read_error_body`, `_http_message`, `generate_image`, `_parse_answer`). Pin `Flux HTTP 401 (token refused): <body>` and no hint on 404; a 300-character body gives a 200-character excerpt; an echoed token shows `[redacted]`; a 500 with body `b"\xff\xfe"` still gives FluxError; an error body whose `read` raises OSError gives "Flux HTTP 503" with no excerpt; `Content-type` is `application/json`; `b"[" * 100000` gives FluxError; base64 with embedded junk is rejected; a body of exactly FLUX_RESPONSE_MAX_BYTES is accepted and one byte more rejected; `"code":4006` is quota, `"code": 40060` is not.
6. MED, paint flag reasons (paint.py:46-49). Assert the reasons start with "painting failed: ", "Flux daily quota used up, not painted: " and "batch image cap reached, not painted".
7. MED, painted filter-graph arithmetic without ffmpeg (compose.py:199-229). Hypothesis property over valid shots and voice_s: zoompan `d=` sum minus `overlap * (n-1)` equals `round(voice_s * FPS)`; each xfade `offset` equals the running length minus the overlap; `-map [v]` and `-map <n>:a` follow the image inputs; a shot of exactly SHOT_MIN_S is accepted. Plus `build_ffmpeg_args(shots=[...])` with no voice_s raises (line 255) and `_layer(0, 10, "smoke")` raises (line 179).
8. MED, generate caps and the generate to validate contract (`_capped_paintings`, `_capped_diagrams`, `_painting`, `_checked`). Property: for any flat writer fields, `_visual_data` output gives no visual problem in `validate.problems`. Fixed cases at IMAGE_PROMPT_MAX_CHARS and DIAGRAM_TEXT_MAX_CHARS boundaries. `_painting` 58-67 may be equivalent; confirm.
9. MED, compare one-unit rule (validate.py:215-220). Parametrize: "2 km" and "2km" match; "$5" vs "5", "5 km" vs "5 m", "5 kg" vs "5", "5 KM" vs "5 km" each give one "share one unit" problem; an invalid second value gives the format problem but no unit problem.
10. MED, overlay font widths (overlays.py:49-87). Assert `overlays._advance_em.__wrapped__(s)` matches the font_widths reference for printable ASCII, "É", "ñ", "€" and one missing glyph.
11. MED, statement cut (diagram.py:142-168). Maximality: the next word plus "..." would not fit (use `tests/visuals/font_widths.drawn_px`); property: any text of at most ON_SCREEN_TEXT_MAX_CHARS with words of at most 15 characters is never cut at either size; wrap `check_statement_lines` in `@given` over unicode words.
12. MED, `_check_visuals` messages (batch.py:236-245). Assert the exact flag text, for example "diagram text not in the cited facts: scene 2: 40; scene 5: 7", and the overlay flag on the right scene.
13. MED-LOW, `scene_spans` (router.py:101-119). Property: spans contiguous, first starts at 0, last ends at `timings[-1].end`, span k starts at its first narration word, a wrong word count raises ValueError.
14. MED-LOW, overlay count-up and fades. `_frames("counter", "1.5", 5)` keeps one decimal; "$3,219 km" keeps `$`, commas and unit; a span of exactly k * COUNTER_STEP_S gives k steps; fade-in alpha starts at &HFF& and the held one is &H00&.
15. LOW, confirm with `mutmut show` first: router `build_scenes_ass` and `diagram_lines`; diagram `_compare`, `_percent`, `_grow`; generate `rewrite_line` and `write_script` prompt text; batch `run` (approved file round-trips and ends with "\n"), `_write`, `_visual_lines`, `_script_section`, `pr_body`; paint `main` (wrong argument count gives 2 and usage; scripts read in sorted order). Out of scope (Phase 1): compose `parse_loudnorm_json`, `_wav_seconds`, `_log_partial`, `_run_ffmpeg`.

## Docs
- `.harness/backlog.md`: three rows added (the voice-end mismatch, ranks 2 to 15, the mutmut note on cached and heavy-only code).
- `.harness/status.yaml` and `workflow.md`: task marked done.
- No other doc changes.

## Evidence
Read-only. Files read: the task YAML, `p4-qa-lead.md`, `.harness/backlog.md`, pyproject.toml `[tool.mutmut]`, `flux_cf.py`, `paint.py`, `compose.py`, `overlays.py`, `router.py`, `diagram.py:56-343`, `validate.py:60-349`, `generate.py:180-277`, `batch.py:41-300`, `tests/visuals/test_flux_cf.py`, `test_paint.py`, `test_overlays.py`, `test_diagram.py:400-493`, `tests/render/test_compose_stills.py`, grep hits in weekly_scripts.yml. Reports: in-scope lines of `mutmut.txt` (1060 of 1257 survivor lines), `coverage.txt` and the zero-hit lines of `coverage.xml` from the `phase-reports` artifact of run 47346800257. The orchestrator checked router.py:76-89, compose.py:70-77, qa.py:55 and paint.py:48-53.
