"""The toon look (Phase 3g): Flux line-art sprites animated by code on their spoken words.

`render` is render_one's entry point; `load_sprites`, `dry_timings` and `windows` are shared by
`render` and the Workflow A dry build (`preflight.dry_flags`). Every step is called through its module
(`sprites.load`, `scene.build`, `scene.word_ranges`, `checks.check`, `layer.frames`,
`layer.knock_times`, `captions_ass.build_toon_ass`, `compose.compose_toon`), never imported by name,
so tests can replace them. A failure raises (ToonError, ComposeError) and is not caught here: at
render time it ends render_one with exit 2, like any failed step.
"""

from pathlib import Path

from pipeline import constants as c
from pipeline.render import captions_ass, compose
from pipeline.schema import Script, WordTiming
from pipeline.visuals.toon import checks, layer, scene, sprites
from pipeline.visuals.toon.sprites import Sprite


def load_sprites(script: Script, images: Path) -> dict[str, Sprite]:
    """Each cast member's sprite, cast order: `sprites.load(images / "<cast id>.jpg", cast id)[0]`.
    `sprites.load`'s ToonError (missing file, failed key) propagates; nothing is left out."""
    return {m.id: sprites.load(images / f"{m.id}.jpg", m.id)[0] for m in script.cast}


def dry_timings(script: Script) -> tuple[list[WordTiming], float]:
    """Timings with no voice (spike FAKE_WORD_S): word i of `script.narration_words()` from i x
    TOON_DRY_WORD_S to (i + 1) x TOON_DRY_WORD_S, and the voice length, the word count x TOON_DRY_WORD_S
    + TOON_DRY_TAIL_S."""
    words = script.narration_words()
    step = c.TOON_DRY_WORD_S
    timings = [WordTiming(word=w, start=i * step, end=(i + 1) * step) for i, w in enumerate(words)]
    return timings, len(words) * step + c.TOON_DRY_TAIL_S


def windows(script: Script, timings: list[WordTiming], end: float) -> list[tuple[float, float]]:
    """Each scene's [start, end) seconds, contiguous: scene 1 starts at 0, scene i > 1 at the start of
    its first word (`scene.word_ranges`), and the last ends at `end`, the voice length (the wav's, not
    timings[-1].end), so every frame compose writes has a scene and a camera."""
    starts = [0.0] + [timings[lo].start for lo, _ in scene.word_ranges(script)[1:]]
    return list(zip(starts, [*starts[1:], end], strict=True))


def render(script: Script, timings: list[WordTiming], voice: Path, images: Path, out_dir: Path,
           fonts_dir: Path) -> Path:
    """Render a toon script to out_dir/final.mp4 and return that path. In order: `load_sprites(script,
    images)`; the voice length from the `voice` wav; `scene.build(script, timings, windows(script,
    timings, voice length), sprites)`; `captions_ass.build_toon_ass(timings)`; `checks.check(build,
    captions)`, before any file is written; then under.ass, over.ass (the build's documents) and
    captions.ass written to `out_dir` as UTF-8; then `compose.compose_toon(voice, under, over, captions,
    frames, out_dir / "final.mp4", fonts_dir, out_dir / "logs" / "compose.log",
    layer.knock_times(build.scenes))`, where `frames(n)` is `layer.frames(build.scenes, n)`."""
    cast_sprites = load_sprites(script, images)
    voice_s = compose._wav_seconds(voice)
    build = scene.build(script, timings, windows(script, timings, voice_s), cast_sprites)
    captions = captions_ass.build_toon_ass(timings)
    checks.check(build, captions)
    under, over, captions_path = out_dir / "under.ass", out_dir / "over.ass", out_dir / "captions.ass"
    for path, text in ((under, build.under), (over, build.over), (captions_path, captions)):
        path.write_text(text, encoding="utf-8")
    return compose.compose_toon(
        voice,
        under,
        over,
        captions_path,
        lambda n: layer.frames(build.scenes, n),
        out_dir / "final.mp4",
        fonts_dir,
        out_dir / "logs" / "compose.log",
        layer.knock_times(build.scenes),
    )
