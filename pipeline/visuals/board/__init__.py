"""The whiteboard look B9 (Phase 3i): one hand-drawn canvas per video and one camera that never cuts.
The rules of the look are docs/DESIGN.md. Filled by p3i-render.
"""

from collections.abc import Sequence
from pathlib import Path

from pipeline.schema import Script, WordTiming


def render(script: Script, timings: Sequence[WordTiming], voice: Path, images: Path, out_dir: Path,
           fonts_dir: Path) -> Path:
    """Render out_dir/final.mp4 of `script` in the whiteboard look and return its path. render_one calls
    it for every script once p3i-retire-flat has merged. Until p3i-render builds it, it raises
    NotImplementedError, so no video can be rendered (owner, 2026-12-26)."""
    raise NotImplementedError("the whiteboard renderer is not built yet (p3i-render)")
