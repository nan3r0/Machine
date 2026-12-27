"""Flux line-art sprites (Phase 3g), the cast of a script: what is left of the toon look after Phase 3i.

`load_sprites` and `dry_timings` are shared by the whiteboard's tracing, the critic frames and the key
check. Every step is called through its module (`sprites.load`), never imported by name, so tests can
replace it.
"""

from pathlib import Path

from pipeline import constants as c
from pipeline.schema import Script, WordTiming
from pipeline.visuals.toon import sprites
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
