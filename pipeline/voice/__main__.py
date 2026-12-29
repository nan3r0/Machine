"""`python -m pipeline.voice SCRIPT_JSON OUT_WAV` (task p3i-voice): validate the script, then
gemini_tts.synthesize it. Exit 0 with OUT_WAV written, or 1 with one line on stderr and no OUT_WAV.
Imports no torch, whisper or kokoro: it runs in the voice job, which holds the key and installs little.
Contract: signature and docstring are the Architect's.
"""


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError("p3i-voice")
