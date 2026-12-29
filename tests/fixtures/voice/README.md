# Gemini voice fixtures

From spike run 52527901068 (2026-12-29, p3i-voice-measure, artifact `gemini-voice`), the antikythera-mechanism take.

- `tts_answer.json`: rebuilt, not a saved answer. The spike kept only the decoded audio and printed `usage`, so this file has the two fields `sample.py` reads (`steps[].type == "model_output"`, `content[].type == "audio"`, base64 `data`) and the run's first `usage` line copied from its log. The audio is the first 0.5 s of the real `raw.wav` (24 kHz mono 16-bit), written again with Python's `wave`. No other field of the answer is known, so no test may rely on one.
- `hook.wav`: the first 7.5 s of the real final `voice.wav` (after atempo 1.25 and the cut), with Python's `wave`. It holds the hook "Thirty-five bronze gears. Inside a lump of rock." and its tag pause, then "In 1901, divers searched".
- `heard.json`: what `small.en` heard in each final take of that run (`result.json` `heard`, stripped), for the five scripts in `queue/approved/`. The spike sent the ellipses of antikythera-mechanism and linear-b as commas, words unchanged.
- `hook_words.json`: from the same take's `result.json`. `words` are the stable-ts timings of the words that end by 7.5 s, and `runs` are the quiet runs of `post.py` (start, length, length) that end by 7.5 s. The run at 4.235 s is the hook's tag pause (0.71 s).
