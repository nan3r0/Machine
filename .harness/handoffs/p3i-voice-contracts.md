# Handoff: p3i-voice-contracts (Architect, Phase 3i)

## Goal
Contracts and locked tests for the Gemini voice, the reveal mark and the signature tune (task YAML
`.harness/tasks/phase3i/25_voice_contracts.yaml`), so p3i-voice, p3i-music, p3i-voice-writer and
p3i-voice-wire can be built.

## Status
partial. Session 1 rotated at about 50% context. Slice 1 is committed on `task/p3i-voice-contracts`
(not pushed): schema, constants, stubs and one test file. The locked tests for the four later tasks are
not written yet.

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

## Next step (session 2, same task)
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

## Evidence
- Local tests ran with the repo's `tests` preloaded (lessons 2026-11-27):
  `python -c "import sys,types,pytest; m=types.ModuleType('tests'); m.__path__=['tests'];
  sys.modules['tests']=m; sys.exit(pytest.main(['-q','--tb=line','-p','no:randomly']))"`. Result: 2746
  passed, 485 skipped.
- `tests/test_schema_reveal.py`: 8 passed.
- ruff on the changed files: clean. `mypy --strict` on the six changed modules: clean.
  `python tests/docs_check.py`: passed.
