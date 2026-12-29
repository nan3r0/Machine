"""compose and qa take every number from pipeline.constants, and compose cannot hang on FFmpeg.

Task p1-constants-timeout. FFmpeg and ffprobe are faked. Each constant is patched to an odd value and
the behaviour must follow it, so a module-private copy of the number fails the test.
"""

import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pipeline import constants
from pipeline.render import compose, qa
from pipeline.render.compose import ComposeError
from pipeline.render.qa import VideoStats
from tests.wavs import write_wav

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "ffmpeg"
PASS1_LOG = (FIXTURES / "loudnorm_pass1.log").read_text(encoding="utf-8")
PROBE_VIDEO = (FIXTURES / "ffprobe_video.json").read_text(encoding="utf-8")
PROBE_VOICE = (FIXTURES / "ffprobe_voice.json").read_text(encoding="utf-8")
SILENCE_LOG = (FIXTURES / "silencedetect.log").read_text(encoding="utf-8")
WORK = Path("work")


class FakeFFmpeg:
    """compose_toon's pass 1: prints the real loudnorm log, or fails with `stderr`, or times out."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.stderr = PASS1_LOG
        self.code = 0
        self.timeout = False
        self.timeout_stderr: bytes | None = None

    def run(self, args: list[str], **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        if self.timeout:
            raise subprocess.TimeoutExpired(args, kwargs.get("timeout") or 0, stderr=self.timeout_stderr)
        return SimpleNamespace(args=args, returncode=self.code, stdout="", stderr=self.stderr)


@pytest.fixture
def work(tmp_path: Path) -> SimpleNamespace:
    voice = tmp_path / "voice.wav"
    write_wav(voice, 1.0, constants.VOICE_SAMPLE_RATE)
    layers = []
    for name in ("under", "over", "captions"):
        layers.append(tmp_path / f"{name}.ass")
        layers[-1].write_text("[Script Info]\n", encoding="utf-8")
    return SimpleNamespace(voice=voice, layers=layers, out=tmp_path / "final.mp4",
                           fonts=tmp_path / "fonts", log=tmp_path / "logs" / "compose.log")


@pytest.fixture
def ffmpeg(monkeypatch: pytest.MonkeyPatch) -> FakeFFmpeg:
    fake = FakeFFmpeg()
    monkeypatch.setattr(subprocess, "run", fake.run)
    return fake


def run_compose(work: SimpleNamespace) -> Path:
    return compose.compose_toon(work.voice, *work.layers, lambda n: iter([]), work.out, work.fonts, work.log)


# --- compose timeout --------------------------------------------------------------------------------
# Pass 2 of compose_toon pipes frames under its own timeout_s: tests/render/test_compose_toon.py.

def test_acceptance(work: SimpleNamespace, ffmpeg: FakeFFmpeg, monkeypatch: pytest.MonkeyPatch) -> None:
    """The measuring pass gets COMPOSE_TIMEOUT_S, and a hung FFmpeg ends as a ComposeError."""
    monkeypatch.setattr(constants, "COMPOSE_TIMEOUT_S", 7)
    ffmpeg.timeout = True
    with pytest.raises(ComposeError) as exc:
        run_compose(work)
    assert isinstance(exc.value.__cause__, subprocess.TimeoutExpired)
    assert [call.get("timeout") for call in ffmpeg.calls] == [7]


@pytest.mark.parametrize("partial_stderr", [None, b"frame=  100 fps=12\n"])
def test_a_timeout_raises_compose_error(work: SimpleNamespace, ffmpeg: FakeFFmpeg,
                                        partial_stderr: bytes | None) -> None:
    """TimeoutExpired carries bytes or None as stderr even with text=True; neither may escape."""
    ffmpeg.timeout = True
    ffmpeg.timeout_stderr = partial_stderr
    with pytest.raises(ComposeError):
        run_compose(work)
    assert len(ffmpeg.calls) == 1


def test_timeout_is_finite_and_positive() -> None:
    assert 0 < constants.COMPOSE_TIMEOUT_S < float("inf")


# --- compose numbers from constants -----------------------------------------------------------------

def render_args() -> list[str]:
    under, over, captions = WORK / "under.ass", WORK / "over.ass", WORK / "cap.ass"
    return compose.build_toon_args(WORK / "voice.wav", under, over, captions, WORK / "final.mp4",
                                   Path("assets/fonts"), None, 30, [], 1.0)


def test_audio_rate_comes_from_constants(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "AUDIO_SAMPLE_RATE_HZ", 44_100)
    args = render_args()
    assert args[args.index("-ar") + 1] == "44100"


def test_true_peak_comes_from_constants(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "TRUE_PEAK_DBTP", -2.5)
    args = render_args()
    assert ":TP=-2.5" in args[args.index("-filter_complex") + 1]
    measure = compose.build_measure_args(WORK / "voice.wav")
    assert ":TP=-2.5:" in measure[measure.index("-af") + 1]


def test_compose_error_tail_length_comes_from_constants(work: SimpleNamespace, ffmpeg: FakeFFmpeg,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "COMPOSE_STDERR_TAIL_LINES", 3)
    lines = [f"render line {i:02d}" for i in range(10)]
    ffmpeg.stderr = "\n".join(lines) + "\n"
    ffmpeg.code = 1
    with pytest.raises(ComposeError) as exc:
        run_compose(work)
    message = str(exc.value)
    assert message.endswith("\n".join(lines[-3:]))
    assert lines[-4] not in message


# --- qa numbers from constants ----------------------------------------------------------------------

class FakeTools:
    """ffprobe returns the real fixture JSON; FFmpeg prints the real silencedetect log, or fails."""

    def __init__(self, video: Path) -> None:
        self.video = video
        self.calls: list[dict[str, Any]] = []
        self.fail_with: str | None = None

    def run(self, args: list[str], **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        if self.fail_with is not None:
            return SimpleNamespace(args=args, returncode=1, stdout="", stderr=self.fail_with)
        if args[0] == "ffprobe":
            stdout = PROBE_VIDEO if args[-1] == str(self.video) else PROBE_VOICE
            return SimpleNamespace(args=args, returncode=0, stdout=stdout, stderr="")
        return SimpleNamespace(args=args, returncode=0, stdout="", stderr=SILENCE_LOG + PASS1_LOG)


@pytest.fixture
def media(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    video = tmp_path / "final.mp4"
    video.write_bytes(b"x" * 1234)
    voice = tmp_path / "voice.wav"
    voice.write_bytes(b"RIFF")
    tools = FakeTools(video)
    monkeypatch.setattr(subprocess, "run", tools.run)
    return SimpleNamespace(video=video, voice=voice, tools=tools)


def test_qa_tool_timeout_comes_from_constants(media: SimpleNamespace,
                                              monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "QA_TOOL_TIMEOUT_S", 11)
    qa.measure(media.video, media.voice)
    assert media.tools.calls and all(call.get("timeout") == 11 for call in media.tools.calls)


def test_qa_tool_error_tail_length_comes_from_constants(media: SimpleNamespace,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "QA_STDERR_TAIL_LINES", 2)
    lines = [f"ffprobe complaint {i:02d}" for i in range(10)]
    media.tools.fail_with = "\n".join(lines) + "\n"
    with pytest.raises(RuntimeError) as exc:
        qa.measure(media.video, media.voice)
    message = str(exc.value)
    assert message.endswith("\n".join(lines[-2:]))
    assert lines[-3] not in message


def fps_failed(fps: float) -> bool:
    stats = VideoStats(duration_s=65.0, voice_duration_s=65.0, width=constants.WIDTH,
                       height=constants.HEIGHT, fps=fps, file_bytes=5_000_000, longest_silence_s=0.5)
    script = [f"w{i}" for i in range(constants.TIKTOK_WORDS[0])]
    report = qa.evaluate(stats, [], script)
    return "fps" in {failure.check for failure in report.failures}


def test_fps_tolerance_comes_from_constants(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "QA_FPS_TOLERANCE", 0.5)
    assert not fps_failed(constants.FPS + 0.4)
    assert fps_failed(constants.FPS + 0.6)
