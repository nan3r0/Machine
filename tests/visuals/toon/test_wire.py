"""Locked tests of the toon entry points that outlive the toon renderer, in
pipeline/visuals/toon/__init__.py (task p3g-wire): load_sprites and dry_timings. The render, windows and
dry build tests went with their code (p3i-retire-tests).
"""

from pathlib import Path

import pytest

from pipeline.visuals import toon
from pipeline.visuals.toon import sprites
from pipeline.visuals.toon.types import ToonError
from tests.visuals.toon.toon_kit import dry, script

NAMES = ["sample-65s", "paint-demo"]


@pytest.mark.parametrize("name", NAMES)
def test_dry_timings_match_the_kit(name: str) -> None:
    sc = script(name)
    assert toon.dry_timings(sc) == dry(sc)


def test_load_sprites_loads_every_cast_member_in_order(monkeypatch: pytest.MonkeyPatch,
                                                       tmp_path: Path) -> None:
    asked: list[tuple[Path, str]] = []

    def load(jpeg: Path, cast_id: str) -> tuple[str, None]:
        asked.append((jpeg, cast_id))
        return f"sprite {cast_id}", None

    monkeypatch.setattr(sprites, "load", load)
    sc = script("sample-65s")
    got = toon.load_sprites(sc, tmp_path)
    ids = [m.id for m in sc.cast]
    assert asked == [(tmp_path / f"{i}.jpg", i) for i in ids]
    assert list(got) == ids and got[ids[0]] == f"sprite {ids[0]}"


def test_a_bad_sprite_stops_load_sprites(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def load(jpeg: Path, cast_id: str) -> None:
        raise ToonError(f"sprite {cast_id}: key check failed (border)")

    monkeypatch.setattr(sprites, "load", load)
    with pytest.raises(ToonError, match="key check failed"):
        toon.load_sprites(script("sample-65s"), tmp_path)
