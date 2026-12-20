"""The shot library renderer (Phase 3h, task p3h-render): a script with `shots` renders as one shot per
beat in the channel look. Drawers are looked up in DRAWERS and called through their modules, so tests
can replace them. Contract: signatures and docstrings are the Architect's; DRAWERS and TEXTERS are
filled by p3h-render.

Usage (Workflow A frames job, keyless, no secret): python -m pipeline.visuals.shots SCRIPTS_DIR
IMAGES_DIR OUT_DIR writes OUT_DIR/<script id>/<beat>.jpg, the critic frames of every script with shots.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from pipeline.schema import Script, Shot, WordTiming
from pipeline.visuals.shots.types import Drawer, Texter
from pipeline.visuals.toon.sprites import Sprite

Window = tuple[float, float, Shot]

DRAWERS: dict[str, Drawer] = {}
"""Every shot kind (the schema's Shot union) to its drawer in posed, moving or act."""
TEXTERS: dict[str, Texter] = {}
"""The kinds that show text: many (posed.many_texts) and timeline (moving.timeline_texts)."""


def windows(script: Script, timings: Sequence[WordTiming], voice_s: float) -> list[Window]:
    """(start, end, shot) for every beat of validate.beats(script), in order, then the loop line with
    `shots.beats[0]` (the hook's shot, so the last frame flows into the first). Beat 0 starts at 0;
    every later window starts at its first word's timing; each ends where the next starts and the
    last at `voice_s`. Raises ToonError when the script has no shots or the plan's beat count is not
    the beat split's."""
    raise NotImplementedError


def critic_times(wins: Sequence[Window]) -> list[float]:
    """One time per director beat (the loop window left out): start + CRITIC_FRAME_AT x length."""
    raise NotImplementedError


def frame_at(script: Script, wins: Sequence[Window], timings: Sequence[WordTiming],
             sprites: Mapping[str, Sprite], t: float) -> np.ndarray:
    """The (HEIGHT, WIDTH, 3) uint8 frame at video time `t`: the window holding `t` (the last one past
    its end), its drawer with t - start and a Ctx of the sprites, the plan's tints, the window length
    and the window's words timed from its start; then look.compose with the plan's setting and the
    shot's `dust` (False for kinds without one)."""
    raise NotImplementedError


def over_ass(wins: Sequence[Window]) -> str:
    """An ASS document (render.captions_ass header conventions, WIDTH x HEIGHT) whose events are the
    TEXTERS events of every window, each given its window's start and end."""
    raise NotImplementedError


def jpeg(frame: np.ndarray) -> bytes:
    """`frame` as a JPEG CRITIC_FRAME_W wide (height to scale), made by one subprocess.run of FFmpeg
    with rgb24 on stdin and the JPEG on stdout (argument list, -hide_banner -loglevel error, mjpeg
    -q:v CRITIC_FRAME_JPEG_QUALITY, timeout=COMPOSE_TIMEOUT_S). Raises ComposeError on a non-zero
    exit, a timeout or output that does not start with the JPEG magic bytes or is over
    CRITIC_FRAME_MAX_BYTES."""
    raise NotImplementedError


def critic_frames(script: Script, images: Path) -> list[bytes]:
    """The critic's frames: toon.load_sprites, toon.dry_timings, windows, then jpeg(frame_at(...)) at
    each critic_times entry. Needs no voice and no key."""
    raise NotImplementedError


def render(script: Script, timings: Sequence[WordTiming], voice: Path, images: Path, out_dir: Path,
           fonts_dir: Path) -> Path:
    """Render out_dir/final.mp4 and return it: toon.load_sprites; windows (voice length from the wav);
    over.ass from over_ass, an under.ass with no events, captions.ass from
    captions_ass.build_toon_ass(timings), all UTF-8 in out_dir; then compose.compose_toon with frames
    from SHOTS_WORKERS processes, each frame_at as opaque RGBA bytes in order, no knocks, and
    timeout_s=SHOTS_RENDER_TIMEOUT_S. ToonError and ComposeError propagate."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    """CLI (see the module docstring). Scripts without shots are skipped. A script whose frames fail
    (ToonError, ComposeError) gets no folder and one stderr line naming it and the error; the rest go
    on. Returns 0 when it ran, 2 for a missing folder or a script that does not parse."""
    raise NotImplementedError
