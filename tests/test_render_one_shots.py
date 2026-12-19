"""render_one sends a script with `shots` down the shot library path (task p3h-render); a script with a
cast and no shots keeps the toon path until p3h-retire.
"""

from pathlib import Path

import pytest

from pipeline import constants, render_one
from pipeline.visuals import shots, toon
from tests.test_render_one import Fakes, fakes  # noqa: F401  (fakes is a fixture)
from tests.test_render_one_toon import TOON, ToonFake
from tests.visuals.shots.kit import FIXTURE, script


def test_a_script_with_shots_renders_through_the_shot_library(tmp_path: Path, fakes: Fakes,  # noqa: F811
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    shot_fake, toon_fake = ToonFake(), ToonFake()
    monkeypatch.setattr(shots, "render", shot_fake.render)
    monkeypatch.setattr(toon, "render", toon_fake.render)
    out = tmp_path / "out"
    assert render_one.main([str(FIXTURE), str(out)]) == 0
    assert toon_fake.calls == [] and fakes.steps() == ["voice", "align", "qa"]
    [(sc, timings, voice, images, out_dir, fonts)] = shot_fake.calls
    assert sc == script() and [t.word for t in timings] == sc.narration_words()
    assert (voice, images, out_dir, fonts) == (out / "voice.wav", Path(constants.IMAGES_DIR) / sc.id, out,
                                               Path(constants.FONTS_DIR))


def test_a_cast_script_without_shots_keeps_the_toon_path(tmp_path: Path, fakes: Fakes,  # noqa: F811
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    shot_fake, toon_fake = ToonFake(), ToonFake()
    monkeypatch.setattr(shots, "render", shot_fake.render)
    monkeypatch.setattr(toon, "render", toon_fake.render)
    assert render_one.main([str(TOON), str(tmp_path / "out")]) == 0
    assert shot_fake.calls == [] and len(toon_fake.calls) == 1
