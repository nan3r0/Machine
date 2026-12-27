"""R6.2, the end-to-end render: one script JSON to a final.mp4 that passes QA, with the golden render
checks (task p1-render-cli; moved from test_render_one.py by p3i-retire-tests). Owned by p3i-render,
since nothing can render until board.render is built.

SCRIPT_PATH is still the plain sample: p3i-scene-contracts points it at a script with a whiteboard plan,
and changes the caption checks to the one-line caption, before p3i-render starts.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from pipeline import constants, render_one
from pipeline.schema import QAReport, Script
from tests import media

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / "queue" / "approved" / "sample-65s.json"


def script() -> Script:
    return Script.model_validate_json(SCRIPT_PATH.read_text(encoding="utf-8"))


@pytest.mark.heavy
def test_acceptance(tmp_path: Path) -> None:
    """R6.2: the script renders, passes QA and the CLI exits 0. Also the golden render checks."""
    out = tmp_path / "out"
    result = subprocess.run([sys.executable, "-m", "pipeline.render_one", str(SCRIPT_PATH), str(out),
                             "--cache-dir", str(ROOT / render_one.DEFAULT_CACHE_DIR)],
                            cwd=ROOT, capture_output=True, text=True, timeout=1200)
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-2000:]
    for name in ("voice.wav", "captions.ass", "final.mp4", "qa.json"):
        assert (out / name).exists(), name
    report = QAReport.model_validate_json((out / "qa.json").read_text(encoding="utf-8"))
    assert report.passed

    final = out / "final.mp4"
    video = media.stream(media.probe(final), "video")
    assert (video["width"], video["height"]) == (constants.WIDTH, constants.HEIGHT)
    low, high = constants.TIKTOK_SECONDS
    assert low <= media.duration(final) <= high
    drift = abs(media.duration(final) - media.duration(out / "voice.wav"))
    assert drift <= constants.DURATION_MATCH_TOLERANCE_S

    ass = (out / "captions.ass").read_text(encoding="utf-8")
    dialogues = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    assert len(dialogues) == len(script().narration_words())
    for line in dialogues:
        positions = media.ASS_POS.findall("".join(media.ASS_OVERRIDE.findall(line)))
        assert len(positions) == 1, line
        x, y = map(float, positions[0])
        assert constants.SAFE_LEFT_PX <= x <= constants.SAFE_RIGHT_PX
        assert constants.SAFE_TOP_PX <= y <= constants.SAFE_BOTTOM_PX

    assert max(constants.GOLDEN_FRAME_TIMES_S) < media.duration(final)
    frames = media.extract_golden_frames(final)
    assert len(frames) == len(constants.GOLDEN_FRAME_TIMES_S) + 1
    for frame in frames:
        image = media.stream(media.probe(frame), "video")
        assert (image["width"], image["height"]) == (constants.WIDTH, constants.HEIGHT), frame.name
