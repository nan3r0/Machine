"""render_one sends a script with a cast down the toon path (task p3g-wire). A script without a cast keeps
the paintings and diagram path until p3g-retire, because the queued scripts have no toon spec until
their respec (2026-12-13); tests/test_render_one*.py cover that path.
"""

from pathlib import Path
from typing import Any

import pytest

from pipeline import constants, render_one
from pipeline.schema import Script, WordTiming
from pipeline.visuals import toon
from pipeline.visuals.toon.types import ToonError
from tests.test_render_one import SAMPLE, Fakes, fakes  # noqa: F401  (fakes is a fixture)

TOON = Path(__file__).resolve().parent / "fixtures" / "toon" / "sample-65s.json"
TOON_SCRIPT = Script.model_validate_json(TOON.read_text(encoding="utf-8"))


class ToonFake:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[tuple[Any, ...]] = []
        self.error = error

    def render(self, script: Script, timings: list[WordTiming], voice: Path, images: Path, out_dir: Path,
               fonts_dir: Path) -> Path:
        self.calls.append((script, timings, voice, images, out_dir, fonts_dir))
        if self.error:
            raise self.error
        (out_dir / "final.mp4").write_bytes(b"mp4")
        return out_dir / "final.mp4"


def test_a_cast_script_renders_through_toon(tmp_path: Path, fakes: Fakes,  # noqa: F811
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    fake = ToonFake()
    monkeypatch.setattr(toon, "render", fake.render)
    out = tmp_path / "out"
    assert render_one.main([str(TOON), str(out)]) == 0
    assert fakes.steps() == ["voice", "align", "qa"]
    [(script, timings, voice, images, out_dir, fonts)] = fake.calls
    assert script == TOON_SCRIPT and [t.word for t in timings] == TOON_SCRIPT.narration_words()
    assert (voice, images, out_dir, fonts) == (out / "voice.wav", Path(constants.IMAGES_DIR) / TOON_SCRIPT.id,
                                               out, Path(constants.FONTS_DIR))
    video, voice_qa, qa_timings, words = fakes.args("qa")
    assert (video, voice_qa, qa_timings, words) == (out / "final.mp4", out / "voice.wav", timings,
                                                    TOON_SCRIPT.narration_words())
    assert (out / "qa.json").exists()


def test_a_script_without_a_cast_keeps_the_old_path(tmp_path: Path, fakes: Fakes,  # noqa: F811
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    fake = ToonFake()
    monkeypatch.setattr(toon, "render", fake.render)
    assert render_one.main([str(SAMPLE), str(tmp_path / "out")]) == 0
    assert fake.calls == []
    assert fakes.steps() == ["voice", "align", "captions", "compose", "qa"]


def test_a_toon_failure_exits_2(tmp_path: Path, fakes: Fakes, monkeypatch: pytest.MonkeyPatch,  # noqa: F811
                                capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(toon, "render", ToonFake(ToonError("sprite ship: key check failed (border)")).render)
    assert render_one.main([str(TOON), str(tmp_path / "out")]) == 2
    assert "key check failed" in capsys.readouterr().err
    assert "qa" not in fakes.steps()
