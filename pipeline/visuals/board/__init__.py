"""The whiteboard look B9 (Phase 3i): one hand-drawn canvas per video and one camera that never cuts.
The rules of the look are docs/DESIGN.md. Filled by p3i-render; signatures and docstrings are the
Architect's (p3i-scene-contracts).

Command line (board/__main__.py, p3i-render), for previews and the G2 run:
  python -m pipeline.visuals.board SCRIPT_JSON OUT_DIR [--dry]
renders SCRIPT_JSON (a Script with a `board`) to OUT_DIR/final.mp4 with its images from IMAGES_DIR/<id>.
--dry uses toon.dry_timings and a silent voice of that length, so no model loads. Exit 0 when rendered,
2 with one line on stderr for a script that does not parse, has no board, or a scene with problems.
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from pipeline.schema import Script, WordTiming
from pipeline.visuals.board.types import Scene


def build(script: Script, timings: Sequence[WordTiming], images: Path, duration: float) -> Scene:
    """The checked scene of `script`: traces images/<cast id>.jpg (toon.sprites.load, then trace.trace)
    for the cast ids its plan draws (schema.board_cast_ids) and no others, then layout.layout. Raises
    toon.types.ToonError when the script has no board, a drawn image is missing or fails its key, or
    checks.problems finds any problem (all of them in the message, one a line)."""
    raise NotImplementedError("p3i-render")


def frame_at(scene: Scene, t: float) -> np.ndarray:
    """The (HEIGHT, WIDTH, 3) uint8 picture at video time `t`, captions not included: every Thing's
    draw(t) marks in scene order through ink.frame at the camera's view at `t` (the keys eased with
    camera.py)."""
    raise NotImplementedError("p3i-render")


def critic_frames(scene: Scene, captions: Path) -> list[bytes]:
    """One JPEG a plan beat, at types.judged_at(scene, i), each frames.jpeg(frame_at(...), captions, t),
    so the critic sees the words a viewer sees."""
    raise NotImplementedError("p3i-render")


def render(script: Script, timings: Sequence[WordTiming], voice: Path, images: Path, out_dir: Path,
           fonts_dir: Path) -> Path:
    """Render out_dir/final.mp4 of `script` in the whiteboard look and return its path. render_one calls
    it for every script. Builds the scene with `build` before any frame is drawn, writes
    out_dir/captions.ass (captions_ass.build_board_ass of `timings`), and composes through
    compose.compose_toon (`under` and `over` ASS files with no events, no knocks) with
    board/frames.frames over a module-level frame function (each worker builds
    the scene once; closures do not pickle), its log at out_dir/logs/compose.log. Raises ToonError from
    `build` and ComposeError from the compose. Until p3i-render builds it, it raises
    NotImplementedError, so no video can be rendered (owner, 2026-12-26)."""
    raise NotImplementedError("the whiteboard renderer is not built yet (p3i-render)")
