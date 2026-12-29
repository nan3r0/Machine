# Handoff: p3i-voice-measure (Architect, Phase 3i)

## Goal
Measure the decided voice (Gemini `Iapetus`, 1.25x, thinking pauses) on approved scripts, so
p3i-voice-contracts can set the new length numbers. Results only; no constant is changed here.

## Status
Done. Six TTS requests, one push, one run (52527901068, 2026-12-29 13:19 to 13:22 UTC), all six answered, no
429 and no retry. Nobody has listened to these takes; everything below is measured or transcribed.

## What changed
- On `spike/gemini-voice` (156dc34, pushed once, never merged): `sample.py` voices every text of the
  new `scripts.json`, 35 s apart, no retry, stops on the first 429. `post.py` writes a `result.json` per script
  with every quiet run, the transcription and the word timings.
- On main: this file only.

## Results

### How it was run
- Order as in the plan: TTS, atempo 1.25 on the whole track, pauses cut in measured silence, alignment.
- `<long pause>` after the hook, after each question and before the reveal scene. A question right before the
  reveal gives one tag, not two. Reveal scenes were picked by hand: antikythera 6, clever-hans 7, blood-falls 5
  (counting from 1). linear-b, sample-65s and demo-data have no question before their answer, so by the plan's
  rule they have no reveal mark and only the hook tag.
- The ellipses in antikythera and linear-b were sent as commas, as p3i-voice-writer will do.
- "Pause" is a run under -38 dB of the peak, after the 1.25x. A breath ends a run, so a pause can sound a
  little longer than its number.

### Per script

| Script | Words | Syllables | Tags | Seconds | wpm | s per syllable, all | s per syllable, without tag pauses |
|---|---|---|---|---|---|---|---|
| antikythera-mechanism | 161 | 303 | 3 | 69.28 | 139 | 0.229 | 0.222 |
| sample-65s | 167 | 315 | 1 | 68.40 | 146 | 0.217 | 0.215 |
| clever-hans | 170 | 273 | 4 | 67.41 | 151 | 0.247 | 0.236 |
| demo-data | 181 | 292 | 1 | 71.90 | 151 | 0.246 | 0.243 |
| blood-falls | 149 | 245 | 2 | 68.19 | 131 | 0.278 | 0.270 |
| linear-b | 145 | 264 | 1 | **56.55** | 154 | 0.214 | 0.210 |

linear-b came out under the 62 s floor.

### Pauses

| Script | At each tag (s) | Longest other pause (s) |
|---|---|---|
| antikythera-mechanism | hook 0.71, question 0.59, reveal 0.64 | 0.66, after "assembled." |
| sample-65s | hook 0.60 | 0.71, after "heard it." |
| clever-hans | hook 0.78, question 0.70, question 0.83, reveal 0.65 | 0.91, after "entire room." |
| demo-data | hook 0.81 | 0.65, after "patiently waited." |
| blood-falls | hook 0.97, question 1.06 | 0.70, after "iron oxides." |
| linear-b | hook (a question) 1.03 | 0.83, after "hundred symbols." |

- **A tag gives 0.78 s on average (12 tags, 0.59 to 1.06), not the decided 1.2 s.** A sentence end without a tag
  gives 0.48 s on average (105 of them, up to 0.91). In three of the six takes some plain sentence end is longer
  than the shortest tag pause.
- The 12 earlier hand-edited takes agree: 75 tags, 0.70 s on average, 0.34 to 1.15 after the cap.
- No pause reached the cap, so nothing was trimmed in these six takes.

### Words heard differently
Spelling variants of the same sounds are left out (kilometers, ice quake, sea water, "Oscar Funkst", "Cober",
"Ventress", "95%").

| Script | Written | Heard |
|---|---|---|
| antikythera-mechanism | ends "And it all started with" | **an extra word after it, "30"** |
| clever-hans | "von Osten"; "Ask him to add" | "von Austin"; "Asked him to add" |
| blood-falls | "isolated for millennia" | "isolated from millennia" |
| linear-b | "a massive cache" | "the massive cache" |

- No script word was skipped. The extra word in antikythera is really in the audio: 0.6 s of silence after
  "with", then about 0.6 s of speech at normal level. The voice most likely carried the unfinished last line on
  into the hook ("Thirty-five").
- The other rows are single small words or names, so the transcriber may be at fault. The heard-words tolerance
  has to allow names (`Pfungst`, `Kober`, `Ventris` are never spelled right) and still catch one extra word
  at the end.

### Length model
`seconds = 0.232 * syllables + 0.78 * tags` (silence at the two ends is about 0.02 s). Plain sentence pauses are
inside the 0.232. All six takes together.

- Seconds per syllable without tag pauses: 0.232 pooled, standard deviation 0.022, 0.210 to 0.270.
- Seconds per syllable with everything: 0.237 pooled, 0.214 to 0.278.
- Words per minute: 145 pooled, 131 to 154.
- Error of the model on its own six takes: -5.5 to +9.8 s. The Kokoro fit was off by 4.7 s at most.

Bounds that follow for 62 to 90 s, rounded inwards (words at 0.575 words a syllable, the average of the six):

| Tags | Syllables | Words | Syllables for 65 s |
|---|---|---|---|
| 1 | 264 to 384 | 152 to 221 | 277 |
| 2 | 261 to 381 | 150 to 219 | 274 |
| 3 | 258 to 378 | 148 to 217 | 270 |
| 4 | 254 to 374 | 146 to 215 | 267 |
| 5 | 251 to 371 | 145 to 213 | 264 |

**These bounds do not guarantee the length, because the voice paces the same text differently each time.**
- blood-falls, word for word the same text: 57.8 s on 2026-12-28 with 5 tags, 68.2 s now with 2 tags. That is 18%
  longer with fewer pauses.
- Over all 18 Iapetus takes the rate without tag pauses runs from 0.190 to 0.270 s a syllable (pooled 0.218). The
  hand-edited takes are faster (0.212 pooled) than the six new ones (0.232).
- To stay inside 62 to 90 s even at the slowest and fastest rate of the six takes, a 3-tag script needs 284 to 324
  syllables. Over all 18 takes that is 315 to 325, which is too narrow to write to.

### Approved scripts against the new bounds
All eight files in `queue/approved/`. "18 takes" uses 0.218 and 0.70 s.

| Script | Syllables | Tags | Predicted | 18 takes | Measured now | Result |
|---|---|---|---|---|---|---|
| blood-falls | 245 | 2 | **58.4** | 54.9 | 68.2 | outside, too short |
| mechanical-turk | 258 | 2 | **61.4** | 57.8 | not voiced | outside, too short |
| linear-b | 264 | 1 | 62.0 | 58.4 | **56.6** | on the line; the real take is too short |
| face-on-mars | 259 | 4 | 63.2 | 59.4 | not voiced | inside, could flip |
| clever-hans | 273 | 4 | 66.4 | 62.4 | 67.4 | inside, could flip |
| perytons | 304 | 2 | 72.1 | 67.8 | not voiced | inside |
| antikythera-mechanism | 303 | 3 | 72.6 | 68.3 | 69.3 | inside |
| sample-65s | 315 | 1 | 73.8 | 69.5 | 68.4 | inside |

Outside: **blood-falls and mechanical-turk**, with linear-b on the line. Nothing is near 90 s.
"Could flip" means the fastest of the six rates puts it under 62 s.

### Quota
- One request uses 1,961 to 2,481 tokens, so 3 a minute stays under 10,000 tokens. It takes 18 to 22 s.
- 12 calls succeeded between 14:33 and 22:39 UTC on 2026-12-28 (11 runs, one of them run twice), all in one
  Pacific day. That is more than the 10 a day on the owner's screenshot. The reason is not known, so plan
  for 10.
- Today's 6 requests leave 4 until 08:00 UTC on 2026-12-30, if the limit is 10.

## Decisions made
- Clever-hans, blood-falls and linear-b were chosen because earlier takes of similar text exist to compare with.
  antikythera is G2's script and sample-65s is the longest.
- The model is fitted on the six new takes only, since they have the tags the voice step will send. The earlier takes
  use edited texts and more tags, so they only show the spread.
- Tag pauses are a separate term. Folding them into the rate would make the bounds wrong for scripts with more or
  fewer questions.
- Transcription runs before alignment, so a failed alignment cannot lose the transcript.

## Tried and abandoned
- One plain seconds-per-syllable number for everything: it hides the number of tags.
- Bounds that hold for every take seen: 315 to 325 syllables is not a range a writer can hit.

## Known risks
- Six takes are few, and blood-falls alone moves the pooled rate a lot.
- Which scene is the reveal was picked by hand; p3i-voice-writer may pick another. One tag more or less is 0.8 s.
- The cut used 1.15 s, the spike's margin under `GAP_CAP_S` (1.2 s). No pause reached it, so it changed nothing.
- The install step (apt and pip) took about 7 minutes on this run against 1 to 2 on earlier ones. The voice job
  needs a timeout that allows for that.

## Next step
For p3i-voice-contracts:
1. Set the rate, the tag pause and the bounds from the tables above.
2. Check the real length of `voice.wav` after voicing, since the prediction can miss by 10 s. A take outside 62 to
   90 s needs an answer: fail, or voice it once more.
3. Aim for scripts that come back at about 300 syllables (about 172 words), the middle of the 3-tag range that held
   for all six rates. The writer is asked for 177 words today but delivers about 80% of that, so its budget has to go up.
4. The heard-words test needs the extra word at the end of antikythera as a case.

For the owner:
1. **Pause length.** The tag gives about 0.8 s, not 1.2 s. Either accept that, or have the voice step lengthen the
   silence at each tag to 1.2 s (exact every time, about 0.4 s more a tag).
2. **blood-falls, mechanical-turk and linear-b.** Lengthen, drop, or accept a video that may run under 62 s.
3. **A take outside 62 to 90 s.** Voice it once more (one more of the 10 daily requests), or fail the run.

## Docs
- `.harness/status.yaml`, workflow.md status and the CLAUDE.md status: p3i-voice-measure done, at close-out.
- `docs/DESIGN.md` "Voice and pacing": the 1.2 s pause is not what the tag gives; update after the owner's answer.
- spec.md speech-rate row: at p3i-voice-contracts, as planned.
- lessons.md, suggested entry: the voice's length for the same text varies by up to 18%, so measure the wav and never
  trust a predicted length alone.

## Evidence
- Run 52527901068: success, artifact `gemini-voice` (raw and final wav, `result.json` per script, kept 7 days).
- Syllables from `pipeline.script.validate.syllables` on origin/main; words from `narration_text().split()`.
- Before the push: a dry run with a fake API (timeout, 503 and 429 paths) and fake alignment (passing and failing);
  `ruff check spike/gemini_voice` clean.
- Earlier takes: the 12 Iapetus runs of 2026-12-27 and 2026-12-28, measured from their artifacts with the same code.
- No pipeline code changed, so the main suite was not run.
