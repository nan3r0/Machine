"""compose renders painted shots: Ken Burns, chained zoom and zoom transitions (task p3c-compose-stills).

The contract of compose's new keyword-only `shots` argument (a sequence of router.Shot):
- Without shots, compose and build_ffmpeg_args behave exactly as before (the flat set fallback).
- With shots, the solid background is replaced by the paintings. Each image is its own FFmpeg input,
  passed as a separate argument after "-i" and never written into the filtergraph text.
- F1: each square painting is centre-cropped to 9:16 and scaled to WIDTH x HEIGHT, upscaled
  KB_UPSCALE times before zoompan.
- Shot i's clip spans [start_i - TRANSITION_S / 2, start_(i+1) + TRANSITION_S / 2], clipped to 0 and
  to the voice's end. Over the clip's progress p (0 to 1) the zoom follows the C1 formula in
  constants.py from shot.zoom[0] to shot.zoom[1], about the frame centre; pan_left and pan_right
  move the view across the crop margin the zoom leaves. Neighbouring clips join with an xfade of
  TRANSITION over TRANSITION_S, centred on the picture change.
- The video has exactly round(voice seconds * FPS) frames. compose reads the voice length from the
  wav; build_ffmpeg_args takes it as `voice_s`.
- scenes.ass and the captions burn on top of the paintings, as before.
- ComposeError before FFmpeg runs for: a missing image file, a first shot not at 0, starts not
  increasing, or a shot (the last one up to the voice's end) shorter than SHOT_MIN_S.
"""

import math
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.render import compose
from pipeline.render.compose import ComposeError
from pipeline.visuals.router import Shot
from tests.media import duration, write_captions
from tests.render.stills_kit import CROP_SCALE, frame_count, make_painting, near, pixel, white_run
from tests.wavs import write_wav

PASS1_LOG = (Path(__file__).resolve().parents[1] / "fixtures" / "ffmpeg" / "loudnorm_pass1.log").read_text(
    encoding="utf-8")
ZOOM = (c.CHAIN_OPEN_ZOOM, c.CHAIN_END_ZOOM)


def shot(image: Path, start: float, camera: str = "push_in") -> Shot:
    return Shot(image=image, start=start, camera=camera, motion=None, zoom=ZOOM)


def jpg(folder: Path, name: str) -> Path:
    path = folder / name
    path.write_bytes(b"\xff\xd8\xff not decoded in unit tests")
    return path


class Run:
    """Fake subprocess.run: records every call and writes the output file."""

    def __init__(self, out: Path) -> None:
        self.out = out
        self.calls: list[list[str]] = []

    def __call__(self, args: Any, *a: Any, **k: Any) -> subprocess.CompletedProcess[str]:
        assert isinstance(args, list) and not k.get("shell"), "argument list, never a shell"
        self.calls.append(args)
        self.out.write_bytes(b"mp4")
        return subprocess.CompletedProcess(args, 0, "", PASS1_LOG)


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Run:
    fake = Run(tmp_path / "o.mp4")
    monkeypatch.setattr(subprocess, "run", fake)
    return fake


def compose_shots(tmp_path: Path, shots: list[Shot], voice_s: float = 6.0) -> Path:
    voice = write_wav(tmp_path / "voice.wav", voice_s, c.VOICE_SAMPLE_RATE)
    captions = write_captions(tmp_path / "captions.ass")
    return compose.compose(voice, captions, tmp_path / "o.mp4", tmp_path, tmp_path / "log.txt",
                           shots=shots)


def test_each_image_is_its_own_input_and_never_in_the_graph(tmp_path: Path, run: Run) -> None:
    folder = tmp_path / "it's, [odd]; dir"
    folder.mkdir()
    images = [jpg(folder, "1.jpg"), jpg(folder, "2.jpg")]
    compose_shots(tmp_path, [shot(images[0], 0.0), shot(images[1], 3.0)])
    args = run.calls[-1]
    for image in images:
        assert str(image) in args and args[args.index(str(image)) - 1] == "-i"
    graph = " ".join(a for a in args if not a.startswith(str(folder)))
    assert "[odd]" not in graph and "it's" not in graph
    assert args[-1] == str(tmp_path / "o.mp4")


def test_shots_are_keyword_only(tmp_path: Path) -> None:
    with pytest.raises(TypeError):
        compose.build_ffmpeg_args(tmp_path / "v.wav", tmp_path / "c.ass", tmp_path / "o.mp4", tmp_path,
                                  None, None, [shot(tmp_path / "1.jpg", 0.0)])  # type: ignore[misc]


def test_no_shots_keeps_todays_arguments(tmp_path: Path) -> None:
    base = (tmp_path / "v.wav", tmp_path / "c.ass", tmp_path / "o.mp4", tmp_path)
    assert compose.build_ffmpeg_args(*base, shots=()) == compose.build_ffmpeg_args(*base)


@pytest.mark.parametrize("starts,voice_s", [
    ((0.5, 3.0), 6.0),  # first shot not at 0
    ((0.0, 3.0, 2.0), 6.0),  # not increasing
    ((0.0, 0.0 + c.SHOT_MIN_S - 0.1), 6.0),  # a short shot
    ((0.0, 5.0), 6.0),  # the last shot runs short to the voice's end
])
def test_bad_shot_times_are_refused_before_ffmpeg(tmp_path: Path, run: Run, starts: tuple[float, ...],
                                                  voice_s: float) -> None:
    shots = [shot(jpg(tmp_path, f"{i}.jpg"), s) for i, s in enumerate(starts)]
    with pytest.raises(ComposeError):
        compose_shots(tmp_path, shots, voice_s)
    assert run.calls == []


def test_missing_image_is_refused_before_ffmpeg(tmp_path: Path, run: Run) -> None:
    with pytest.raises(ComposeError, match="missing"):
        compose_shots(tmp_path, [shot(jpg(tmp_path, "1.jpg"), 0.0), shot(tmp_path / "2.jpg", 3.0)])
    assert run.calls == []


def test_render_call_stays_inside_the_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    timeouts: list[float] = []

    def fake(args: list[str], *a: Any, **k: Any) -> subprocess.CompletedProcess[str]:
        timeouts.append(k["timeout"])
        (tmp_path / "o.mp4").write_bytes(b"mp4")
        return subprocess.CompletedProcess(args, 0, "", PASS1_LOG)

    monkeypatch.setattr(subprocess, "run", fake)
    compose_shots(tmp_path, [shot(jpg(tmp_path, "1.jpg"), 0.0)])
    assert timeouts and all(t <= c.COMPOSE_TIMEOUT_S for t in timeouts)


def expected_zoom(t: float, clip: tuple[float, float]) -> float:
    """The C1 zoom at video time `t` inside a clip spanning `clip` seconds (constants.py)."""
    p = (t - clip[0]) / (clip[1] - clip[0])
    u = p + c.CHAIN_SURGE * math.sin(2 * math.pi * p) / (2 * math.pi)
    return c.CHAIN_OPEN_ZOOM * (c.CHAIN_END_ZOOM / c.CHAIN_OPEN_ZOOM) ** u


@pytest.mark.heavy
def test_acceptance(tmp_path: Path) -> None:
    """Three synthetic paintings: frame count, picture changes on time, the C1 zoom and pan direction."""
    colours = ("C03030", "30A040", "3050C0")
    square = 256
    images = [make_painting(tmp_path / f"{i}.jpg", rgb, square) for i, rgb in enumerate(colours)]
    starts, voice_s, half = (0.0, 2.5, 5.0), 7.5, c.TRANSITION_S / 2
    shots = [shot(images[0], 0.0, "still"), shot(images[1], 2.5, "pan_right"),
             shot(images[2], 5.0, "pan_left")]
    out = compose_shots(tmp_path, shots, voice_s)

    assert abs(duration(out) - voice_s) <= c.DURATION_MATCH_TOLERANCE_S
    assert abs(frame_count(out) - round(voice_s * c.FPS)) <= 1
    for i, rgb in enumerate(colours):
        end = starts[i + 1] if i + 1 < len(starts) else voice_s
        for at in (starts[i] + half + 0.15, (starts[i] + end) / 2, end - half - 0.15):
            assert near(pixel(out, at, 40, 300), rgb), f"shot {i} at {at} s"

    clip = (0.0, starts[1] + half)
    base = square * CROP_SCALE
    widths = []
    for at in (0.1, 1.0, starts[1] - half - 0.1):
        left, right = white_run(out, at)
        widths.append(right - left)
        assert right - left == pytest.approx(base * expected_zoom(at, clip), rel=0.04), f"zoom at {at} s"
    assert widths == sorted(widths), "the push never pulls back inside a shot"

    for i, sign in ((1, -1), (2, 1)):  # pan_right moves the picture left, pan_left right
        end = starts[i + 1] if i + 1 < len(starts) else voice_s
        early, late = (sum(white_run(out, at)) / 2 for at in (starts[i] + half + 0.2, end - half - 0.2))
        assert sign * (late - early) > 5, f"shot {i} pans the right way"
