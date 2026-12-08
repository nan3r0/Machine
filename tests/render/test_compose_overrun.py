"""The solid-background render stops with the voice (task p3f-compose-overrun).

Without shots the background is an endless lavfi `color` source cut only by `-shortest`, which let a
render run 0.21 s past the voice (toon spike T1d, run 47478593988), over DURATION_MATCH_TOLERANCE_S.
The contract:
- build_ffmpeg_args with `voice_s` and no shots caps the video at round(voice_s * FPS) frames with
  the output option `-frames:v`, after every input and before the output path. Without `voice_s`
  the arguments stay as they were.
- compose reads the voice length from the wav for every render, not only for painted shots, and
  passes it on, so the solid path is always capped.
- An unreadable voice wav raises ComposeError before FFmpeg runs; the log file is created first, so
  the caller can always open it (tests/render/test_compose.py::test_corrupt_voice_raises_with_ffmpeg_output).
No FFmpeg needed: subprocess.run is faked.
"""

import subprocess
import wave
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants
from pipeline.render import compose
from pipeline.render.compose import ComposeError
from tests.media import write_captions
from tests.wavs import write_wav

PASS1_LOG = (Path(__file__).resolve().parent.parent / "fixtures" / "ffmpeg" / "loudnorm_pass1.log").read_text(
    encoding="utf-8"
)


def frame_cap(args: list[str], out: Path) -> int:
    """The `-frames:v` value, checked to be an output option: after the last input, before `out`."""
    assert args.count("-frames:v") == 1, "the video needs exactly one frame cap"
    at = args.index("-frames:v")
    last_input = max(i for i, arg in enumerate(args) if arg == "-i")
    assert last_input < at < args.index(str(out)) == len(args) - 1
    return int(args[at + 1])


@pytest.mark.parametrize("voice_s", [1.0, 2.51, 65.4321, 89.99])
def test_solid_background_is_capped_at_the_voice(tmp_path: Path, voice_s: float) -> None:
    out = tmp_path / "o.mp4"
    args = compose.build_ffmpeg_args(tmp_path / "v.wav", tmp_path / "c.ass", out, tmp_path, None,
                                     voice_s=voice_s)
    assert frame_cap(args, out) == round(voice_s * constants.FPS)


def test_compose_caps_the_solid_background_at_the_voice_length(tmp_path: Path,
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    """Acceptance: compose with no shots renders exactly as many frames as the voice wav lasts."""
    voice = write_wav(tmp_path / "voice.wav", 2.51, constants.VOICE_SAMPLE_RATE)
    with wave.open(str(voice), "rb") as wav:
        voice_s = wav.getnframes() / wav.getframerate()
    captions = write_captions(tmp_path / "captions.ass")
    out = tmp_path / "o.mp4"
    calls: list[list[str]] = []

    def fake_run(args: list[str], *a: Any, **k: Any) -> subprocess.CompletedProcess[str]:
        calls.append(list(args))
        out.write_bytes(b"mp4")
        return subprocess.CompletedProcess(args, 0, "", PASS1_LOG)

    monkeypatch.setattr(subprocess, "run", fake_run)
    compose.compose(voice, captions, out, tmp_path, tmp_path / "log.txt")
    assert len(calls) == 2
    assert frame_cap(calls[-1], out) == round(voice_s * constants.FPS)


def test_unreadable_voice_is_refused_before_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    voice = tmp_path / "voice.wav"
    voice.write_bytes(b"RIFF")
    captions = write_captions(tmp_path / "captions.ass")
    log = tmp_path / "logs" / "compose.log"
    calls: list[list[str]] = []

    def fake_run(args: list[str], *a: Any, **k: Any) -> subprocess.CompletedProcess[str]:
        calls.append(list(args))
        return subprocess.CompletedProcess(args, 0, "", PASS1_LOG)

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(ComposeError, match="voice length"):
        compose.compose(voice, captions, tmp_path / "o.mp4", tmp_path, log)
    assert calls == []
    assert log.exists()
