"""Shared builders for the Gemini voice and tune tests (p3i-voice-contracts)."""

import io
import json
import wave
from pathlib import Path
from typing import Any

import numpy as np

from pipeline.schema import Script

ROOT = Path(__file__).resolve().parent.parent
RATE = 24_000  # the TTS answer's rate (tests/fixtures/voice/README.md)


def script(hook: str, scenes: list[str], loop: str, reveal: int | None = None) -> Script:
    """sample-65s with this hook, scene narrations and loop line; scene `reveal` (0-based) marked."""
    raw: dict[str, Any] = json.loads((ROOT / "queue/approved/sample-65s.json").read_text(encoding="utf-8"))
    base = raw["scenes"][0]
    raw["hook"], raw["loop_line"] = hook, loop
    raw["scenes"] = [{**base, "narration": text, "reveal": i == reveal} for i, text in enumerate(scenes)]
    return Script.model_validate_json(json.dumps(raw))


def speech(seconds: float, quiet: tuple[tuple[float, float], ...] = (), rate: int = RATE) -> np.ndarray:
    """Mono int16: a loud 220 Hz tone, zero inside each (start, length) of `quiet`."""
    t = np.arange(int(seconds * rate)) / rate
    audio = 0.5 * np.sin(2 * np.pi * 220.0 * t)
    for start, length in quiet:
        audio[int(start * rate):int((start + length) * rate)] = 0.0
    return (audio * 32767).astype(np.int16)


def wav_bytes(audio: np.ndarray, rate: int = RATE) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(audio.astype("<i2").tobytes())
    return buffer.getvalue()


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as source:
        assert (source.getnchannels(), source.getsampwidth()) == (1, 2)
        return np.frombuffer(source.readframes(source.getnframes()), "<i2"), source.getframerate()
