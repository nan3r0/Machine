"""Painting a batch for Workflow A (task p3c-paint; sprites only since p3i-scene-contracts).

flux_cf.generate_image is always a fake. Sprite calls, caps, quota and the report are in
tests/visuals/test_paint_sprites.py; this file keeps what is not about one sprite.
"""

from pathlib import Path

import pytest

from pipeline.schema import Script
from pipeline.visuals import flux_cf, paint

ROOT = Path(__file__).resolve().parents[2]
PAINT_DEMO = ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json"


class Flux:
    """Records prompts and answers with fake JPEG bytes."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def __call__(self, prompt: str, **_: str) -> bytes:
        self.prompts.append(prompt)
        return b"\xff\xd8\xff fake jpeg"


@pytest.fixture
def flux(monkeypatch: pytest.MonkeyPatch) -> Flux:
    fake = Flux()
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    return fake


def test_acceptance(flux: Flux, tmp_path: Path) -> None:
    """Regression (backlog, p3i-retire-painted security note): a script without a cast whose scenes
    still hold `image` prompts makes no Flux call and writes nothing; visual.data is never sent."""
    demo = Script.model_validate_json(PAINT_DEMO.read_text(encoding="utf-8"))
    assert demo.cast == [] and all(isinstance(s.visual.data.get("image"), str) for s in demo.scenes)
    assert paint.paint_batch([demo], tmp_path) == []
    assert flux.prompts == []
    assert not (tmp_path / demo.id).exists()


def test_main_refuses_a_missing_folder_or_a_bad_script(
    flux: Flux, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    report = tmp_path / "paint.md"
    assert paint.main([str(tmp_path / "nope"), str(tmp_path / "images"), str(report)]) == 2
    bad = tmp_path / "queue"
    bad.mkdir()
    (bad / "x.json").write_text("{not json", encoding="utf-8")
    assert paint.main([str(bad), str(tmp_path / "images"), str(report)]) == 2
    assert capsys.readouterr().err
    assert flux.prompts == []
