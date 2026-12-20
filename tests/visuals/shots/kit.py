"""Shared helpers of the Phase 3h shot tests: the locked fixture tests/fixtures/shots/blood-falls.json
(blood-falls with a 12-beat ShotPlan using all 11 kinds), blob sprites (an outlined ellipse, as
toon_kit.blob) and pixel measures. No owner: it holds no tests. Locked.
"""

from pathlib import Path

import numpy as np

from pipeline import constants as c
from pipeline.schema import Script, WordTiming
from pipeline.visuals.shots.types import Ctx, Layer
from pipeline.visuals.toon import sprites

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "shots" / "blood-falls.json"


def script() -> Script:
    return Script.model_validate_json(FIXTURE.read_text(encoding="utf-8"))


def blob(cast_id: str, h: int = 240, aspect: float = 1.0) -> sprites.Sprite:
    w = round(h * aspect)
    yy, xx = np.mgrid[0:h, 0:w]
    inside = ((xx + 0.5 - w / 2) / (w / 2)) ** 2 + ((yy + 0.5 - h / 2) / (h / 2)) ** 2 <= 1
    return sprites.Sprite(inside.astype(np.float32), inside & ~sprites.erode(inside, 4), cast_id)


LONG = c.SHOT_REVEAL_S / c.CRITIC_FRAME_AT  # a beat long enough that the shot clock is real time


def ctx(ids: list[str], tint: str = "gold", length: float = LONG,
        words: list[WordTiming] | None = None) -> Ctx:
    return Ctx({i: blob(i) for i in ids}, {i: tint for i in ids}, length, words or [])


def opaque(layer: Layer) -> np.ndarray:
    """Boolean mask of fully opaque pixels."""
    return layer[..., 3] >= 254.5


def area(layer: Layer) -> int:
    return int((layer[..., 3] > 0).sum())


def centroid(layer: Layer) -> tuple[float, float]:
    """(x, y) of the alpha-weighted middle; asserts something is drawn."""
    a = layer[..., 3]
    total = float(a.sum())
    assert total > 0, "nothing drawn"
    yy, xx = np.mgrid[0 : c.HEIGHT, 0 : c.WIDTH]
    return float((xx * a).sum() / total), float((yy * a).sum() / total)


def has_rgb(layer: Layer, rgb: tuple[int, int, int], tol: float = 12.0) -> bool:
    """Some fully opaque pixel within `tol` of `rgb` on every channel."""
    px = layer[opaque(layer)][:, :3]
    return bool((np.abs(px - np.array(rgb, np.float32)) <= tol).all(axis=1).any())
