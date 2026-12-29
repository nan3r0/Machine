"""The Gemini voice (task p3i-voice; plan .harness/handoffs/p3i-voice-plan.md, "Voice step"). Runs in the
voice job, which holds GEMINI_API_KEY and installs no torch, so it imports only numpy, the standard library
and pipeline modules that need nothing more. Contract: signatures and docstrings are the Architect's.
"""

from pathlib import Path

import numpy as np

from pipeline.schema import Script, WordTiming


class VoiceError(RuntimeError):
    """The voice could not be made. No output file is left behind. Its own copy, not kokoro's, because
    kokoro.py is deleted by p3i-retire-kokoro."""


def tts_text(script: Script) -> str:
    """The text sent to the TTS: script.narration_words joined by single spaces, with
    " " + constants.TTS_PAUSE_TAG + " " after each word of script.pause_points. Nothing else is added."""
    raise NotImplementedError("p3i-voice")


def cut_quiet(audio: np.ndarray, rate: int) -> np.ndarray:
    """Mono int16 `audio` with every quiet run (5 ms blocks, TTS_QUIET_BLOCK_S, whose peak is under
    TTS_QUIET_DB of the track's peak) longer than TTS_CUT_S cut back to TTS_CUT_S by taking samples out of
    its middle, so no sound is touched (lessons 2026-12-27). Runs no longer than that are unchanged."""
    raise NotImplementedError("p3i-voice")


def estimated_seconds(voice_s: float, tags: int) -> float:
    """The final length after the render lengthens each tag's quiet: voice_s + tags * (TTS_TAG_PAUSE_S -
    TTS_TAG_GIVES_S). The voice job has no word timings, so it decides a retake on this."""
    raise NotImplementedError("p3i-voice")


def synthesize(script: Script, out_wav: Path) -> float:
    """Voice `script` into `out_wav` (mono 16-bit PCM wav) and return its length in seconds.

    One take: gemini.speak(tts_text(script)) (one request, one retry). The answer is untrusted: it is
    parsed with stdlib `wave` first and must be a non-empty RIFF/WAVE PCM file, mono, 16-bit; anything
    else raises VoiceError before any subprocess call, so FFmpeg never sees a playlist or other format it
    would follow to local files or URLs. The checked answer is written to a temporary wav, then atempo
    TTS_TEMPO on the whole track with one subprocess.run of FFmpeg (argument list with -hide_banner
    -loglevel error, "-f" "wav" right before "-i", the temporary wav after -i, "-af"
    f"atempo={TTS_TEMPO:g}", the output wav last, a timeout), then cut_quiet. The temporary wav is
    deleted whether the take succeeds or fails. The output keeps the answer's sample rate.

    If estimated_seconds(length, len(script.pause_points())) is outside TIKTOK_SECONDS the script is
    voiced once more, TTS_REQUEST_GAP_S after the last request (time.sleep); at most TTS_MAX_TAKES
    takes and TTS_MAX_REQUESTS requests. Still outside: VoiceError naming both estimates, each to 0.1 s.

    Any failure (GeminiError, GeminiQuotaError, an answer that is not a wav, FFmpeg, check_wav) raises
    VoiceError with the cause chained and leaves no file at `out_wav`. There is no fallback voice."""
    raise NotImplementedError("p3i-voice")


def lengthen_tags(voice_wav: Path, timings: list[WordTiming], script: Script,
                  out_wav: Path) -> list[WordTiming]:
    """Runs in the keyless render, after alignment. For each of script.pause_points, take the quiet run
    (measured as cut_quiet measures them, over the whole track) that overlaps most with the gap between
    that word's end and the next word's start. The aligner often stretches word edges into the quiet
    (run 52527901068: the linear-b hook's run is 1.02 s, 0.75 s of it inside the gap), so the whole
    run counts. When the run is shorter than TTS_TAG_PAUSE_S, digital silence is inserted at the middle
    of the part of the run inside the gap until the run is that long; a longer run is unchanged. Writes
    `out_wav` and returns the timings with every word after an insertion moved by the silence inserted
    before it. Never inserts outside the gap, so never inside a word. Raises VoiceError when no quiet
    run overlaps a pause point's gap."""
    raise NotImplementedError("p3i-voice")


def check_wav(path: Path) -> float:
    """Seconds of a readable, non-silent mono wav (peak at least VOICE_MIN_PEAK); VoiceError otherwise."""
    raise NotImplementedError("p3i-voice")
