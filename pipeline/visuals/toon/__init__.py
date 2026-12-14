"""The toon look (Phase 3g): Flux line-art sprites animated by code on their spoken words.

The entry points p3g-wire fills (contract): `render` for render_one, and `load_sprites`, `dry_timings`
and `windows`, which `render` and the Workflow A dry build (`preflight.dry_flags`) share. Every step is
called through its module (`sprites.load`, `scene.build`, `scene.word_ranges`, `checks.check`,
`layer.frames`, `layer.knock_times`, `captions_ass.build_toon_ass`, `compose.compose_toon`), never
imported by name, so tests can replace them. A failure raises (ToonError, ComposeError) and is not
caught here: at render time it ends render_one with exit 2, like any failed step.
"""

from pathlib import Path

from pipeline.schema import Script, WordTiming
from pipeline.visuals.toon.sprites import Sprite


def load_sprites(script: Script, images: Path) -> dict[str, Sprite]:
    """Each cast member's sprite, cast order: `sprites.load(images / "<cast id>.jpg", cast id)[0]`.
    `sprites.load`'s ToonError (missing file, failed key) propagates; nothing is left out."""
    raise NotImplementedError("p3g-wire")


def dry_timings(script: Script) -> tuple[list[WordTiming], float]:
    """Timings with no voice (spike FAKE_WORD_S): word i of `script.narration_words()` from i x
    TOON_DRY_WORD_S to (i + 1) x TOON_DRY_WORD_S, and the voice length, the word count x TOON_DRY_WORD_S
    + TOON_DRY_TAIL_S."""
    raise NotImplementedError("p3g-wire")


def windows(script: Script, timings: list[WordTiming], end: float) -> list[tuple[float, float]]:
    """Each scene's [start, end) seconds, contiguous: scene 1 starts at 0, scene i > 1 at the start of
    its first word (`scene.word_ranges`), and the last ends at `end`, the voice length (the wav's, not
    timings[-1].end), so every frame compose writes has a scene and a camera."""
    raise NotImplementedError("p3g-wire")


def render(script: Script, timings: list[WordTiming], voice: Path, images: Path, out_dir: Path,
           fonts_dir: Path) -> Path:
    """Render a toon script to out_dir/final.mp4 and return that path. In order: `load_sprites(script,
    images)`; the voice length from the `voice` wav; `scene.build(script, timings, windows(script,
    timings, voice length), sprites)`; `captions_ass.build_toon_ass(timings)`; `checks.check(build,
    captions)`, before any file is written; then under.ass, over.ass (the build's documents) and
    captions.ass written to `out_dir` as UTF-8; then `compose.compose_toon(voice, under, over, captions,
    frames, out_dir / "final.mp4", fonts_dir, out_dir / "logs" / "compose.log",
    layer.knock_times(build.scenes))`, where `frames(n)` is `layer.frames(build.scenes, n)`."""
    raise NotImplementedError("p3g-wire")
