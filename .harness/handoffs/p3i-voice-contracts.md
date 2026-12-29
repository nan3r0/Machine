# Handoff: p3i-voice-contracts (Architect, Phase 3i)

## Goal
Contracts and locked tests for the Gemini voice, the reveal mark and the signature tune (task YAML
`.harness/tasks/phase3i/25_voice_contracts.yaml`), so p3i-voice, p3i-music, p3i-voice-writer and
p3i-voice-wire can be built.

## Status
partial. Session 3 rotated at about 50% context. On `task/p3i-voice-contracts`, not pushed:
- Session 1: schema, constants, stubs, `tests/test_schema_reveal.py`.
- Session 2 (three commits): the `retired_by` marker, the QA contract, fixes to the `cue` and
  `lengthen_tags` contracts, every p3i-voice test and fixture, and the golden tune fixture.
- Session 3 (two commits): the p3i-music tests (proven) and the p3i-voice-writer tests (not yet proven).
- Still to do: see "Next step (session 4)".

## Session 3

### What changed
- `tests/render/test_music.py` (p3i-music): `test_acceptance` runs the golden fixture through
  `music.tune` (cued and plain, strided, atol 1e-6), then one `cue`. Cue cases: a question then the
  reveal; a question after the reveal is ignored; no question gives `r - MUSIC_BUILD_S`; a question
  right before the reveal falls back the same way; the fallback floors at 0; no reveal mark gives None
  even with long pauses. Also the 0.5 peak and the length, silence between the cut and the chord,
  `write` (16-bit stereo, samples * 32767), the `mix` argument list (every `MUSIC_*` number,
  `normalize=0`, no shell, a finite timeout), a failed mix (exit 1, timeout, missing FFmpeg) raising
  RuntimeError with no `out` left, and a heavy test that the real mix is as long as the voice.
- `tests/render/test_qa_audio.py` (p3i-music): the loudness check at its edges, a None loudness fails,
  the loudness is reported, `measure` runs silencedetect on the voice (never the video) and the
  loudness pass as `compose.build_measure_args(video)` with `-vn` before `-af`, a silence still open at
  the end counts to the end of the voice (the fake gives the voice a different length than the video),
  unreadable loudness fails the report, and a heavy test where the tune fills the video but the voice
  has a 3 s gap.
- `tests/script/test_reveal.py` (p3i-voice-writer). The contract is its docstring, because validate.py,
  generate.py and batch.py are outside this task's paths:
  - `validate.predicted_seconds(script)` takes the Script: 0.232 x syllables + 1.2 x pause points.
  - `problems` refuses an ellipsis in the hook, a narration or the loop line, and a reveal with no
    question before it (the hook counts).
  - New scripts only: `validate.reveal_problem` ("reveal: no scene is marked") and the new
    `loop_line_problem` (a complete sentence; an ellipsis end is a problem).
  - The writer reads an optional `reveal` per answer scene, keeps an unfinished loop line, and its
    prompt asks for the reveal, a complete loop sentence, no ellipses and a hook that never names the
    answer. The batch flags both new-script rules with scene None.
  - queue/approved/: every script's spoken words are pinned by count and a hash (ellipses taken out),
    antikythera-mechanism must carry one reveal and pass, and blood-falls may fail only on length.

### Decisions made (session 3)
- The new loop rule flags instead of refusing in the writer. The shared writer fixtures
  (`test_generate.answer`, `test_batch.writer_answer`) end the loop line with a comma for today's rule,
  so a refusal under the new rule would break every writer and batch test at once. A flag also costs no
  writer request, the same reasoning as the hook cap. Tell the owner: with one review on the final
  video, a flagged loop line reaches the video unless the owner reads the scripts PR.
- The reveal-without-question rule is a refusal in `problems`, not a flag, so `music.cue`'s no-question
  branch is reached only by a script that skips validation. It stays, because `cue` is pure.
- Approved scripts' words are pinned by hash, so the task can swap an ellipsis for a comma or a full
  stop but not change a word. sample-65s has no ellipsis and already ends its loop line with a full
  stop, so it needs no change.

### Known risks (session 3)
- Not yet checked: which old tests break once validate, generate and batch follow the new contract.
  Likely: `tests/script/test_loop_hook.py` (old loop rule, writer refusal, batch retry), the batch tests
  that assert exact flag lines (every batch script now gets a reveal and a loop flag), and
  `tests/script/test_validate_length.py` and the heavy `tests/voice/test_kokoro_pauses.py` case that call
  `predicted_seconds(text)`.
- Predicted under the new model (before reveal marks): linear-b 62.4 s and mechanical-turk 62.3 s sit
  just inside; blood-falls 59.2 s is out.

## Session 2

### What changed
- `tests/conftest.py`: a `retired_by("<task>")` marker. It skips a test that pins today's behaviour
  once that task is done or is LOOM_TASK, and a task id that does not exist fails the run. New test
  files go under a task's `tests:` as before; this marker is only for cases inside older mixed files.
- QA contract, for p3i-music (`pipeline/render/qa.py`, `schema.QAFailure`):
  - `VideoStats.loudness_lufs: float | None = None` and a new check name, `"loudness"`.
  - Silence moves to the voice wav. Loudness is one loudnorm pass on the video, reusing
    `compose.build_measure_args` with `-vn` and `compose.parse_loudnorm_json`.
  - `evaluate` leaves a None out of `measured`, because the report's pydantic model refuses None.
  - The old QA fakes (`test_qa_exact.py`, `test_render_constants.py`) now print the real
    `loudnorm_pass1.log` after the silencedetect log, so they still pass after p3i-music.
  - The `GOOD` stats carry `loudness_lufs=LOUDNESS_LUFS`.
  - Four tests that pin silence measured on the video are marked `retired_by("p3i-music")`:
    `test_qa.py::test_acceptance`, `test_measure_reads_the_video`, and in `test_qa_exact.py`,
    `test_measure_reads_probe_and_silence_output` and `test_silence_still_open_at_the_end_counts_to_the_end`.
    Their new versions belong in `tests/render/test_qa_audio.py`.
- `music.cue`: when the question ends right before the reveal, the build-up would start after the cut.
  The contract now falls back to `max(r - MUSIC_BUILD_S, 0)` in that case. `signature.py` silently drew
  no build-up there.
- `gemini_tts.lengthen_tags`: the contract now uses the whole quiet run that overlaps the gap most, and
  inserts silence at the middle of the part inside the gap. Run 52527901068 shows the aligner stretching
  words into the quiet: the linear-b hook run is 1.02 s, but only 0.75 s of it lies inside the gap.
- `gemini_tts.synthesize`: the FFmpeg call shape is pinned (temp wav after `-i`, `-af atempo=1.25`,
  output last, `subprocess.run` with a timeout). The output keeps the answer's rate. The error names
  both estimates, each to 0.1 s.
- `align.heard_problems`: the contract is pinned to `validate.number_words`, `"%"` read as `"percent"`,
  and difflib opcodes: an insert is added, a delete is skipped, and a replace counts as changed. A
  throwaway run on the real transcripts made `HEARD_MAX_CHANGED_SHARE` 0.05 (linear-b: 5 of 148,
  because "Kober" and "Ventris" were each misheard twice). The throwaway is removed.
- New tests:
  - `tests/script/test_gemini_audio.py` (p3i-voice): the request body and headers, the last audio part,
    the retry after `TTS_REQUEST_GAP_S`, no retry on a daily 429 or a 4xx, the bad shapes, the key kept
    out of messages, one log line per attempt, and `generate_json` keeping its own 10 s wait.
  - `tests/voice/test_gemini_tts.py` (p3i-voice): `tts_text`, `estimated_seconds` and `cut_quiet`. The
    retake cases: kept; under 62 s raw but inside on the estimate; outside then inside; outside twice
    (red, no file). Every failure is VoiceError with no file. Then `check_wav`, `lengthen_tags` (three
    synthetic cases and the real antikythera hook), and a heavy acceptance with real FFmpeg.
  - `tests/voice/test_heard.py` (p3i-voice): four real takes pass, the antikythera take fails on "thirty",
    plus small cases.
  - `tests/voice_kit.py`: shared builders. `tests/test_schema_reveal.py` now uses it.
- Fixtures, each with a README saying what is real:
  - `tests/fixtures/voice/`: `tts_answer.json` (rebuilt shape, real audio and usage), `hook.wav`,
    `hook_words.json` and `heard.json`.
  - `tests/fixtures/music/golden.npz`: `signature.py` for cue (12.0, 20.35, 20.95) and with no cue, at
    30 s, every 97th frame.

### Decisions made (session 2)
- Old QA tests are kept passing through the change, not retired, wherever a fake can serve both
  versions. Only the four tests that measure silence on the video are retired.
- The tags are still lengthened in the render, not the voice job (session 1's reasoning). The owner
  should know this departs slightly from what they asked for: the retake is decided on an estimate, so a
  borderline take can pass the voice job and then fail the exact 62 to 90 s check in the render, with no
  second voicing. A red run there costs no extra request.

### Tried and abandoned (session 2)
- An ebur128 log fixture for the loudness check. Reusing the compose loudnorm helpers with the real
  `loudnorm_pass1.log` is less code. `tests/fixtures/ffmpeg/ebur128.log` was written by hand and is
  left untracked: the session may not delete files. Delete it.
- `HEARD_MAX_CHANGED_SHARE` at 0.03. The real linear-b take fails at that share.

## What changed
- `pipeline/schema.py`: `Scene.reveal: bool = False`, refused when more than one scene has it or when the
  first scene has it. Older files parse unchanged. `Script.pause_points()` is built here, not stubbed:
  word indices after the hook, after each question, and before the reveal scene, deduplicated, never the
  last word. The TTS text, the length model and the pause lengthening all read it, and they belong to
  three tasks with no shared paths, so one definition avoids three copies.
- `pipeline/constants.py`: a new "Gemini voice" block beside the Kokoro numbers, which are unchanged:
  `TTS_MODEL`, `TTS_VOICE`, `TTS_STYLE` (the spike's), `TTS_TEMPO`, `TTS_PAUSE_TAG`, `TTS_TIMEOUT_S`,
  `TTS_REQUEST_GAP_S` 21, `TTS_MAX_TAKES` 2, `TTS_MAX_REQUESTS` 4, `TTS_QUIET_DB` -38,
  `TTS_QUIET_BLOCK_S`, `TTS_CUT_S` 1.15, `TTS_TAG_GIVES_S` 0.78, `TTS_TAG_PAUSE_S` 1.2,
  `TTS_SECONDS_PER_SYLLABLE` 0.232, `TTS_AIM_SYLLABLES` 300, `HEARD_MAX_CHANGED_SHARE` 0.03. A music block:
  `MUSIC_SAMPLE_RATE`, `MUSIC_CUT_LEAD_S` 0.65, `MUSIC_RESUME_LEAD_S` 0.05, `MUSIC_BUILD_S` 8, and the mix
  numbers from docs/DESIGN.md "Music".
- Stubs, each with its contract docstring: `pipeline/voice/gemini_tts.py` (`VoiceError`, `tts_text`,
  `cut_quiet`, `estimated_seconds`, `synthesize`, `lengthen_tags`, `check_wav`),
  `pipeline/voice/__main__.py` (`main`), `pipeline/render/music.py` (`Cue`, `cue`, `tune`, `write`,
  `mix`), `gemini.speak`, `align.heard_problems` and `align.transcribe`.
- `tests/test_schema_reveal.py`: the reveal rules and `pause_points`. It runs at once because the code is
  in place.

## Decisions made
- **The tag pauses are lengthened in the render, not in the voice job.** The voice job has no torch, so
  it has no word timings. It cannot tell a tag's quiet (0.59 to 1.06 s) from a plain sentence end (up to
  0.91 s), and guessing from pause lengths is what lessons 2026-12-27 and 2026-12-29 forbid. So:
  - The voice job runs TTS, tempo and the cut.
  - It decides a retake on `estimated_seconds` = length + tags x (1.2 - 0.78).
  - The keyless render aligns, then `gemini_tts.lengthen_tags` sets each tag's measured quiet to 1.2 s
    and moves the later word timings.
  - p3i-voice-wire then checks the exact length against 62 to 90 s.
  This is still what the owner asked for (each tag at 1.2 s, counted that way). Only the job that does
  it moves. Known gap: a take can pass the estimate and still fail the exact check. That run fails red
  and needs no extra request.
- The retake rule: at most 2 takes. Each take is one request plus one retry, so at most 4 requests a
  video. Every repeat waits `TTS_REQUEST_GAP_S` after the request before it.
- `gemini.speak` locks the request the spike measured. It sends no `Api-Revision` header, because the
  spike sent none.
- Heard words: any word added or skipped is a problem. Changed words are allowed up to 3% of the
  script's words, and a run of words whose letters join ("sea water") counts as the same word.
- Length model: seconds = 0.232 x syllables + 1.2 x tags. The bounds, which validate computes, are:
  - 1 tag: 263 to 382 syllables
  - 2 tags: 257 to 377
  - 3 tags: 252 to 372
  - 4 tags: 247 to 367

  Predicted with these: blood-falls (245, 2 tags) is still short at about 59 s. mechanical-turk and
  linear-b move just inside.

## Tried and abandoned
- Lengthening the tags in the voice job by taking the N longest quiet runs. The measured tag pauses
  overlap plain sentence ends, so that would be a guess from timing.

## Known risks
- The TTS answer's raw JSON was never saved: `sample.py` kept only the decoded audio and `usage`. The
  fixture for `speak` must be rebuilt from the fields `sample.py` parses, labelled as rebuilt, with no
  other fields locked.
- G2 renders antikythera, whose unfinished last line made the voice add "30". The heard-words check is
  meant to fail exactly that, so G2 may go red until the loop line is reworded (p3i-voice-writer, new loop
  rule). Tell the owner.
- `GEMINI_RETRY_WAIT_S` (10 s) is hardcoded in `_send_with_one_retry`. `speak` needs 21 s, so p3i-voice
  gives that helper a wait parameter.

## Next step (session 4)
Do these first. A review at the end of session 3 raised them:
- a. Reverse the "flag, don't refuse" decision for the loop line (Decisions, session 3). Nobody may read a
  flag when the only review is of the finished video. An unfinished loop line is also what made the TTS
  add "30", so a flagged script can lead to a red voice run that spends TTS quota. Instead:
  - Make the loop line in the shared fixtures (`test_generate.answer`, `test_batch.writer_answer`) depend
    on whether p3i-voice-writer is active: a full stop when it is, today's comma otherwise.
  - In `test_reveal.py`, replace `test_the_writer_keeps_an_unfinished_loop_line` with a refusal case and
    a retry case.
  - Drop the loop_line half of the batch flag test, and fix the docstring.
  - The missing reveal stays a flag.
- b. Owner question for the handoff: may p3i-voice-writer reword antikythera's loop line before G2? It
  is unfinished, and the voice added "30" there. Session 3 already took the loop line out of the
  spoken-words hash so the rewording is possible.
- c. `test_reveal.py` reads the real `queue/approved/`, so a scratch copy proves nothing. Edit in place
  and restore, or use a scratch worktree. validate.py, generate.py, batch.py and most queue files are
  outside this task's `paths_allowed`, so check whether the lock hook blocks a throwaway edit there
  before planning on one.
- d. Rerun the music proof. Session 3 refactored `test_music.py` and `test_qa_audio.py` for line length
  after the 27 passes.
- e. The real-FFmpeg mix test has never run. FFmpeg's `alimiter` has `level` (auto level) on by
  default, which can push peaks past `MUSIC_LIMIT`. Compare with the chain in docs/DESIGN.md "Music"
  and pin `level=0` in the `mix` contract and test if it matters. The `mix` contract also does not
  state the output's rate or channels (mono 24 kHz voice, stereo 48 kHz tune): decide them and pin.

Then, in order, a commit after each slice:
1. Prove `tests/script/test_reveal.py` against a throwaway: new validate, generate and batch code,
   the ellipses replaced and a reveal set in a scratch copy of the approved scripts. Run the whole
   suite against that throwaway and mark every old test it breaks `retired_by("p3i-voice-writer")`
   (see Known risks, session 3). Restore the stubs with `git checkout --` after `git status`.
2. p3i-voice-wire tests, item 3 of the session 3 list below. Before adding `(render.yml, voice)`, read
   how `SECRET_JOBS` is compared. The owner said yes on 2026-12-29: the voice job may hold
   `GEMINI_API_KEY`, and render stays keyless.
3. Item 4 below, the `python -m pipeline.voice` tests. sample-65s passes both length models (Kokoro
   83.2 s, Gemini 74.3 s), so use it.
4. Item 5 below, the proof of the p3i-voice tests other than heard.
5. Item 6 below, then finish this handoff. Also delete the untracked `tests/fixtures/ffmpeg/ebur128.log`
   (sessions may not delete files; ask the owner if still so).

Proof commands, since Bash takes no env prefix:
`python -c "import os,sys,types,pytest; os.environ['LOOM_TASK']='<task>'; m=types.ModuleType('tests');
m.__path__=['tests']; sys.modules['tests']=m; sys.exit(pytest.main(['-q','--tb=short','-p','no:randomly',
'<files>']))"`

## Next step (session 3, items 1 and 2 done in session 3)
Items 1, 4 (fixtures) and the p3i-voice part of item 3 below are done. The rest of the old list
still holds. In order, with a commit after each slice and a throwaway proof while it is fresh:
1. p3i-music:
   - `tests/render/test_music.py` with `test_acceptance`: the golden fixture through `music.tune`,
     then `cue`. Cue cases: a question then the reveal, no question, a question right before the reveal
     (falls back, like blood-falls), and no reveal (None).
   - `write`, and `mix`: a heavy test of the real FFmpeg call. Also a fast test of its argument list
     with the `MUSIC_*` numbers, and a check that `out` is as long as the voice.
   - `tests/render/test_qa_audio.py`: silence measured on the voice, the loudness check at its edges,
     and the unreadable-loudness case.
2. p3i-voice-writer: `tests/script/test_reveal.py`. Check `loop_line_problem` callers first: if any
   file in `queue/approved/` fails the new loop rule, the rule must flag, not refuse. Mark the Kokoro
   length and loop-line tests `retired_by("p3i-voice-writer")`. Fix any ellipses in
   `queue/approved/sample-65s.json`, words unchanged. Do not lock blood-falls as passing: it predicts
   about 59 s.
3. p3i-voice-wire:
   - `tests/test_render_one_voice.py` and `tests/test_voice_workflows.py`. Captions, board and `cue`
     must all get the lengthened timings, the mix must use the lengthened wav, and QA must get the
     lengthened voice.
   - Read how `SECRET_JOBS` is compared (equality or subset) before adding `(render.yml, voice)`.
   - Mark the `render_one` and CLI cases in `test_render_one_board.py`, `test_render_one_e2e.py` and
     `tests/visuals/board/test_render.py` as `retired_by("p3i-voice-wire")`.
   - Leave `daily_publish.yml` alone.
4. `python -m pipeline.voice` tests (p3i-voice; add them to `test_gemini_tts.py`): validate first, and
   no torch, whisper or kokoro in `sys.modules`. Use a script that passes both the Kokoro and the
   Gemini length models. Check whether sample-65s does.
5. A throwaway proof of the p3i-voice tests other than heard, as p3i-scene-contracts did. Only
   `test_heard.py` was proven this session.
6. ruff, mypy, the full suite and docs_check, then finish this handoff.

## Next step (session 2, done in part; kept for reference)
1. Gating. `tests/conftest.py` maps one test file to one task, and the last listing wins. Add one small
   helper so a test case is skipped once a named task is active. Check `skipif` uses and the
   p3i-scene-contracts handoff first.
2. Apply that gating to cases that pin today's behaviour:
   - p3i-voice-wire: the render_one and CLI cases in `tests/test_render_one_board.py`,
     `tests/test_render_one_e2e.py` and `tests/visuals/board/test_render.py`.
   - p3i-voice-writer: the Kokoro length tests and the loop-line tests.
   - p3i-music: the qa silence tests.
3. Write the new test files the YAMLs name:
   - `tests/voice/test_gemini_tts.py` with `test_acceptance`, plus `tests/voice/test_heard.py` and
     `tests/script/test_gemini_audio.py` (p3i-voice). Cases for the heard-words check: the measured rows
     from the measure handoff, where names and split compounds pass and antikythera's trailing "30" fails.
     Cases for the retake: inside, outside then inside, and outside twice (red).
   - `tests/render/test_music.py` with `test_acceptance`, and `tests/render/test_qa_audio.py` (p3i-music).
   - `tests/script/test_reveal.py` (p3i-voice-writer). It includes the new loop rule, a check that no
     file in `queue/approved/` is refused by the new loop rule, and the ellipsis and `<` `>` rule.
   - `tests/test_render_one_voice.py` and `tests/test_voice_workflows.py` (p3i-voice-wire).
     `SECRET_JOBS` gains `(render.yml, voice)` with only `GEMINI_API_KEY` (owner yes, 2026-12-29). Run
     every older workflow test against a scratch `render.yml` that has the voice job (lessons 2026-12-26).
4. Fixtures:
   - `tests/fixtures/music/golden.npz`: from `assets/music/signature.py`, fed fixed cues by patching
     `cues`, one cued case and one with no reveal, with strided samples compared to a tolerance.
   - A short committed voice wav for heavy tests.
   - The rebuilt TTS answer: a real `raw.wav` from run 52527901068's artifact, cut short. Download it with
     `gh run download`.
5. `queue/approved/sample-65s.json`: fix any ellipses, words unchanged.
6. Prove every gated test can pass against a throwaway implementation, as p3i-scene-contracts did (see
   its Evidence), then remove the throwaway.
7. Run ruff, mypy, the full suite (with the `tests` shim below) and the docs check. Finish this handoff.

## Docs
Owed, outside my paths (apply at close-out):
- spec.md:
  - The speech-rate row: 0.232 s a syllable plus 1.2 s a tag, at 1.25x.
  - The Target voice row: the pause tag, at most 2 takes and 4 requests, the heard-words check, and the
    tags lengthened in the render.
  - Section 5: the voice job holds `GEMINI_API_KEY`.
- architecture.md:
  - The voice adapter uses `gemini.speak`.
  - The tag lengthening sits in the keyless render.
  - Voice failure becomes "one retry, one retake on length, then red".
- docs/DESIGN.md "Voice and pacing": a tag gives about 0.8 s, and the render lengthens it to 1.2 s.
- PRD.md R26: the retake rule and the lengthening.
- `.harness/tasks/phase3i/26_voice.yaml` notes: `lengthen_tags` and `estimated_seconds` are in its scope,
  and `_send_with_one_retry` needs a wait parameter.
- `29_voice_wire.yaml`: render_one calls `lengthen_tags` after alignment, then checks the exact length.
- Added in session 2:
  - spec.md "Target voice" row: the heard-words share is 5% (linear-b, 5 of 148).
  - `27_music.yaml` notes: QA measures silence on the voice and loudness with the compose loudnorm
    helpers, and four old QA tests are retired by this task.
  - HARNESS.md or workflow.md, wherever test gating is described: the `retired_by` marker.
  - lessons.md, a new entry: "Measure a tolerance on the real outputs before locking it. The
    heard-words share was set from one take's count of changed words, and a real take with a
    repeated name broke it."

- Added in session 3:
  - `28_voice_writer.yaml` notes: `predicted_seconds` takes the Script, `reveal_problem` is new, and
    the new loop rule is a batch flag, not a writer refusal (the YAML still says to replace the rule
    in `_LOOP_RULES` and `loop_line_problem`, which holds).
  - spec.md validation rules: ellipses refused in spoken text, a reveal needs a question before it.
  - PRD.md R26 or the loop-line criterion: the loop line is a complete sentence, flagged on new scripts.

## Evidence
- Session 3:
  - `tests/render/test_music.py` and `tests/render/test_qa_audio.py` with LOOM_TASK=p3i-music against a
    throwaway (music.py importing `assets/music/signature.py`, qa.py measuring silence on the voice and
    loudness with the compose helpers): 27 passed, 2 heavy skipped. With the same throwaway,
    `test_qa.py`, `test_qa_exact.py` and `test_render_constants.py` passed, their four retired cases
    skipped. Stubs restored with `git checkout --`.
  - The music proof ran before a line-length refactor of both files; rerun it (session 4, item d).
  - Without LOOM_TASK, the three new files plus `test_loop_hook.py` and `test_qa.py`: 43 passed,
    82 skipped, so they collect and skip cleanly.
  - `WORDS` hashes the hook and scenes only, and the queue tests pin only the eight ids listed, so a
    newly approved script is not refused.
  - `test_reveal.py` helpers checked by hand: every approved script matches its pinned hash; the
    `predicted_for` scripts land at 61.52, 62.45, 89.59 and 90.52 s under the new model. Not yet proven
    against an implementation.
  - `ruff check` on the three new files: clean. The full suite, mypy and docs_check were not run this
    session.
- Session 2:
  - Full suite without LOOM_TASK, with the `tests` shim: 2746 passed, 546 skipped, 0 failed. The pass
    count is the same as session 1, so the new files skip and nothing old broke.
  - `tests/render`, `tests/test_render_one.py` and `tests/test_schema_reveal.py`: 156 passed, 6 skipped.
  - `tests/voice/test_heard.py` with LOOM_TASK=p3i-voice against the throwaway: 11 passed.
  - `ruff check tests pipeline` and `mypy --strict pipeline/` (66 files): clean.
    `python tests/docs_check.py`: passed. `.harness/tests`: 90 passed.
  - Tag gaps were checked on all six `result.json` of run 52527901068, downloaded with
    `gh run download`.
- Session 1: local tests ran with the repo's `tests` preloaded (lessons 2026-11-27):
  `python -c "import sys,types,pytest; m=types.ModuleType('tests'); m.__path__=['tests'];
  sys.modules['tests']=m; sys.exit(pytest.main(['-q','--tb=line','-p','no:randomly']))"`. Result: 2746
  passed, 485 skipped.
- `tests/test_schema_reveal.py`: 8 passed.
- ruff on the changed files: clean. `mypy --strict` on the six changed modules: clean.
  `python tests/docs_check.py`: passed.
