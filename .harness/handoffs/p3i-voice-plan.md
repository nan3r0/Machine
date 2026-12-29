# Handoff: p3i-voice-plan (Architect, Phase 3i)

## Goal
Plan the build of two things the owner has already decided (2026-12-27), and bring the docs up to date. Not
reopened here: the voice is Gemini TTS `Iapetus`, sped up 1.25x, with thinking pauses of about 1.2 s; the
signature tune (docs/DESIGN.md "Music", `assets/music/signature.py`) runs under every video, cued from the
story. Hand-made videos already use both. The pipeline does not: it still voices with Kokoro and has no
music. Both must land before gate G2.

## Status
Done: the plan below, task YAMLs 24 to 31 in `.harness/tasks/phase3i/`, edits to four existing YAMLs, and
the docs in my paths. Contracts and locked tests belong to p3i-voice-contracts.

## What changed
- New YAMLs: `24_voice_measure`, `25_voice_contracts`, `26_voice`, `27_music`, `28_voice_writer`,
  `29_voice_wire`, `30_voice_cso`, `31_retire_kokoro`.
- `17_render.yaml`: its own antikythera render is for visual QA. G2 is the render after p3i-voice-wire.
- `18_director.yaml`: also depends on p3i-voice-wire (G2 sits between them).
- `21_cso.yaml`: p3i-voice-cso covers the voice, and p3i-cso checks that its rows still hold.
- PRD.md: new R26 (voice and tune criteria), a note on R2, R25.7 completed, a risk, two decisions, and an
  owner question. PLAN.md: the changes block, the stack table, tone rules (ellipses, pauses), Workflow B
  step 2, and the risk table. workflow.md: module order and criterion map rows for R26. CLAUDE.md: the plan line.

## The plan

### Task graph
At most two tasks in parallel, and no two parallel tasks share a path.

| Wave | Tasks | Needs |
|---|---|---|
| any time | p3i-voice-measure (spike branch, never merged) | owner reads the TTS free limit |
| 7 | p3i-render; p3i-voice-contracts beside it | contracts: p3i-scene-contracts, p3i-voice-measure |
| 7b | p3i-voice, p3i-music | p3i-voice-contracts |
| 7c | p3i-voice-writer (can start beside 7b once a lane is free) | p3i-voice-contracts |
| 7d | p3i-voice-wire; then p3i-voice-cso | wire: p3i-render, p3i-voice, p3i-music, p3i-voice-writer |
| G2 | antikythera voiced by Gemini, with the tune | wire |
| 8 | p3i-director; p3i-retire-kokoro beside it | G2 |

- p3i-voice-contracts can write to `pipeline/**` and `tests/**`, like p3i-scene-contracts, so it starts
  only after p3i-scene-contracts merges.
- Beside p3i-render it must not touch `render_one.py`, `board/__init__.py` or `captions_ass.py`.
- p3i-scene-contracts may also add task files. If it takes number 25 or higher, renumber these files.

### Reveal mark
- The writer marks only the reveal: optional `Scene.reveal: bool = False`, at most one a script, never on
  the first scene, with a question before it. Older files parse unchanged.
- The pauses come from code: after the hook, after every sentence ending in `?`, and before the reveal
  scene. A separate pause mark would duplicate what code already knows.
- No marks go inside `narration`. That text feeds alignment, captions, word counts and the fact checks.
- Validation refuses `<`, `>` and ellipses in spoken text. The TTS reads `<...>` as tags, and an ellipsis
  gives a long pause in mid-sentence (owner, 2026-12-27).
- A new script with no reveal is flagged, not dropped (a drop costs writer quota). A script in
  `queue/approved/` with no reveal passes.
- A script with no mark gets the tune without the build-up and cut. Never guess the reveal from pauses:
  that is the rule `signature.py` used, and it missed (lessons 2026-12-27).
- p3i-voice-writer adds the marks to the approved scripts, antikythera first because G2 renders it, and
  changes no spoken word.
- Checked against four approved scripts: in each one the answer starts a scene, after a question in an
  earlier scene.
  - antikythera: question in scene 3, answer in scene 4 or 5.
  - clever-hans: questions in scene 3, answer in scene 5 or 6.
  - blood-falls: question in scene 3, answer in scene 4.
  - linear-b: no question at all, so it is the case with no mark.
  So a mark per scene fits, and a mark per sentence is not needed.
- Ellipses already in `queue/approved/`:
  - antikythera-mechanism: "reconstruction... of" and "puzzle... finally". This is the slow-motion line the
    owner heard.
  - linear-b: "grids... grouped".
  Because `render_one` validates first, the new rule would refuse G2's own script. p3i-voice-writer therefore
  replaces those ellipses with a comma or full stop in the same PR, words unchanged. sample-65s is locked; if
  it has any, p3i-voice-contracts fixes them.

### Voice step
Order: TTS, then atempo 1.25 on the whole track, then pauses cut back to `GAP_CAP_S`, then align the final
wav. This is the order the spike used (`spike/gemini_voice/post.py` on `spike/gemini-voice`).

- `pipeline/voice/gemini_tts.py` builds the TTS input: the narration, a pause tag at each pause point, and
  the decided style. The spike's tag is `<long pause>`. It sends one request with the same answer shape as
  the spike (interactions endpoint, model `gemini-3.8-flash-tts`, base64 audio part).
- Pauses are cut only inside measured silence, never at a time inside a word (lessons 2026-12-27).
  `check_wav` stays.
- On any error it raises VoiceError and leaves no file. There is no fallback to Kokoro.
- `script/gemini.py` gets a public audio function that reuses the retry, the per-attempt log, the
  no-redirect opener, key redaction and the daily-quota detection. That keeps one Gemini adapter instead of
  a second copy (architecture.md bars adapters from importing each other).
- Retries: one on a 5xx or a timeout, none on a daily-quota 429. That is at most 2 requests a video.
- `python -m pipeline.voice SCRIPT OUT_WAV` validates the script first and imports no torch, whisper or
  kokoro, so its job can install only a little.
- Heard-words check, `align.heard_problems`, in the keyless render.
  - Forced alignment puts every script word somewhere, so it hides a word the TTS skipped or made up. The
    spike says the same.
  - The check transcribes with the `small.en` model already cached, spells numbers the way validate does,
    and compares the words. A difference past the tolerance fails the run.
  - A rerun voices again, and TTS sampling differs from run to run.

### Length model
- Every speech-rate number in constants.py was measured on Kokoro at 0.75: `SPEECH_WPM`,
  `SPEECH_SYLLABLES_PER_MIN`, the pause values, `TARGET_*` and the word and syllable bounds. The new voice
  paces differently, and lessons 2026-11-16 and 2026-12-07 say to measure, never assume.
- p3i-voice-measure voices up to 5 approved scripts plus demo-data. That is at most 6 requests, run the way
  the voice step will run.
- It reports seconds per syllable with the spread, the pause a tag gives, transcription misses, and the
  approved scripts the new bounds would refuse.
- p3i-voice-contracts adds the new numbers as new constants beside Kokoro's. It does not overwrite them,
  because validate.py and the live weekly writer read the old ones until p3i-voice-writer switches.
  p3i-retire-kokoro then deletes the old ones. p3i-voice-contracts also clears the Kokoro length tests that
  would block the switch.
- `render_one` validates before voicing, so a refused approved script would make daily-publish fail. Those
  scripts go to the owner, who decides what happens to them.
- The writer's `SCENE_WORDS` follows from the new target. Weekly-scripts keeps writing to the Kokoro numbers
  until then.

### Tune and mix
- `pipeline/render/music.py` ports `signature.py`. The score and the instruments stay as written. A golden
  fixture, made from `signature.py` before it is deleted, shows the port gives the same samples for the same
  cues.
- The cues come from the reveal mark and the word timings: the build-up runs from the last question before
  the reveal to the reveal, then the music cuts and the vibraphone chord rings as the voice resumes.
- `music.mix` runs one FFmpeg call with argument lists: gain -8.5 dB, sidechain keyed by the voice
  (threshold 0.03, ratio 2.5, attack 20 ms, release 500 ms), amix without normalising, and a limiter at
  0.89. All of these numbers go in constants.py.
- The mix wav goes to `board.render` as its audio. `compose_toon` reads any wav, and its two loudnorm passes
  then measure the real mix, so compose stays unchanged.
- QA changes:
  - Silence is measured on `voice.wav`, because the tune would hide a dead voice in the final mix.
  - A new loudness check: `final.mp4` must be within `LOUDNESS_TOLERANCE_LU` of -14 LUFS. qa.py has no
    loudness check today.
- The score's notes stay as module data, because they are the composition. The rule that numbers live in
  constants.py covers mix and timing numbers.

### Workflows

> Review flow (2026-12-29): the workflow parts below that name `daily_publish.yml` are superseded by
> `.harness/handoffs/p3i-review-flow-plan.md`: the voice job goes in `render.yml` (p3i-voice-wire) and in the
> weekly batch (p3i-batch); `daily_publish.yml` is deleted.
- "The key in that step only" is met with a separate job. `render_one` runs as one process, so a key on the
  render step would also reach torch, FFmpeg and the decoding of untrusted images.
- New `voice` job in `render.yml` and `daily_publish.yml`.
  - It installs FFmpeg and the hashed `requirements-generate.txt` (numpy, pydantic, pyyaml), the lock the
    generate job already uses. No torch, and no pip cache in a job that holds the key.
  - Everything that can fail runs before the TTS call: install and validate.
  - `GEMINI_API_KEY` sits on the voice step only. The job uploads `voice.wav`.
- The `render` job needs `voice`, downloads the wav, runs `render_one --voice` and holds no secret.
- In daily-publish the pick moves into the voice job. The render job checks the script blob it is handed,
  so the script that was voiced is the one that gets rendered.
- A side benefit: a re-render costs no TTS quota, and heavy CI tests use a committed wav with no key.
- `tests/workflow_rules.py` SECRET_JOBS gains `(render.yml, voice)` and `(daily_publish.yml, voice)`, each
  with only `GEMINI_API_KEY`. That widens a secret allowlist, so it waits for the owner's yes.

### Security
- Security review on p3i-voice (network client, key, FFmpeg), p3i-music (FFmpeg), p3i-voice-writer (prompt)
  and p3i-voice-wire (workflows).
- p3i-voice-cso then updates the threat model:
  - the key now sits in two more workflows;
  - narration text goes to Google at publish time;
  - the TTS answer is untrusted audio that FFmpeg decodes;
  - the wav artifact passes between jobs;
  - a used-up quota denies that day's video.
- The owner signs off before daily-publish is enabled.

### Kokoro
- No runtime fallback, as the owner's fail-on-error rule says. It stays in the code until G2 has been
  rendered with the new voice, then p3i-retire-kokoro removes:
  - the module, its tests and its constants;
  - kokoro and misaki in both hashed lock files, regenerated for Linux CPython 3.12;
  - espeak-ng in both workflows, the licence row, and the Makefile if it names Kokoro.
- torch stays, because stable-ts needs it.
- This task needs the Architect role because constants.py, `tests/**` and the Makefile are locked.

## Owner
Decided, not asked again: voice, speed, pause length, style, the tune and its mix, failing on error, $0.

Only the owner can answer:
1. **The TTS free daily limit.** Read the limit of `gemini-3.8-flash-tts` on the AI Studio rate limit page,
   for the project that holds `GEMINI_API_KEY`. The spike calls worked on that key, so the model is on the
   free tier. The limit is not published, so p3i-voice-measure waits for this number. There is no payment
   method on the account, so nothing can be billed, but a low limit could cost videos.
2. **A yes to the SECRET_JOBS widening** (the "Workflows" section). It is needed before p3i-voice-contracts
   writes that test.
3. **Approved scripts the new length model refuses.** Rewrite them, drop them, or loosen the bounds. The
   list comes from p3i-voice-measure.
4. **Threat model sign-off** after p3i-voice-cso.

## Decisions made
- Only the reveal is marked; code gives the pauses.
- The key lives in a separate voice job, and the render stays keyless.
- Spoken words are checked by transcription.
- The tune is mixed into the voice before compose.
- The length model is re-measured before contracts lock any numbers.
- Kokoro is retired after G2. CSO delta right after wire, not deferred to p3i-cso.
- New speech-rate constants sit beside the old ones until the writer switches, so the live weekly run never
  mixes the two.
- `VoiceError` and `check_wav` get their own copies in `gemini_tts.py`, because `kokoro.py` is deleted later.
- The DESIGN.md rule against runs of long words becomes a writer prompt line, not a code check. A word-length
  check would need a threshold nobody has measured.
- p3i-voice-contracts names the existing locked tests that must change with each task:
  - `test_render_one_board.py` and `test_render_one_e2e.py`;
  - the `test_daily_publish_*` files;
  - `test_workflow_safety.py` and `test_workflows.py`;
  - the qa tests.
  Implementers cannot edit them.
- p3i-voice-measure's handoff reaches main on its own `plan/` branch, because the spike branch is never
  merged.

## Tried and abandoned
- Calling the TTS inside `render_one` with the key on the render step: it puts the secret beside torch and
  image decoding.
- Pause marks written by the writer: code already knows the hook end and the questions.
- Inline tags in `narration`: they would break alignment, captions and the fact checks.
- Mixing the tune inside `compose_toon`: more FFmpeg graph work, and loudnorm would need a second measuring
  graph. Mixing before compose leaves compose untouched.

## Known risks
- The TTS limit is unknown. The design spends one request a video plus one retry, and a 429 fails the run
  red.
- The TTS may ignore a pause tag or misread a number. The heard-words check catches dropped words, but not a
  weak pause. Measure pauses at the tags in p3i-voice-measure.
- The new length bounds may refuse approved scripts, which would fail daily-publish on those days.
- The tune's golden fixture pins `signature.py` as it is today. If the owner tweaks the tune before
  p3i-voice-contracts, make the fixture from the tweaked file.
- Hand-made videos use `assets/music/signature.py`, which p3i-music deletes. After that, hand use runs
  through the pipeline module.
- p3i-voice-wire is the last task before G2, and it needs three other tasks merged first, so G2 moves later
  than p3i-render.

## Next step
1. The owner reads the TTS limit and answers item 2.
2. p3i-voice-measure runs on `spike/gemini-voice`.
3. After p3i-scene-contracts merges, p3i-voice-contracts runs beside p3i-render.

## Docs
Done here:
- PRD.md: R26, the R2 note, R25.7 (already reworded at the last close-out; completed with the globe, traced
  object and named real thing rule, and the legibility size, from docs/DESIGN.md), the risk, decisions
  2026-12-27 and 2026-12-28, and the owner question.
- PLAN.md: changes block lines 12 and 13, the stack table, section 4 tone, Workflow B step 2, the risk
  table.
- workflow.md: module order and criterion map. CLAUDE.md: status.

Owed, outside my paths:
- **spec.md (p3i-scene-contracts owns it)**: the "Target voice" row gains the pause tag, one request plus
  one retry, and the heard-words check. Section 5 gets the voice job and its key. Section 7 needs no new
  dependency. At p3i-voice-contracts, re-measure the speech-rate row. At p3i-retire-kokoro, replace the
  Voice row.
- **architecture.md (p3i-scene-contracts owns it)**:
  - Lines 5 and 6: name the plan.
  - Adapters row (line 89): `voice/gemini_tts.py` uses `script/gemini.py`'s public audio function, as the
    one exception to "adapters do not import each other".
  - Voice failure (line 100): it becomes "Gemini raises; one retry on 5xx or timeout; red run".
  - Decision "Kokoro only" (line 109): superseded.
  - Weak points (line 168): the TTS limit and a network voice.
  - Workflow B: the voice job.
- **docs/DESIGN.md (p3i-scene-contracts owns it)**:
  - "Voice and pacing": not wired in yet until p3i-voice-wire; pauses at the hook, questions and the reveal
    the writer marks.
  - "Music": "until the writer marks reveals" becomes "the writer marks the reveal (`Scene.reveal`)". After
    p3i-music, the generator lives in `pipeline/render/music.py`.
- **docs/threat-model.md**: p3i-voice-cso.
- **docs/runbook.md**: at p3i-voice-wire close-out, the voice job, what a TTS quota failure looks like and
  what to do, and key rotation now covering render and daily-publish.
- **.harness/backlog.md**: at close-out, mark the rows on the Gemini voice (2026-12-27), voice task details,
  and wiring the signature tune as planned by p3i-voice-plan, and the narration slow-motion row as partly
  covered (ellipses, p3i-voice-writer).
- **.harness/handoffs/p3i-plan.md**:
  - Line 118 still says R25.7 needs rewording. It is done now.
  - Its task graph puts gate G2 straight after p3i-render. G2 now follows p3i-voice-wire.
- **.harness/status.yaml and the workflow.md status table**: add p3i-voice-plan at close-out.
- **assets/LICENSES.md**: the tune is synthesized in code, so it needs no row. Check this at p3i-music.

## Evidence
- Read: the task YAML, `p3i-plan.md`, docs/DESIGN.md, backlog, the lessons index and the relevant entries,
  `render_one.py`, `voice/kokoro.py`, `voice/align.py`, `render/compose.py`, `render/qa.py`, the voice
  constants, both workflows, `tests/workflow_rules.py` SECRET_JOBS, and the spike branch's `sample.py`,
  `post.py` and workflow.
- `python tests/docs_check.py`: passed.
- Checked against real files: the narration of antikythera, clever-hans, blood-falls and linear-b for where
  the reveal falls; ellipses in every file in `queue/approved/` (two files have them); the packages in
  `requirements-generate.txt`; espeak-ng in `ci.yml` (two lines).
- `pytest .harness/tests -q`: 90 passed. No code changed, so the main suite was not run.
