"""The whiteboard look B9 (Phase 3i): one hand-drawn canvas per video and one camera that never cuts.
The rules of the look are docs/DESIGN.md. Signatures and docstrings are the Architect's
(p3i-scene-contracts); p3i-render filled them.

Steps are called through their modules (`sprites.load`, `trace.trace`, `layout.layout`, `checks.problems`,
`ink.frame`, `frames.frames`, `frames.jpeg`, `captions_ass.build_board_ass`, `compose.compose_toon`,
`compose._wav_seconds`), never imported by name, so tests can replace them.

Command line (board/__main__.py), for previews and the visual QA render of p3i-render (gate G2 is the
later render with the Gemini voice, after p3i-voice-wire):
  python -m pipeline.visuals.board SCRIPT_JSON OUT_DIR [--dry]
"""

from collections.abc import Iterator, Sequence
from contextlib import ExitStack, closing
from pathlib import Path

import numpy as np

from pipeline import constants as c
from pipeline import schema
from pipeline.render import captions_ass, compose
from pipeline.schema import Script, WordTiming
from pipeline.visuals import ass_kit
from pipeline.visuals.board import camera, checks, frames, ink, layout, trace
from pipeline.visuals.board.types import Scene, judged_at
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.types import ToonError


def build(script: Script, timings: Sequence[WordTiming], images: Path, duration: float) -> Scene:
    """The checked scene of `script`: sprites.load(images/<cast id>.jpg, cast id), then trace.trace, for
    each cast id its plan draws (schema.board_cast_ids), once each and no others, then layout.layout
    with those drawings and `duration`, then checks.problems. Raises toon.types.ToonError when the
    script has no board (before anything is loaded), a drawn image is missing or fails its key or its
    trace, or checks finds any problem (every problem in the message, one a line)."""
    if script.board is None:
        raise ToonError("no whiteboard plan (board)")
    drawings = {cid: trace.trace(sprites.load(images / f"{cid}.jpg", cid)[0])
                for cid in dict.fromkeys(schema.board_cast_ids(script.board))}
    scene = layout.layout(script, timings, drawings, duration)
    found = checks.problems(scene)
    if found:
        raise ToonError("\n".join(found))
    return scene


def frame_at(scene: Scene, t: float) -> np.ndarray:
    """The (HEIGHT, WIDTH, 3) uint8 picture at video time `t`, captions not included:
    ink.frame(every Thing's draw(t).marks, in scene order, joined; camera.view_at(scene.keys, t))."""
    marks = [mark for thing in scene.things for mark in thing.draw(t).marks]
    return ink.frame(marks, camera.view_at(scene.keys, t))


def critic_frames(scene: Scene, captions: Path) -> list[bytes]:
    """One JPEG a plan beat, in beat order: frames.jpeg(frame_at(scene, t), captions, t) at
    t = types.judged_at(scene, i), so the critic sees the words a viewer sees."""
    times = [judged_at(scene, i) for i in range(len(scene.shows))]
    return [frames.jpeg(frame_at(scene, t), captions, t) for t in times]


class _Drawer:
    """The frame function of a render: builds the scene on its first call and keeps it, so each worker
    builds once. The scene (closures) is not pickled; the inputs are."""

    def __init__(self, script: Script, timings: Sequence[WordTiming], images: Path, duration: float) -> None:
        self.inputs = (script, list(timings), images, duration)
        self.scene: Scene | None = None

    def __getstate__(self) -> dict[str, object]:
        return {"inputs": self.inputs, "scene": None}

    def __call__(self, t: float) -> np.ndarray:
        if self.scene is None:
            self.scene = build(*self.inputs)
        return frame_at(self.scene, t)


def render(script: Script, timings: Sequence[WordTiming], voice: Path, images: Path, out_dir: Path,
           fonts_dir: Path) -> Path:
    """Render out_dir/final.mp4 of `script` in the whiteboard look and return its path. render_one calls
    it for every script that has a board.

    The video length is compose._wav_seconds(voice), the length compose_toon counts its frames from.
    `build` runs once here before anything is written, so a scene with problems raises ToonError and
    compose_toon is never called. Then writes out_dir/captions.ass (captions_ass.build_board_ass of
    `timings`, UTF-8) and out_dir/under.ass and out_dir/over.ass (ASS files with no Dialogue events),
    then critic_frames(the built scene, out_dir/captions.ass) as out_dir/critic/beat-NN.jpg (NN the plan
    beat from 00), so visual QA sees one frame a beat at the critic's time (p3i-look-contracts), and
    returns compose.compose_toon(voice, under, over, captions, frames, out_dir/final.mp4, fonts_dir,
    out_dir/logs/compose.log) with no knocks, where `frames(n)` is frames.frames(draw, n) and `draw`
    builds the scene once in each worker and returns frame_at (a picklable object: closures do not
    pickle). Raises ToonError from `build` and ComposeError from the compose."""
    length = compose._wav_seconds(voice)
    scene = build(script, timings, images, length)
    under, over, captions = out_dir / "under.ass", out_dir / "over.ass", out_dir / "captions.ass"
    texts = (ass_kit.header(), ass_kit.header(), captions_ass.build_board_ass(list(timings)))
    for path, text in zip((under, over, captions), texts, strict=True):
        path.write_text(text, encoding="utf-8")
    (out_dir / "critic").mkdir(exist_ok=True)
    for beat, jpeg in enumerate(critic_frames(scene, captions)):
        (out_dir / "critic" / f"beat-{beat:02d}.jpg").write_bytes(jpeg)
    draw = _Drawer(script, timings, images, length)
    with ExitStack() as cleanup:  # compose stops reading the frames on an error, so close them here

        def pooled(n: int) -> Iterator[bytes]:
            return cleanup.enter_context(closing(frames.frames(draw, n)))

        return compose.compose_toon(voice, under, over, captions, pooled, out_dir / "final.mp4", fonts_dir,
                                    out_dir / "logs" / "compose.log", timeout_s=c.SHOTS_RENDER_TIMEOUT_S)
