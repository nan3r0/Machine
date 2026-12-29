"""The channel's signature tune and its mix under the voice (task p3i-music; docs/DESIGN.md "Music";
plan .harness/handoffs/p3i-voice-plan.md, "Tune and mix"). A port of assets/music/signature.py: the score
and the instruments stay as written there, and tests/fixtures/music/golden.npz holds its samples for
fixed cues. Contract: signatures and docstrings are the Architect's.
"""

from pathlib import Path
from typing import NamedTuple

import numpy as np

from pipeline.schema import Script, WordTiming


class Cue(NamedTuple):
    """Seconds from the start of the voice: the build-up starts, the music stops, the chord rings."""

    build: float
    cut: float
    resume: float


def cue(script: Script, timings: list[WordTiming]) -> Cue | None:
    """None when no scene has `reveal`; never a guess from pauses (lessons 2026-12-27, 2026-12-29).
    Otherwise, with r the start of the reveal scene's first word: resume = r - MUSIC_RESUME_LEAD_S,
    cut = r - MUSIC_CUT_LEAD_S, and build = the start of the first word after the last word that ends
    a question before the reveal scene (as Script.pause_points finds questions), or
    max(r - MUSIC_BUILD_S, 0) when no question comes before it or that start is not before cut (the
    question ends right before the reveal, which would leave no build-up). `timings` are one per
    narration word, in order."""
    raise NotImplementedError("p3i-music")


def tune(seconds: float, at: Cue | None) -> np.ndarray:
    """The tune as float64 stereo samples, shape (int(MUSIC_SAMPLE_RATE * seconds), 2), peak 0.5: the
    bars, then (when `at` is given) the build-up from at.build to at.cut and the cut with the vibraphone
    chord at at.resume, then the fades. The same samples as signature.Tune for the same cues."""
    raise NotImplementedError("p3i-music")


def write(samples: np.ndarray, out: Path) -> None:
    """`samples` as a 16-bit stereo wav at MUSIC_SAMPLE_RATE (samples * 32767, as signature.save)."""
    raise NotImplementedError("p3i-music")


def mix(voice: Path, tune_wav: Path, out: Path) -> None:
    """One FFmpeg call (argument list, -hide_banner -loglevel error, "-f" "wav" right before the voice's
    "-i", so the demuxer never comes from the file's content): the tune at MUSIC_GAIN_DB,
    sidechain-compressed keyed by the voice (MUSIC_DUCK_*), mixed with the voice without normalising,
    limited at MUSIC_LIMIT with alimiter's auto level off (`level=0`: on, its default, it raises the
    whole mix toward the limit). The mono 24 kHz voice is converted inside the filter graph, before
    the sidechain and amix, with `aformat=sample_rates=MUSIC_SAMPLE_RATE:channel_layouts=stereo`, so
    `out` is a 16-bit (`-c:a pcm_s16le`) stereo wav at MUSIC_SAMPLE_RATE, the rate the final video
    uses. `out` is exactly as long as `voice`, since compose takes its frame count from the wav it is
    given. A failed call raises RuntimeError naming the step and leaves no `out`."""
    raise NotImplementedError("p3i-music")
