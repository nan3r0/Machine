"""The frame pool and the critic JPEG of the whiteboard (Phase 3i), moved from visuals/shots/__init__.py
(p3i-retire-flat) with the frame function as an argument, so they no longer know about shots.
p3i-render renders through them.
"""

import multiprocessing
import subprocess
import time
from collections import deque
from collections.abc import Callable, Generator, Iterator
from concurrent.futures import Future, ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from pipeline import constants as c
from pipeline.render import compose
from pipeline.render.compose import ComposeError
from pipeline.visuals.toon.types import ToonError

Draw = Callable[[float], np.ndarray]
"""The (HEIGHT, WIDTH, 3) uint8 frame at video time t (seconds). It is pickled once into every worker,
so it is a module-level function or a functools.partial of one over picklable arguments."""

_draw: Draw | None = None  # what a worker draws, sent once so a cache inside it holds across frames


def _init_worker(draw: Draw) -> None:
    global _draw
    _draw = draw


def _write_frame(i: int, folder: str) -> str:
    """Draw frame `i` in a worker, write its opaque RGBA bytes to a file in `folder` and return its name.
    An error is cut short, with no cause attached: the result pipe carries it twice, as the error and in
    its traceback."""
    if _draw is None:
        raise RuntimeError("worker started without a frame function")
    name = f"{i}.rgba"
    try:
        frame = _draw(i / c.FPS)
        Path(folder, name).write_bytes(np.dstack([frame, np.full(frame.shape[:2], 255, np.uint8)]).tobytes())
    except Exception as exc:
        raise ToonError(f"{type(exc).__name__}: {exc}"[:c.SHOTS_ERROR_CHARS]) from None
    return name


@contextmanager
def _naming_frame(i: int) -> Iterator[None]:
    """Errors of frame `i` as `frames` raises them, with the frame they belong to."""
    where = f"frame {i} at {i / c.FPS:.2f} s"
    try:
        yield
    except TimeoutError as exc:
        raise ComposeError(f"{where}: frames timed out after {c.SHOTS_RENDER_TIMEOUT_S} s") from exc
    except Exception as exc:
        raise ToonError(f"{where}: {type(exc).__name__}: {exc}") from exc


def frames(draw: Draw, n: int) -> Generator[bytes, None, None]:
    """Frames 0 to n - 1 in order, frame i being draw(i / FPS) as opaque RGBA bytes (alpha 255), drawn by
    SHOTS_WORKERS processes of a concurrent.futures.ProcessPoolExecutor. Workers are spawned on every OS:
    a fork would copy the voice models' threads and hold FFmpeg's stdin open. `draw` is sent once, with
    the pool's initializer.

    A worker writes its frame to a file in a TemporaryDirectory and returns only the name; the file is
    deleted once read, the folder on every way out. Frame bytes never go through the pool's result pipe:
    killing a worker in the middle of a long message hangs the pool's shutdown on Linux. Only a few
    frames (at most 2 x SHOTS_WORKERS) are drawn ahead, so a slow reader cannot fill the disk.

    Any error of a frame, a dead worker or a pool that breaks before a submit raises
    toon.types.ToonError naming the first frame not delivered ("frame <i> at <t> s", t to 2 decimals)
    and the error's type and message; a worker's error
    is cut to SHOTS_ERROR_CHARS, with no cause attached, before it is sent. Frames still missing
    SHOTS_RENDER_TIMEOUT_S after the start raise render.compose.ComposeError. The workers are stopped
    (killed, then the pool shut down) on any error and when the generator is closed."""
    deadline = time.monotonic() + c.SHOTS_RENDER_TIMEOUT_S
    others = set(multiprocessing.active_children())
    ahead: deque[Future[str]] = deque()
    with TemporaryDirectory(prefix="frames-") as folder:  # outermost: removed after the workers stop
        spawn = multiprocessing.get_context("spawn")
        pool = ProcessPoolExecutor(c.SHOTS_WORKERS, spawn, _init_worker, (draw,))
        try:
            for i in range(n):
                with _naming_frame(i):
                    while len(ahead) < min(2 * c.SHOTS_WORKERS, n - i):
                        ahead.append(pool.submit(_write_frame, i + len(ahead), folder))
                    name = ahead.popleft().result(timeout=max(0.0, deadline - time.monotonic()))
                    path = Path(folder, name)
                    data = path.read_bytes()
                    path.unlink()
                yield data
        except BaseException:
            for child in set(multiprocessing.active_children()) - others:
                child.kill()
            raise
        finally:
            pool.shutdown(cancel_futures=True)


def jpeg(frame: np.ndarray, over: Path, t: float) -> bytes:
    """`frame` (the picture at video time `t`) with the events of the ASS file `over` that show at `t`
    burned in, as a JPEG CRITIC_FRAME_W wide (height to scale): the critic sees dates and numbers as a
    viewer does. subprocess.run of FFmpeg with rgb24 on stdin and the JPEG on stdout (argument list,
    -hide_banner -loglevel error, timeout=COMPOSE_TIMEOUT_S); the filter gives the frame the time `t`,
    burns `over` with the subtitles filter (path and FONTS_DIR escaped as compose does) and then scales.
    Made at the first -q:v of CRITIC_FRAME_JPEG_QUALITIES whose JPEG is at most CRITIC_FRAME_MAX_BYTES;
    only a JPEG that is too big is made again. Raises render.compose.ComposeError on a non-zero exit, a
    timeout, FFmpeg that cannot start, output that does not start with the JPEG magic bytes, or when no
    quality fits."""
    fontsdir = compose._quote_filter_arg(Path(c.FONTS_DIR))
    # settb: raw video counts time in 1/25 s, too coarse for `t`.
    graph = (f"settb=AVTB,setpts={t:.3f}/TB,"
             f"subtitles=filename={compose.subtitles_filter_value(over)}:fontsdir={fontsdir},"
             f"setpts=0,scale={c.CRITIC_FRAME_W}:-2")
    for quality in c.CRITIC_FRAME_JPEG_QUALITIES:
        data = _encode(frame, graph, quality)
        if len(data) <= c.CRITIC_FRAME_MAX_BYTES:
            return data
    raise ComposeError(f"critic frame at {t:.2f} s: {len(data)} bytes at the lowest quality, too big")


def _encode(frame: np.ndarray, graph: str, quality: int) -> bytes:
    """`frame` through the filters of `graph` as a JPEG at `quality`; raises as `jpeg` does."""
    args = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{c.WIDTH}x{c.HEIGHT}", "-i", "pipe:0",
        "-vf", graph, "-frames:v", "1",
        "-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-q:v", str(quality),
        "-f", "image2pipe", "pipe:1",
    ]
    try:
        result = subprocess.run(args, input=frame.tobytes(), capture_output=True, timeout=c.COMPOSE_TIMEOUT_S)
    except subprocess.TimeoutExpired as exc:
        raise ComposeError(f"ffmpeg timed out after {c.COMPOSE_TIMEOUT_S} s on a critic frame") from exc
    except OSError as exc:
        raise ComposeError(f"could not run ffmpeg: {exc}") from exc
    if result.returncode != 0:
        tail = compose._tail(result.stderr.decode("utf-8", errors="replace"))
        raise ComposeError(f"ffmpeg exited {result.returncode} on a critic frame:\n{tail}")
    if not result.stdout.startswith(b"\xff\xd8\xff"):
        raise ComposeError(f"bad critic frame: {len(result.stdout)} bytes, not a JPEG")
    return result.stdout
