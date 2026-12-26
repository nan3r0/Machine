"""Regression (task p3h-render, security review): a JPEG with an ink-dark edge has no background to key. It
must be a ToonError, which preflight and the frames CLI catch per script, never a ValueError that ends the
job for every script. Locked.
"""

from pathlib import Path

import numpy as np
import pytest

from pipeline.visuals.toon import preflight, sprites
from pipeline.visuals.toon.types import ToonError
from tests.visuals.toon.toon_kit import script


def black_bordered() -> np.ndarray:
    img = np.full((200, 160, 3), (155, 235, 85), np.float32)
    img[:12] = img[-12:] = 0
    img[:, :12] = img[:, -12:] = 0
    return img


@pytest.mark.filterwarnings("error")
def test_key_refuses_an_image_without_a_background() -> None:
    with pytest.raises(ToonError, match="background"):
        sprites.key(black_bordered())


@pytest.mark.filterwarnings("ignore::RuntimeWarning")
def test_the_key_check_flags_it_and_goes_on(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    sc = script("sample-65s")
    (tmp_path / sc.id).mkdir()
    for member in sc.cast:
        (tmp_path / sc.id / f"{member.id}.jpg").write_bytes(b"\xff\xd8\xff")
    monkeypatch.setattr(sprites, "decode", lambda jpeg: black_bordered())
    flags = preflight.key_flags([sc], tmp_path)
    assert len(flags) == len(sc.cast) and all("background" in f.reason for f in flags)
