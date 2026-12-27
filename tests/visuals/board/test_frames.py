"""Locked tests of pipeline/visuals/board/frames.py (task p3i-retire-flat): the frame pool and the critic
JPEG, ported from the shot renderer's tests (tests/visuals/shots/test_render.py and test_polish.py at
9a38190) with a plain frame function in place of the shot library.

Every frame function here lives at module level, so the spawned workers can unpickle it, and every pool
test runs in a thread with a time limit, so a pool that never stops fails instead of hanging the run.
"""

import functools
import os
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import connection
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.render import compose
from pipeline.visuals import ass_kit
from pipeline.visuals.board import frames
from pipeline.visuals.toon.types import ToonError

JPEG = b"\xff\xd8\xff"


def shade(t: float) -> np.ndarray:
    """A frame whose every frame number has its own colour, so order and content can be checked."""
    i = round(t * c.FPS)
    return np.full((c.HEIGHT, c.WIDTH, 3), (i * 37 % 256, i * 11 % 256, i % 256), np.uint8)


def fails_from(first: int, t: float) -> np.ndarray:
    if round(t * c.FPS) >= first:
        raise ValueError("the drawer broke")
    return shade(t)


def dies_from(first: int, t: float) -> np.ndarray:
    """Ends the worker at frame `first`, as an out-of-memory kill would."""
    if round(t * c.FPS) >= first:
        os._exit(9)
    return shade(t)


def shouts_from(first: int, t: float) -> np.ndarray:
    """Fails with a message far longer than a pipe write."""
    if round(t * c.FPS) >= first:
        raise ValueError("why it failed " + "\N{SNOWMAN WITHOUT SNOW}\N{GRINNING FACE}" * 50_000)
    return shade(t)


def sleeps(t: float) -> np.ndarray:
    time.sleep(60)
    return shade(t)


def in_time(work: Callable[[], object]) -> None:
    """Run `work` in a daemon thread, so a pool that never stops fails the test and does not hang the run."""
    raised: list[BaseException] = []

    def run() -> None:
        try:
            work()
        except BaseException as error:
            raised.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(90)
    assert not thread.is_alive(), "the worker pool hangs"
    if raised:
        raise raised[0]


def pooled(monkeypatch: pytest.MonkeyPatch, draw: frames.Draw, n: int) -> list[bytes]:
    """The `n` frames of `draw` from 2 workers, read to the end in time."""
    monkeypatch.setattr(c, "SHOTS_WORKERS", 2)
    got: list[bytes] = []
    in_time(lambda: got.extend(frames.frames(draw, n)))
    return got


def pipe_sizes(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The byte size of every message read from a pool's result pipe from now on."""
    sizes: list[int] = []
    pipe = getattr(connection, "PipeConnection", None) or connection.Connection  # Windows, POSIX
    read = pipe._recv_bytes

    def measured(self: Any, maxsize: int | None = None) -> Any:
        message = read(self, maxsize)
        sizes.append(message.getbuffer().nbytes)
        return message

    monkeypatch.setattr(pipe, "_recv_bytes", measured)
    return sizes


def test_acceptance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Pooled frames are the frame function's, in order, opaque, and never cross the result pipe: a
    worker killed while it sends a message longer than PIPE_BUF leaves the pool's reader waiting for the
    rest for ever, and with it shutdown (reproduced on Linux 2026-12-26: 10 hangs in 15). No frame file
    is left behind."""
    sizes = pipe_sizes(monkeypatch)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    n = 7
    got = pooled(monkeypatch, shade, n)
    assert len(got) == n
    for i, data in enumerate(got):
        rgba = np.frombuffer(data, np.uint8).reshape(c.HEIGHT, c.WIDTH, 4)
        assert (rgba[..., 3] == 255).all()
        assert np.array_equal(rgba[..., :3], shade(i / c.FPS)), i
    assert sizes and max(sizes) <= 4096, "PIPE_BUF on Linux"
    assert not list(tmp_path.iterdir()), "no frame files left behind"


def test_a_closed_generator_stops_its_workers(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(c, "SHOTS_WORKERS", 2)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    def first_then_close() -> None:
        gen = frames.frames(shade, 50)
        next(gen)
        gen.close()

    in_time(first_then_close)
    assert not list(tmp_path.iterdir()), "no frame files left behind"


def test_a_failed_frame_names_it_and_leaves_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    where = f"frame 3 at {3 / c.FPS:.2f} s"
    with pytest.raises(ToonError, match=rf"{where}\b.*ValueError.*the drawer broke"):
        pooled(monkeypatch, functools.partial(fails_from, 3), 12)
    assert not list(tmp_path.iterdir()), "no frame files left behind"


def test_a_dead_worker_is_a_toon_error_that_names_a_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ToonError, match=r"frame \d+ at "):
        pooled(monkeypatch, functools.partial(dies_from, 2), 12)


def test_a_pool_that_breaks_before_a_submit_is_a_toon_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(self: Any, *args: Any, **kwargs: Any) -> Any:
        raise BrokenProcessPool("a child process terminated abruptly")

    monkeypatch.setattr(ProcessPoolExecutor, "submit", broken)
    with pytest.raises(ToonError, match=r"frame 0 at 0\.00 s"):
        pooled(monkeypatch, shade, 3)


def test_a_long_worker_error_is_cut_before_the_result_pipe(monkeypatch: pytest.MonkeyPatch) -> None:
    sizes = pipe_sizes(monkeypatch)
    with pytest.raises(ToonError, match=r"frame 3 at .*ValueError.*why it failed") as caught:
        pooled(monkeypatch, functools.partial(shouts_from, 3), 12)
    assert len(str(caught.value)) < 1000
    assert sizes and max(sizes) <= 4096, "PIPE_BUF on Linux"


def test_frames_still_missing_at_the_budget_are_a_compose_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(c, "SHOTS_RENDER_TIMEOUT_S", 1)
    with pytest.raises(compose.ComposeError):
        pooled(monkeypatch, sleeps, 3)


# the critic JPEG


def gray(data: bytes) -> np.ndarray:
    """A critic JPEG's pixels as (height, CRITIC_FRAME_W) uint8."""
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "mjpeg", "-i", "pipe:0",
            "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
    run = subprocess.run(args, input=data, capture_output=True, check=True, timeout=60)
    return np.frombuffer(run.stdout, np.uint8).reshape(-1, c.CRITIC_FRAME_W)


def year_ass(path: Path) -> Path:
    """An ASS file whose one event, black "1911" in the middle, shows from 1 s to 2 s."""
    event = ass_kit.text_event("1911", 1.0, 2.0, 0, (c.WIDTH / 2, c.HEIGHT / 2), 160, "000000")
    path.write_text(ass_kit.header() + event + "\n", encoding="utf-8")
    return path


@pytest.mark.heavy
def test_jpeg_burns_the_text_of_its_time_into_the_frame(tmp_path: Path) -> None:
    """On a grey frame the only ink, light or dark, is the year, and only while its event shows."""
    over = year_ass(tmp_path / "over.ass")
    grey = np.full((c.HEIGHT, c.WIDTH, 3), 128, np.uint8)
    ink = {t: int((abs(gray(frames.jpeg(grey, over, t)).astype(int) - 128) > 60).sum()) for t in (0.5, 1.5)}
    assert ink[0.5] == 0 and ink[1.5] > 500


@pytest.mark.heavy
def test_jpeg_fits_a_busy_grainy_frame(tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    board = np.linspace(200, 255, c.WIDTH)[None, :, None] + rng.normal(0, 8, (c.HEIGHT, c.WIDTH, 3))
    board[::40] = 20  # pen lines across the board
    data = frames.jpeg(board.clip(0, 255).astype(np.uint8), year_ass(tmp_path / "over.ass"), 1.5)
    assert data.startswith(JPEG) and len(data) <= c.CRITIC_FRAME_MAX_BYTES
    assert gray(data).shape == (c.HEIGHT * c.CRITIC_FRAME_W // c.WIDTH, c.CRITIC_FRAME_W)


def fake_ffmpeg(monkeypatch: pytest.MonkeyPatch, *sizes: int,
                code: int = 0) -> list[tuple[Any, dict[str, Any]]]:
    """subprocess.run gives a JPEG of each size in turn (the last one for good); returns the calls."""
    calls: list[tuple[Any, dict[str, Any]]] = []

    def fake_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        size = sizes[min(len(calls), len(sizes) - 1)]
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, code, JPEG + b"\x00" * (size - len(JPEG)), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


def quality(args: list[str]) -> int:
    return int(args[args.index("-q:v") + 1])


BLACK = np.zeros((c.HEIGHT, c.WIDTH, 3), np.uint8)


def test_jpeg_runs_ffmpeg_with_an_argument_list(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls = fake_ffmpeg(monkeypatch, 20)
    assert frames.jpeg(BLACK, tmp_path / "over.ass", 7.5).startswith(JPEG)
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert isinstance(args, list) and not kwargs.get("shell")
    assert "-hide_banner" in args and quality(args) == c.CRITIC_FRAME_JPEG_QUALITIES[0]
    assert any(str(c.CRITIC_FRAME_W) in a for a in args) and kwargs.get("timeout")
    graph = next(a for a in args if "over.ass" in a)
    assert "subtitles=" in graph and "fontsdir=" in graph and "7.5" in graph
    assert graph.index("subtitles=") < graph.index("scale="), "text is burned at full size, then scaled"


def test_an_oversized_jpeg_is_made_again_at_a_lower_quality(monkeypatch: pytest.MonkeyPatch,
                                                            tmp_path: Path) -> None:
    calls = fake_ffmpeg(monkeypatch, c.CRITIC_FRAME_MAX_BYTES + 1, c.CRITIC_FRAME_MAX_BYTES)
    assert len(frames.jpeg(BLACK, tmp_path / "over.ass", 0.0)) == c.CRITIC_FRAME_MAX_BYTES
    assert [quality(args) for args, _ in calls] == list(c.CRITIC_FRAME_JPEG_QUALITIES[:2])


def test_jpeg_fails_when_no_quality_fits_and_never_retries_a_failed_ffmpeg(monkeypatch: pytest.MonkeyPatch,
                                                                           tmp_path: Path) -> None:
    calls = fake_ffmpeg(monkeypatch, c.CRITIC_FRAME_MAX_BYTES + 1)
    with pytest.raises(compose.ComposeError):
        frames.jpeg(BLACK, tmp_path / "over.ass", 0.0)
    assert [quality(args) for args, _ in calls] == list(c.CRITIC_FRAME_JPEG_QUALITIES)
    calls = fake_ffmpeg(monkeypatch, 20, code=1)
    with pytest.raises(compose.ComposeError):
        frames.jpeg(BLACK, tmp_path / "over.ass", 0.0)
    assert len(calls) == 1


@pytest.mark.parametrize("error", [OSError("no ffmpeg"), subprocess.TimeoutExpired("ffmpeg", 1)])
def test_jpeg_turns_ffmpeg_that_cannot_run_into_a_compose_error(monkeypatch: pytest.MonkeyPatch,
                                                                tmp_path: Path, error: Exception) -> None:
    def fake_run(args: Any, **kwargs: Any) -> Any:
        raise error

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(compose.ComposeError):
        frames.jpeg(BLACK, tmp_path / "over.ass", 0.0)


def test_jpeg_refuses_output_that_is_not_a_jpeg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(subprocess, "run",
                        lambda args, **kw: subprocess.CompletedProcess(args, 0, b"not a jpeg", b""))
    with pytest.raises(compose.ComposeError):
        frames.jpeg(BLACK, tmp_path / "over.ass", 0.0)
