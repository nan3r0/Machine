"""R6.2, the end-to-end render wiring: one script JSON with a board to final.mp4 and a passing qa.json
(task p1-render-cli; moved from test_render_one.py by p3i-retire-tests). Owned by p3i-render.

Runs in-process with voice, align, board.render and QA faked (p3i-scene-contracts): a full-length heavy
render here would be a second heavy test in the check job. The real renderer is proven by
tests/visuals/board/test_render.py::test_acceptance (a short heavy render), its caption by the
build_board_ass tests there, and the full length by p3i-render's visual QA render of antikythera.
p3i-voice-wire rewrites this file for `--voice`.
"""

from pathlib import Path

from pipeline import render_one
from pipeline.schema import QAReport
from tests.test_render_one import Fakes, fakes  # noqa: F401  (fakes is a fixture)
from tests.visuals.board import plans


def test_acceptance(tmp_path: Path, fakes: Fakes) -> None:  # noqa: F811
    """R6.2: the antikythera board script runs every step in order, writes its files and exits 0."""
    out = tmp_path / "out"
    assert render_one.main([str(plans.ANTIKYTHERA), str(out)]) == 0
    assert fakes.steps() == ["voice", "align", "render", "qa"]
    for name in ("voice.wav", "final.mp4", "qa.json"):
        assert (out / name).exists(), name
    assert QAReport.model_validate_json((out / "qa.json").read_text(encoding="utf-8")).passed
