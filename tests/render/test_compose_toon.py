"""Locked tests of the toon render in pipeline/render/compose.py (task p3g-compose-toon): the sprite layer
on stdin, the frame cap, the tap knock mixed under the voice before loudnorm, and (heavy) a real mp4
with no edge strip (lessons 2026-12-03) at LOUDNESS_LUFS. Spike: render.py at e2c22e7, render_args and
render_ffmpeg. Light cases fake subprocess; heavy cases need FFmpeg and run in CI only.
"""

import inspect
import math
import subprocess
import wave
from collections.abc import Iterator
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import pytest
import yaml

from pipeline import constants as c
from pipeline.render import compose
from pipeline.render.compose import ComposeError
from tests import media
from tests.render.test_compose_overrun import PASS1_LOG, frame_cap
from tests.wavs import write_wav

ROOT = Path(__file__).resolve().parents[2]

VOICE = Path(__file__).resolve().parent.parent / "fixtures" / "align_sample.wav"
FRAME = c.WIDTH * c.HEIGHT * 4
EMPTY_ASS = media.CAPTIONS.split("[Events]")[0] + "[Events]\nFormat: Layer, Start, End, Style, Name, " \
    "MarginL, MarginR, MarginV, Effect, Text\n"


def toon_args(tmp_path: Path, knocks: list[float], measured: dict[str, str] | None = None) -> list[str]:
    return compose.build_toon_args(tmp_path / "v.wav", tmp_path / "under.ass", tmp_path / "over.ass",
                                   tmp_path / "cap.ass", tmp_path / "o.mp4", tmp_path / "fonts", measured,
                                   75, knocks, 2.5)


def graph(args: list[str]) -> str:
    assert args.count("-filter_complex") == 1
    return args[args.index("-filter_complex") + 1]


def inputs(args: list[str]) -> list[str]:
    return [args[i + 1] for i, a in enumerate(args) if a == "-i"]


def test_the_layer_comes_on_stdin_as_full_size_rgba(tmp_path: Path) -> None:
    args = toon_args(tmp_path, [])
    assert "-nostdin" not in args
    assert inputs(args)[1] == "pipe:0"
    pipe = args.index("pipe:0")
    raw = args[pipe - 9 : pipe - 1]
    assert raw == ["-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{c.WIDTH}x{c.HEIGHT}", "-r", str(c.FPS)]


def test_inputs_are_background_layer_voice(tmp_path: Path) -> None:
    ins = inputs(toon_args(tmp_path, []))
    assert len(ins) == 3
    assert ins[0].startswith("color=") and c.TOON_RGB["bg"] in ins[0].upper()
    assert f"{c.WIDTH}x{c.HEIGHT}" in ins[0]
    assert ins[2] == str(tmp_path / "v.wav")


def test_frames_are_capped_and_output_is_last(tmp_path: Path) -> None:
    args = toon_args(tmp_path, [1.0])
    assert frame_cap(args, tmp_path / "o.mp4") == 75
    assert args[0] == "ffmpeg" and args[-1] == str(tmp_path / "o.mp4")
    assert ["-map", "[v]"] == args[args.index("[v]") - 1 : args.index("[v]") + 1]
    assert ["-map", "[a]"] == args[args.index("[a]") - 1 : args.index("[a]") + 1]
    codec = args.index("-c:v")
    assert args[codec + 1] == "libx264" and args[args.index("-pix_fmt", codec) + 1] == "yuv420p"
    assert args[args.index("-ar") + 1] == str(c.AUDIO_SAMPLE_RATE_HZ)


def test_layers_are_burned_in_order(tmp_path: Path) -> None:
    g = graph(toon_args(tmp_path, []))
    under, over, cap = (g.index(compose.subtitles_filter_value(tmp_path / n)) for n in
                        ("under.ass", "over.ass", "cap.ass"))
    lay = g.index("overlay=0:0")
    assert under < lay < over < cap
    assert "eof_action=pass" in g
    assert g.count("fontsdir=") == 3


def test_no_knocks_means_no_knock_input(tmp_path: Path) -> None:
    args = toon_args(tmp_path, [])
    assert "aevalsrc" not in " ".join(args)
    assert "amix" not in graph(args)
    assert f"loudnorm=I={c.LOUDNESS_LUFS:g}:TP={c.TRUE_PEAK_DBTP:g}" in graph(args)


def test_knocks_are_one_source_mixed_under_the_voice(tmp_path: Path) -> None:
    args = toon_args(tmp_path, [0.5, 1.25, 2.0])
    ins = inputs(args)
    assert len(ins) == 4 and ins[3].startswith("aevalsrc=")
    src = ins[3]
    assert src.count("exp(") == 3
    for t in ("0.5", "1.25", "2"):
        assert t in src
    assert str(c.AUDIO_SAMPLE_RATE_HZ) in src and "d=2.5" in src
    g = graph(args)
    assert "amix=" in g and "normalize=0" in g and "duration=first" in g
    assert g.index("amix=") < g.index("loudnorm=")


def test_a_late_knock_never_overflows_the_exponent(tmp_path: Path) -> None:
    """Review round 1: the gate times exp(), so an unclamped exponent gives inf x 0 = NaN long before a
    knock. Both passes build the same source."""
    render = compose.build_toon_args(tmp_path / "v.wav", tmp_path / "u.ass", tmp_path / "o.ass",
                                     tmp_path / "c.ass", tmp_path / "o.mp4", tmp_path, None, 75,
                                     [0.5, 40.0], 41)
    measure = compose.build_toon_measure_args(tmp_path / "v.wav", [0.5, 40.0], 41)
    for args in (render, measure):
        src = next(i for i in inputs(args) if i.startswith("aevalsrc="))
        assert src.count("exp(") == 2
        for ti in (0.5, 40.0):
            assert f"exp(-max(t-{ti:g},0)/" in src


def test_pass_2_takes_the_measurement(tmp_path: Path) -> None:
    g = graph(toon_args(tmp_path, [1.0], {"measured_I": "-20.1", "offset": "0.3"}))
    assert "measured_I=-20.1" in g and "offset=0.3" in g and "linear=true" in g


def test_measure_without_knocks_is_the_plain_pass_1(tmp_path: Path) -> None:
    voice = tmp_path / "v.wav"
    assert compose.build_toon_measure_args(voice, [], 2.5) == compose.build_measure_args(voice)


def test_measure_with_knocks_measures_the_mix(tmp_path: Path) -> None:
    args = compose.build_toon_measure_args(tmp_path / "v.wav", [1.0], 2.5)
    text = " ".join(args)
    assert "-nostdin" in args and "aevalsrc=" in text and "amix=" in text
    assert "print_format=json" in text and args[-3:] == ["-f", "null", "-"]


class FakeProc:
    def __init__(self, args: list[str], code: int = 0, out: Path | None = None, **kw: Any) -> None:
        self.args, self.kw, self.code, self.out, self.written, self.killed = args, kw, code, out, 0, False
        self.stdin = self

    def write(self, data: bytes) -> int:
        self.written += 1
        assert len(data) == FRAME
        return len(data)

    def close(self) -> None:
        if self.out is not None:
            self.out.write_bytes(b"mp4")

    def wait(self, timeout: float | None = None) -> int:
        return self.code

    def kill(self) -> None:
        self.killed = True


def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int = 0,
          write_out: bool = True) -> tuple[dict[str, Path], list[FakeProc]]:
    files = {"voice": write_wav(tmp_path / "voice.wav", 2.0, c.VOICE_SAMPLE_RATE)}
    for name in ("under", "over", "captions"):
        files[name] = media.write_captions(tmp_path / f"{name}.ass")
    procs: list[FakeProc] = []

    def popen(args: list[str], **kw: Any) -> FakeProc:
        procs.append(FakeProc(args, code, tmp_path / "o.mp4" if write_out else None, **kw))
        return procs[-1]

    def run(args: list[str], *a: Any, **k: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 0, "", PASS1_LOG)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "Popen", popen)
    return files, procs


def blank(n: int) -> Iterator[bytes]:
    return iter([bytes(FRAME)] * n)


def run(files: dict[str, Path], tmp_path: Path, frames: Any = blank, knocks: tuple[float, ...] = ()) -> Path:
    return compose.compose_toon(files["voice"], files["under"], files["over"], files["captions"], frames,
                                tmp_path / "o.mp4", tmp_path, tmp_path / "logs" / "c.log", knocks)


def test_compose_toon_writes_every_frame_with_stderr_to_the_log(tmp_path: Path,
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    files, procs = setup(tmp_path, monkeypatch)
    asked: list[int] = []

    def frames(n: int) -> Iterator[bytes]:
        asked.append(n)
        return blank(n)

    assert run(files, tmp_path, frames) == tmp_path / "o.mp4"
    with wave.open(str(files["voice"]), "rb") as wav:
        n = round(wav.getnframes() / wav.getframerate() * c.FPS)
    assert asked == [n] and procs[0].written == n
    assert frame_cap(procs[0].args, tmp_path / "o.mp4") == n
    assert procs[0].kw.get("stdin") == subprocess.PIPE
    err = procs[0].kw.get("stderr")
    assert err not in (None, subprocess.PIPE, subprocess.STDOUT)
    assert (tmp_path / "logs" / "c.log").exists()


def test_a_missing_input_is_refused_before_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files, procs = setup(tmp_path, monkeypatch)
    files["over"].unlink()
    with pytest.raises(ComposeError, match="input missing"):
        run(files, tmp_path)
    assert procs == []


def test_a_failed_ffmpeg_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files, _ = setup(tmp_path, monkeypatch, code=1)
    with pytest.raises(ComposeError):
        run(files, tmp_path)


def test_no_output_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files, _ = setup(tmp_path, monkeypatch, write_out=False)
    with pytest.raises(ComposeError):
        run(files, tmp_path)


def test_an_error_while_writing_kills_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files, procs = setup(tmp_path, monkeypatch)

    def broken(n: int) -> Iterator[bytes]:
        yield bytes(FRAME)
        raise ValueError("layer failed")

    with pytest.raises(ValueError, match="layer failed"):
        run(files, tmp_path, broken)
    assert procs[0].killed


def test_a_slow_layer_times_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files, procs = setup(tmp_path, monkeypatch)
    clock = iter(range(0, 10**6, c.COMPOSE_TIMEOUT_S // 4))
    for name in ("monotonic", "perf_counter", "time"):  # whichever clock compose reads
        monkeypatch.setattr(f"time.{name}", lambda: float(next(clock)))
    with pytest.raises(ComposeError, match="time"):
        run(files, tmp_path)
    assert procs[0].killed


def edge_luma(video: Path, t: float) -> tuple[bytes, bytes, int]:
    """The first and last columns of the frame at `t` as gray bytes, and the centre pixel's gray."""
    raw = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-ss", f"{t}", "-i",
                          str(video), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True, timeout=120).stdout
    assert len(raw) == c.WIDTH * c.HEIGHT
    rows = [raw[y * c.WIDTH : (y + 1) * c.WIDTH] for y in range(c.HEIGHT)]
    return bytes(r[0] for r in rows), bytes(r[-1] for r in rows), rows[c.HEIGHT // 2][c.WIDTH // 2]


@pytest.mark.heavy
def test_acceptance(tmp_path: Path) -> None:
    """A real toon mp4: full size h264 and aac, the voice's length, LOUDNESS_LUFS with knocks mixed in,
    the layer over the background, and no dark strip down either edge."""
    fonts = tmp_path / "fonts"
    fonts.mkdir()
    files = {"voice": VOICE}
    for name in ("under", "over"):
        files[name] = tmp_path / f"{name}.ass"
        files[name].write_text(EMPTY_ASS, encoding="utf-8")
    files["captions"] = media.write_captions(tmp_path / "captions.ass")
    square = bytearray(FRAME)
    for y in range(c.HEIGHT // 2 - 50, c.HEIGHT // 2 + 50):
        row = y * c.WIDTH * 4
        square[row + (c.WIDTH // 2 - 50) * 4 : row + (c.WIDTH // 2 + 50) * 4] = bytes([26, 26, 26, 255]) * 100
    out = compose.compose_toon(VOICE, files["under"], files["over"], files["captions"],
                               lambda n: iter([bytes(square)] * n), tmp_path / "o.mp4", fonts,
                               tmp_path / "logs" / "c.log", [1.0, 1.5, 2.0])
    info = media.probe(out)
    video = media.stream(info, "video")
    assert (video["width"], video["height"], video["codec_name"]) == (c.WIDTH, c.HEIGHT, "h264")
    assert media.stream(info, "audio")["codec_name"] == "aac"
    assert abs(media.duration(out) - media.duration(VOICE)) <= c.DURATION_MATCH_TOLERANCE_S
    assert abs(media.integrated_loudness(out) - c.LOUDNESS_LUFS) <= c.LOUDNESS_TOLERANCE_LU
    left, right, centre = edge_luma(out, 1.2)
    assert min(left) > 150 and min(right) > 150, "a dark strip down an edge"
    assert centre < 80, "the sprite layer did not reach the video"


@pytest.mark.heavy
def test_a_late_knock_keeps_the_head_audible(tmp_path: Path) -> None:
    """Review round 1: a knock at 34 s on a 36 s voice. An overflowed exponent would make the first few
    seconds NaN through amix and loudnorm; the whole file and its first 4 s must stay at LOUDNESS_LUFS."""
    voice = write_wav(tmp_path / "long.wav", 36.0, c.VOICE_SAMPLE_RATE)
    layers = [tmp_path / f"{name}.ass" for name in ("under", "over")]
    for layer in layers:
        layer.write_text(EMPTY_ASS, encoding="utf-8")
    captions = media.write_captions(tmp_path / "captions.ass")
    fonts = tmp_path / "fonts"
    fonts.mkdir()
    out = compose.compose_toon(voice, layers[0], layers[1], captions, blank, tmp_path / "o.mp4", fonts,
                               tmp_path / "logs" / "c.log", [34.0])
    head = tmp_path / "head.wav"
    subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-i", str(out), "-t", "4",
                    "-vn", str(head)], check=True, timeout=120)
    for path in (out, head):
        lufs = media.integrated_loudness(path)
        assert math.isfinite(lufs) and abs(lufs - c.LOUDNESS_LUFS) <= c.LOUDNESS_TOLERANCE_LU, path.name


# moved by p3i-retire-tests from test_compose.py and visuals/shots/test_render.py, whose subjects go


def test_compose_toon_takes_a_timeout() -> None:
    params = inspect.signature(compose.compose_toon).parameters
    assert params["timeout_s"].default == c.COMPOSE_TIMEOUT_S


@pytest.mark.parametrize("workflow", ["render.yml", "daily_publish.yml"])
def test_render_jobs_have_the_shot_budget(workflow: str) -> None:
    jobs = yaml.safe_load((ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8"))["jobs"]
    assert jobs["render"]["timeout-minutes"] >= c.RENDER_JOB_TIMEOUT_MIN


def test_windows_subtitles_path_is_escaped() -> None:
    value = compose.subtitles_filter_value(PureWindowsPath(r"C:\work\out\captions.ass"))
    assert r"C\:/work/out/captions.ass" in value
    assert "\\w" not in value and "\\o" not in value and "\\c" not in value


def test_linux_subtitles_path_keeps_its_folders() -> None:
    value = compose.subtitles_filter_value(PurePosixPath("/tmp/run/captions.ass"))
    assert "/tmp/run/captions.ass" in value


def test_no_shell_strings() -> None:
    source = Path(compose.__file__).read_text(encoding="utf-8")
    assert "shell=True" not in source
    assert "os.system" not in source
    assert "os.popen" not in source
