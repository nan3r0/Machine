"""Smoke test for the shot spike (task p3h-spike-shots, wave 1 of .harness/handoffs/p3h-plan.md).

Interface the spike keeps (the only names this test touches):
- `spike.shots.shots.frame(kind, t, sprites, params) -> np.ndarray`: the raster frame `t` seconds
  after the shot's cut, shape (HEIGHT, WIDTH, 3), uint8. `kind` is "hero" (params subject, mark),
  "xray" (shell, inner) or "locate" (place, the globe drawn in numpy). `sprites` maps cast ids to
  toon `Sprite`s. A pure function of its arguments: noise is seeded, never random per call.
  Differences are measured on 40 px block averages, so grain alone never counts as motion.
- `spike.shots.look.PALETTE`: dict of colour name to RGB, the one place every shot colour comes
  from, read when a frame renders (owner 2026-12-17: the palette is open and must change in one
  place).

Synthetic sprites only: no FFmpeg, no JPEG decode, so it runs locally. Spike code is imported inside
each test, since `spike/` exists only once the task is built.
"""

import importlib
from types import ModuleType

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import ToonError

EARLY, LATE = 0.1, 3.0
HERO = {"subject": "blob", "mark": "none"}
XRAY = {"shell": "blob", "inner": "box"}
LOCATE = {"place": "Greece"}
GREY = (128, 128, 128)


def shots() -> ModuleType:
    return importlib.import_module("spike.shots.shots")


def sprite(seed: str, square: bool) -> Sprite:
    y, x = np.mgrid[0:400, 0:300].astype(np.float32)
    if square:
        inside = (abs(x - 150) < 110) & (abs(y - 200) < 110)
        rim = inside & ~((abs(x - 150) < 100) & (abs(y - 200) < 100))
    else:
        inside = ((x - 150) / 140) ** 2 + ((y - 200) / 190) ** 2 <= 1
        rim = inside & (((x - 150) / 128) ** 2 + ((y - 200) / 178) ** 2 > 1)
    return Sprite(inside.astype(np.float32), rim, seed)


SPRITES = {"blob": sprite("blob", False), "box": sprite("box", True)}


def blocks(img: np.ndarray) -> np.ndarray:
    b = 40
    return img.astype(np.float32).reshape(c.HEIGHT // b, b, c.WIDTH // b, b, 3).mean(axis=(1, 3))


def diff(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(blocks(a) - blocks(b)).mean())


@pytest.mark.parametrize("kind, params", [("hero", HERO), ("xray", XRAY), ("locate", LOCATE)])
def test_frame_is_a_full_rgb_frame(kind: str, params: dict[str, str]) -> None:
    img = shots().frame(kind, 1.0, SPRITES, params)
    assert img.shape == (c.HEIGHT, c.WIDTH, 3) and img.dtype == np.uint8
    assert blocks(img).std() > 1.0, "a flat frame"
    assert np.array_equal(img, shots().frame(kind, 1.0, SPRITES, params)), "not a pure function"


def test_hero_mark_is_drawn() -> None:
    plain = shots().frame("hero", LATE, SPRITES, HERO)
    asked = shots().frame("hero", LATE, SPRITES, {**HERO, "mark": "question"})
    assert diff(plain, asked) > 0.1


def test_xray_reveals_the_inner_subject() -> None:
    box = shots().frame("xray", LATE, SPRITES, XRAY)
    blob = shots().frame("xray", LATE, SPRITES, {**XRAY, "inner": "blob"})
    assert diff(box, blob) > 0.1, "the inner subject does not show by 3 s after the cut"


def test_unknown_place_raises() -> None:
    with pytest.raises(ToonError):
        shots().frame("locate", 1.0, SPRITES, {"place": "Atlantis"})


@pytest.mark.parametrize("kind, params", [("hero", HERO), ("xray", XRAY), ("locate", LOCATE)])
def test_every_colour_comes_from_the_palette(
    monkeypatch: pytest.MonkeyPatch, kind: str, params: dict[str, str]
) -> None:
    look = importlib.import_module("spike.shots.look")
    for name in list(look.PALETTE):
        monkeypatch.setitem(look.PALETTE, name, GREY)
    img = shots().frame(kind, 1.0, SPRITES, params).astype(np.int16)
    spread = np.abs(img[..., 0] - img[..., 1]).max(), np.abs(img[..., 1] - img[..., 2]).max()
    assert max(spread) <= 3, f"{kind} draws a colour that is not in PALETTE"


def test_acceptance() -> None:
    """Each shot renders full frames that move between its entrance and 3 s later."""
    for kind, params in (("hero", HERO), ("xray", XRAY), ("locate", LOCATE)):
        early = shots().frame(kind, EARLY, SPRITES, params)
        late = shots().frame(kind, LATE, SPRITES, params)
        assert early.shape == late.shape == (c.HEIGHT, c.WIDTH, 3)
        assert diff(early, late) > 0.5, f"{kind} is static"
