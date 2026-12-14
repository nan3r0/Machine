"""Shared helpers of the toon scene and checks tests: the locked toon fixtures (tests/fixtures/toon) built
with dry timings (TOON_DRY_WORD_S a word, the spike's FAKE_WORD_S) and blob sprites (the spike's test
blob(): an outlined ellipse of the keyed sprites' width per unit of height), so no FFmpeg and no painted
sprite. No owner: it holds no tests. Locked.
"""

import re
from functools import cache
from pathlib import Path

import numpy as np

from pipeline import constants as c
from pipeline.render.captions_ass import build_ass
from pipeline.schema import Script, ToonScene, WordTiming
from pipeline.visuals.toon import scene as S
from pipeline.visuals.toon import sprites

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "toon"
WORD_S = c.TOON_DRY_WORD_S
ASPECT = {"iceberg": 1.6, "hydrophone": 1.26, "ship": 2.5}  # the keyed sprites' (spike REAL_ASPECT)


def blob(cast_id: str) -> sprites.Sprite:
    h = 300
    w = round(h * ASPECT.get(cast_id, 1.0))
    yy, xx = np.mgrid[0:h, 0:w]
    inside = ((xx + 0.5 - w / 2) / (w / 2)) ** 2 + ((yy + 0.5 - h / 2) / (h / 2)) ** 2 <= 1
    return sprites.Sprite(inside.astype(np.float32), inside & ~sprites.erode(inside, 4), cast_id)


def script(name: str) -> Script:
    return Script.model_validate_json((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def spec_of(sc: Script, i: int) -> ToonScene:
    return ToonScene.model_validate(sc.scenes[i].visual.data)


def dry(sc: Script) -> tuple[list[WordTiming], list[tuple[float, float]]]:
    words = sc.narration_words()
    timings = [WordTiming(word=w, start=i * WORD_S, end=(i + 1) * WORD_S) for i, w in enumerate(words)]
    starts = [0.0] + [timings[lo].start for lo, _ in S.word_ranges(sc)[1:]]
    voice_s = len(words) * WORD_S + c.TOON_DRY_TAIL_S
    return timings, list(zip(starts, [*starts[1:], voice_s], strict=True))


def build_of(sc: Script) -> S.Build:
    timings, windows = dry(sc)
    return S.build(sc, timings, windows, {m.id: blob(m.id) for m in sc.cast})


@cache
def built(name: str) -> S.Build:
    return build_of(script(name))


def captions(name: str) -> str:
    """build_ass of the dry timings, each caption moved down to TOON_CAPTION_Y (the toon captions' y)."""
    ass = build_ass(dry(script(name))[0])
    return re.sub(r"\\pos\(([\d.]+),[\d.]+\)", rf"\\pos(\1,{c.TOON_CAPTION_Y})", ass)
