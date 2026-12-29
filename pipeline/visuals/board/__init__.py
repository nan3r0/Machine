"""The whiteboard look B9 (Phase 3i): one hand-drawn canvas per video and one camera that never cuts.
The rules of the look are docs/DESIGN.md. Filled by p3i-render; signatures and docstrings are the
Architect's (p3i-scene-contracts).

Steps are called through their modules (`sprites.load`, `trace.trace`, `layout.layout`, `checks.problems`,
`ink.frame`, `frames.frames`, `frames.jpeg`, `captions_ass.build_board_ass`, `compose.compose_toon`,
`compose._wav_seconds`), never imported by name, so tests can replace them.

Command line (board/__main__.py), for previews and the visual QA render of p3i-render (gate G2 is the
later render with the Gemini voice, after p3i-voice-wire):
  python -m pipeline.visuals.board SCRIPT_JSON OUT_DIR [--dry]
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from pipeline.schema import Script, WordTiming
from pipeline.visuals.board.types import Scene


def build(script: Script, timings: Sequence[WordTiming], images: Path, duration: float) -> Scene:
    """The checked scene of `script`: sprites.load(images/<cast id>.jpg, cast id), then trace.trace, for
    each cast id its plan draws (schema.board_cast_ids), once each and no others, then layout.layout
    with those drawings and `duration`, then checks.problems. Raises toon.types.ToonError when the
    script has no board (before anything is loaded), a drawn image is missing or fails its key or its
    trace, or checks finds any problem (every problem in the message, one a line)."""
    raise NotImplementedError("p3i-render")


def frame_at(scene: Scene, t: float) -> np.ndarray:
    """The (HEIGHT, WIDTH, 3) uint8 picture at video time `t`, captions not included:
    ink.frame(every Thing's draw(t).marks, in scene order, joined; camera.view_at(scene.keys, t))."""
    raise NotImplementedError("p3i-render")


def critic_frames(scene: Scene, captions: Path) -> list[bytes]:
    """One JPEG a plan beat, in beat order: frames.jpeg(frame_at(scene, t), captions, t) at
    t = types.judged_at(scene, i), so the critic sees the words a viewer sees."""
    raise NotImplementedError("p3i-render")


def render(script: Script, timings: Sequence[WordTiming], voice: Path, images: Path, out_dir: Path,
           fonts_dir: Path) -> Path:
    """Render out_dir/final.mp4 of `script` in the whiteboard look and return its path. render_one calls
    it for every script that has a board.

    The video length is compose._wav_seconds(voice), the length compose_toon counts its frames from.
    `build` runs once here before anything is written, so a scene with problems raises ToonError and
    compose_toon is never called. Then writes out_dir/captions.ass (captions_ass.build_board_ass of
    `timings`, UTF-8) and out_dir/under.ass and out_dir/over.ass (ASS files with no Dialogue events),
    and returns compose.compose_toon(voice, under, over, captions, frames, out_dir/final.mp4, fonts_dir,
    out_dir/logs/compose.log) with no knocks, where `frames(n)` is frames.frames(draw, n) and `draw` is
    a functools.partial of a module-level function over the script, the timings, `images` and the
    length (closures do not pickle), which builds the scene once in each worker and returns frame_at.
    Raises ToonError from `build` and ComposeError from the compose."""
    raise NotImplementedError("the whiteboard renderer is not built yet (p3i-render)")
