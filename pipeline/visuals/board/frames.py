"""The frame pool and the critic JPEG of the whiteboard (Phase 3i). p3i-retire-flat moves them here from
visuals/shots/__init__.py (`_frames`, `_write_frame`, `_naming_beat`, `jpeg`, `_encode`) with the frame
function as an argument, so they no longer know about shots. p3i-render renders through them.
Contract: signatures and docstrings are the Architect's.
"""

from collections.abc import Callable, Generator
from pathlib import Path

import numpy as np

Draw = Callable[[float], np.ndarray]
"""The (HEIGHT, WIDTH, 3) uint8 frame at video time t (seconds). It is pickled once into every worker,
so it is a module-level function or a functools.partial of one over picklable arguments."""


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
    raise NotImplementedError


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
    raise NotImplementedError
