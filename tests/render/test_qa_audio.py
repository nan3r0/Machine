"""Audio QA after the tune is mixed in (task p3i-music; contract in qa.VideoStats): silence is measured
on the voice wav, since the tune would hide a dead voice in the video, and the video's loudness must be
within LOUDNESS_TOLERANCE_LU of LOUDNESS_LUFS. ffprobe and FFmpeg are faked except in the heavy test."""

import dataclasses
import json
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pipeline import constants
from pipeline.render import compose, qa
from pipeline.render.qa import VideoStats
from pipeline.schema import WordTiming
from tests.voice_kit import speech, wav_bytes

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "ffmpeg"
SILENCE_LOG = (FIXTURES / "silencedetect.log").read_text(encoding="utf-8")
PROBE_VIDEO = (FIXTURES / "ffprobe_video.json").read_text(encoding="utf-8")
PROBE_VOICE = (FIXTURES / "ffprobe_voice.json").read_text(encoding="utf-8")
LOUDNORM_LOG = (FIXTURES / "loudnorm_pass1.log").read_text(encoding="utf-8")
VIDEO_INFO = json.loads(PROBE_VIDEO)
STREAM = VIDEO_INFO["streams"][0]
VIDEO_S = float(VIDEO_INFO["format"]["duration"])
VOICE_S = float(json.loads(PROBE_VOICE)["format"]["duration"])
LONGEST_RUN = max(float(x) for x in re.findall(r"silence_duration: ([\d.]+)", SILENCE_LOG))
MEASURED_I = float(json.loads(LOUDNORM_LOG[LOUDNORM_LOG.rfind("{"):LOUDNORM_LOG.rfind("}") + 1])["input_i"])
TOL = constants.LOUDNESS_TOLERANCE_LU
WORDS = [f"w{i}" for i in range(100)]
GOOD = VideoStats(duration_s=65.0, voice_duration_s=65.0, width=constants.WIDTH, height=constants.HEIGHT,
                  fps=float(constants.FPS), file_bytes=5_000_000, longest_silence_s=0.5,
                  loudness_lufs=constants.LOUDNESS_LUFS)


def timings() -> list[WordTiming]:
    return [WordTiming(word=w, start=i * 0.64, end=(i + 1) * 0.64) for i, w in enumerate(WORDS)]


def failed(stats: VideoStats) -> set[str]:
    report = qa.evaluate(stats, timings(), WORDS)
    assert report.passed == (not report.failures)
    return {f.check for f in report.failures}


# ---- evaluate: loudness --------------------------------------------------------------------------------


@pytest.mark.parametrize("offset", [TOL - 0.01, -(TOL - 0.01), 0.0])
def test_loudness_inside_the_tolerance_passes(offset: float) -> None:
    assert failed(dataclasses.replace(GOOD, loudness_lufs=constants.LOUDNESS_LUFS + offset)) == set()


@pytest.mark.parametrize("offset", [TOL + 0.01, -(TOL + 0.01), -11.0])
def test_loudness_outside_the_tolerance_fails(offset: float) -> None:
    assert failed(dataclasses.replace(GOOD, loudness_lufs=constants.LOUDNESS_LUFS + offset)) == {"loudness"}


def test_a_loudness_that_was_not_measured_fails() -> None:
    assert failed(dataclasses.replace(GOOD, loudness_lufs=None)) == {"loudness"}


def test_the_loudness_is_reported() -> None:
    assert qa.evaluate(GOOD, timings(), WORDS).measured["loudness_lufs"] == constants.LOUDNESS_LUFS


# ---- measure, tools faked ------------------------------------------------------------------------------


class FakeTools:
    """ffprobe gives the fixture JSON; FFmpeg prints the silencedetect or the loudnorm log by its filter."""

    def __init__(self, video: Path, voice: Path) -> None:
        self.video, self.voice = video, voice
        self.calls: list[tuple[list[str], dict[str, Any]]] = []
        self.silence_log = SILENCE_LOG
        self.loudnorm_log = LOUDNORM_LOG
        self.probe_voice = PROBE_VOICE

    def run(self, args: list[str], **kwargs: Any) -> SimpleNamespace:
        self.calls.append((list(args), kwargs))
        if args[0] == "ffprobe":
            stdout = PROBE_VIDEO if args[-1] == str(self.video) else self.probe_voice
            return SimpleNamespace(args=args, returncode=0, stdout=stdout, stderr="")
        graph = args[args.index("-af") + 1]
        stderr = self.silence_log if graph.startswith("silencedetect") else self.loudnorm_log
        return SimpleNamespace(args=args, returncode=0, stdout="", stderr=stderr)

    def ffmpeg(self, kind: str) -> list[str]:
        ffmpeg = [args for args, _ in self.calls if args[0] == "ffmpeg"]
        found = [args for args in ffmpeg if kind in args[args.index("-af") + 1]]
        assert len(found) == 1, f"one {kind} call, got {len(found)}"
        return found[0]


@pytest.fixture
def files(tmp_path: Path) -> SimpleNamespace:
    video = tmp_path / "final.mp4"
    video.write_bytes(b"x" * 1234)
    voice = tmp_path / "voice.wav"
    voice.write_bytes(b"RIFF")
    return SimpleNamespace(video=video, voice=voice)


@pytest.fixture
def tools(monkeypatch: pytest.MonkeyPatch, files: SimpleNamespace) -> FakeTools:
    fake = FakeTools(files.video, files.voice)
    monkeypatch.setattr(subprocess, "run", fake.run)
    return fake


def test_measure_reads_silence_on_the_voice_and_loudness_on_the_video(files: SimpleNamespace,
                                                                       tools: FakeTools) -> None:
    assert qa.measure(files.video, files.voice) == VideoStats(
        duration_s=VIDEO_S, voice_duration_s=VOICE_S, width=STREAM["width"], height=STREAM["height"],
        fps=float(constants.FPS), file_bytes=1234, longest_silence_s=LONGEST_RUN, loudness_lufs=MEASURED_I)
    silence = tools.ffmpeg("silencedetect")
    assert str(files.voice) in silence and str(files.video) not in silence
    assert silence[silence.index("-af") + 1] == (
        f"silencedetect=noise={constants.SILENCE_NOISE_DB}dB:d={constants.MAX_SILENCE_S}")
    loudness = tools.ffmpeg("loudnorm")
    expected = compose.build_measure_args(files.video)
    expected.insert(expected.index("-af"), "-vn")
    assert loudness == expected
    for args, kwargs in tools.calls:
        assert 0 < kwargs["timeout"] < float("inf"), f"{args[0]} must not hang the run"
        assert not kwargs.get("shell")


def test_silence_still_open_at_the_end_counts_to_the_end_of_the_voice(files: SimpleNamespace,
                                                                      tools: FakeTools) -> None:
    voice_s = VIDEO_S - 0.5
    tools.probe_voice = json.dumps({"format": {"duration": str(voice_s)}})
    open_run = LONGEST_RUN + 1.0
    start_line = next(line for line in SILENCE_LOG.splitlines() if "silence_start" in line)
    tools.silence_log = SILENCE_LOG + re.sub(r"silence_start: [\d.]+", f"silence_start: {voice_s - open_run}",
                                             start_line) + "\n"
    assert qa.measure(files.video, files.voice).longest_silence_s == pytest.approx(open_run)


@pytest.mark.parametrize("log", ["", "[Parsed_loudnorm_0] no json here\n", '{"input_i": "-inf"\n'])
def test_unreadable_loudness_fails_the_report(files: SimpleNamespace, tools: FakeTools, log: str) -> None:
    tools.loudnorm_log = log
    with pytest.raises(RuntimeError):
        qa.measure(files.video, files.voice)
    report = qa.run_qa(files.video, files.voice, [], [])
    assert not report.passed and [f.check for f in report.failures] == ["duration"]
    assert report.measured == {}


# ---- real FFmpeg ---------------------------------------------------------------------------------------


@pytest.mark.heavy
def test_a_dead_voice_fails_even_when_the_tune_fills_the_video(tmp_path: Path) -> None:
    assert shutil.which("ffmpeg")
    voice = tmp_path / "voice.wav"
    voice.write_bytes(wav_bytes(speech(12.0, quiet=((4.0, 3.0),))))
    video = tmp_path / "final.mp4"
    size = f"{constants.WIDTH}x{constants.HEIGHT}"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"color=c=0x336699:s={size}:r={constants.FPS}:d=12",
        "-f", "lavfi", "-i", "anoisesrc=d=12:c=pink:a=0.3",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(video),
    ], check=True, timeout=300)
    stats = qa.measure(video, voice)
    assert stats.longest_silence_s == pytest.approx(3.0, abs=0.1)
    assert stats.loudness_lufs is not None and -60.0 < stats.loudness_lufs < 0.0
    assert "silence" in {f.check for f in qa.evaluate(stats, [], []).failures}
