"""The render reads the voice length from the wav before FFmpeg runs (task p3f-compose-overrun).

The solid-background cap of the painted compose() went with p3i-retire-tests. What stays: an unreadable
voice wav raises ComposeError before FFmpeg runs, and the log file is created first, so the caller can
always open it. PASS1_LOG and frame_cap are shared with tests/render/test_compose_toon.py.
No FFmpeg needed: subprocess.run is faked.
"""

import subprocess
from pathlib import Path
from typing import Any

import pytest

from pipeline.render import compose
from pipeline.render.compose import ComposeError
from tests.media import write_captions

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


def test_unreadable_voice_is_refused_before_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    voice = tmp_path / "voice.wav"
    voice.write_bytes(b"RIFF")
    under, over, captions = (write_captions(tmp_path / f"{name}.ass") for name in ("u", "o", "c"))
    log = tmp_path / "logs" / "compose.log"
    calls: list[list[str]] = []

    def fake_run(args: list[str], *a: Any, **k: Any) -> subprocess.CompletedProcess[str]:
        calls.append(list(args))
        return subprocess.CompletedProcess(args, 0, "", PASS1_LOG)

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(ComposeError, match="voice length"):
        compose.compose_toon(voice, under, over, captions, lambda n: iter([]), tmp_path / "o.mp4", tmp_path,
                             log)
    assert calls == []
    assert log.exists()
