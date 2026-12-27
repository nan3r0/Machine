"""render_one sends every script to board.render between align and QA (task p3i-retire-flat; moved from
test_render_one.py, test_render_one_files.py and the routing tests of the old looks by p3i-retire-tests).
R6.3: a QA failure exits 1 and names its checks. Every step and board.render are faked.
"""

from pathlib import Path

import pytest

from pipeline import constants, render_one
from pipeline.render.compose import ComposeError
from pipeline.schema import QAReport, Script
from pipeline.visuals.toon.types import ToonError
from tests.test_render_one import FAIL, SAMPLE, SCRIPT, Fakes, fakes  # noqa: F401  (fakes is a fixture)
from tests.visuals.shots.kit import FIXTURE

CAST = Path(__file__).resolve().parent / "fixtures" / "toon" / "sample-65s.json"


@pytest.mark.parametrize("path", [SAMPLE, CAST, FIXTURE], ids=["plain", "cast", "shots"])
def test_every_script_renders_through_the_board(tmp_path: Path, fakes: Fakes, path: Path) -> None:  # noqa: F811
    out = tmp_path / "out"
    assert render_one.main([str(path), str(out)]) == 0
    assert fakes.steps() == ["voice", "align", "render", "qa"]
    script = Script.model_validate_json(path.read_text(encoding="utf-8"))
    sc, timings, voice, images, out_dir, fonts = fakes.args("render")
    assert sc == script and [t.word for t in timings] == script.narration_words()
    assert (voice, images, out_dir, fonts) == (out / "voice.wav", Path(constants.IMAGES_DIR) / script.id, out,
                                               Path(constants.FONTS_DIR))


def test_steps_write_their_files(tmp_path: Path, fakes: Fakes) -> None:  # noqa: F811
    out = tmp_path / "out"
    assert render_one.main([str(SAMPLE), str(out)]) == 0
    for name in ("voice.wav", "final.mp4", "qa.json"):
        assert (out / name).exists(), name
    assert QAReport.model_validate_json((out / "qa.json").read_text(encoding="utf-8")).passed


def test_steps_get_the_script_text_and_paths(tmp_path: Path, fakes: Fakes) -> None:  # noqa: F811
    out = tmp_path / "out"
    render_one.main([str(SAMPLE), str(out), "--cache-dir", str(tmp_path / "models")])
    assert fakes.args("voice") == (SCRIPT.narration_text(), out / "voice.wav", tmp_path / "models")
    assert fakes.args("align") == (out / "voice.wav", SCRIPT.narration_text(), tmp_path / "models")
    video, voice, timings, words = fakes.args("qa")
    assert (video, voice, words) == (out / "final.mp4", out / "voice.wav", SCRIPT.narration_words())
    assert [t.word for t in timings] == SCRIPT.narration_words()


def test_default_cache_dir(tmp_path: Path, fakes: Fakes) -> None:  # noqa: F811
    render_one.main([str(SAMPLE), str(tmp_path / "out")])
    assert fakes.args("voice")[2] == render_one.DEFAULT_CACHE_DIR
    assert fakes.args("align")[2] == render_one.DEFAULT_CACHE_DIR


def test_qa_failure_exits_non_zero_and_names_checks(tmp_path: Path, fakes: Fakes,  # noqa: F811
                                                    capsys: pytest.CaptureFixture[str]) -> None:
    """R6.3."""
    fakes.report = FAIL
    out = tmp_path / "out"
    assert render_one.main([str(SAMPLE), str(out)]) == 1
    printed = capsys.readouterr()
    assert "silence" in printed.out + printed.err
    assert "2.4 s silence" in printed.out + printed.err
    assert not QAReport.model_validate_json((out / "qa.json").read_text(encoding="utf-8")).passed
    assert (out / "final.mp4").exists()


@pytest.mark.parametrize("error", [ComposeError("ffmpeg said no"), ToonError("ffmpeg said no")])
def test_a_render_failure_exits_2_before_qa(tmp_path: Path, fakes: Fakes, error: Exception,  # noqa: F811
                                            capsys: pytest.CaptureFixture[str]) -> None:
    fakes.render_error = error
    assert render_one.main([str(SAMPLE), str(tmp_path / "out")]) == 2
    assert "qa" not in fakes.steps()
    assert "ffmpeg said no" in capsys.readouterr().err


def test_render_returns_the_report(tmp_path: Path, fakes: Fakes) -> None:  # noqa: F811
    fakes.report = FAIL
    assert render_one.render(SAMPLE, tmp_path / "out", tmp_path / "models") == FAIL


def test_nested_out_dir_is_created(tmp_path: Path, fakes: Fakes) -> None:  # noqa: F811
    out = tmp_path / "out" / "a" / "b"
    assert render_one.render(SAMPLE, out, tmp_path / "models").passed
    assert (out / "qa.json").is_file()


def test_rendering_twice_into_one_folder_works(tmp_path: Path, fakes: Fakes) -> None:  # noqa: F811
    out = tmp_path / "out"
    render_one.render(SAMPLE, out, tmp_path / "models")
    assert render_one.render(SAMPLE, out, tmp_path / "models").passed
    assert fakes.steps().count("render") == 2
