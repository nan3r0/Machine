"""render_one stops a bad script or a failed voice before anything is rendered, and the golden frame
times (task p1-render-cli). These hold on every renderer: the fixture fakes the steps and board.render,
and no test here reaches the renderer. The wiring through board.render is test_render_one_board.py, the
heavy end-to-end render (R6.2) test_render_one_e2e.py (p3i-retire-tests).
"""

import json
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants, render_one
from pipeline.render import qa
from pipeline.schema import QAFailure, QAReport, Script, WordTiming
from pipeline.visuals import board
from pipeline.voice import align, kokoro
from pipeline.voice.kokoro import VoiceError
from tests.visuals.board import plans
from tests.wavs import write_wav

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = plans.ANTIKYTHERA  # has a board, so render_one's refusal of a script with none never stops it
SCRIPT = Script.model_validate_json(SAMPLE.read_text(encoding="utf-8"))
PASS = QAReport(passed=True, failures=[], measured={"duration_s": 40.0})
FAIL = QAReport(passed=False, failures=[QAFailure(check="silence", reason="2.4 s silence > 1.5 s")],
                measured={"longest_silence_s": 2.4})


class Fakes:
    """Stand-ins for every step, recording the order and arguments of each call."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.report = PASS
        self.voice_error: Exception | None = None
        self.render_error: Exception | None = None

    def synthesize(self, text: str, out_path: Path, cache_dir: Path, *args: Any, **kwargs: Any) -> Path:
        self.calls.append(("voice", (text, out_path, cache_dir)))
        if self.voice_error:
            raise self.voice_error
        return write_wav(out_path, 1.0, constants.VOICE_SAMPLE_RATE)

    def align_words(self, audio: Path, text: str, cache_dir: Path) -> list[WordTiming]:
        self.calls.append(("align", (audio, text, cache_dir)))
        return [WordTiming(word=w, start=i * 0.3, end=i * 0.3 + 0.25) for i, w in enumerate(text.split())]

    def render(self, script: Script, timings: list[WordTiming], voice: Path, images: Path, out_dir: Path,
               fonts_dir: Path) -> Path:
        self.calls.append(("render", (script, timings, voice, images, out_dir, fonts_dir)))
        if self.render_error:
            raise self.render_error
        out = out_dir / "final.mp4"
        out.write_bytes(b"mp4")
        return out

    def run_qa(self, video: Path, voice: Path, timings: list[WordTiming],
               script_words: list[str]) -> QAReport:
        self.calls.append(("qa", (video, voice, timings, script_words)))
        return self.report

    def steps(self) -> list[str]:
        return [name for name, _ in self.calls]

    def args(self, step: str) -> tuple[Any, ...]:
        return next(args for name, args in self.calls if name == step)


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch) -> Fakes:
    f = Fakes()
    monkeypatch.setattr(kokoro, "synthesize", f.synthesize)
    monkeypatch.setattr(align, "align_words", f.align_words)
    monkeypatch.setattr(board, "render", f.render)
    monkeypatch.setattr(qa, "run_qa", f.run_qa)
    return f


def write_script(tmp_path: Path, **changes: Any) -> Path:
    data = json.loads(SAMPLE.read_text(encoding="utf-8"))
    for key, value in changes.items():
        if value is None:
            del data[key]
        else:
            data[key] = value
    path = tmp_path / "script.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_golden_frames_span_every_video_that_passes_qa() -> None:
    """Fixed frames fit the shortest video QA passes, at most 10 s apart up to its length."""
    times = constants.GOLDEN_FRAME_TIMES_S
    shortest = constants.TIKTOK_SECONDS[0]
    assert list(times) == sorted(set(times))
    assert 0 < times[0] and 0 < constants.GOLDEN_END_OFFSET_S
    assert times[-1] < shortest - constants.GOLDEN_END_OFFSET_S
    gaps = [b - a for a, b in zip((0.0, *times), (*times, shortest), strict=True)]
    assert max(gaps) <= 10.0, gaps


@pytest.mark.parametrize("changes", [{"hook": None}, {"scenes": "nope"}, {"publish_after": "soon"}])
def test_invalid_script_exits_2_before_any_step(tmp_path: Path, fakes: Fakes, changes: dict[str, Any],
                                                capsys: pytest.CaptureFixture[str]) -> None:
    script = write_script(tmp_path, **changes)
    assert render_one.main([str(script), str(tmp_path / "out")]) == 2
    assert fakes.calls == []
    assert next(iter(changes)) in capsys.readouterr().err


def test_missing_script_file_exits_2(tmp_path: Path, fakes: Fakes) -> None:
    assert render_one.main([str(tmp_path / "missing.json"), str(tmp_path / "out")]) == 2
    assert fakes.calls == []


def test_non_utf8_script_exits_2(tmp_path: Path, fakes: Fakes) -> None:
    """Regression: UnicodeDecodeError escaped main() when only named step errors were caught."""
    script = tmp_path / "script.json"
    script.write_bytes(b"\xff\xfe\x00")
    assert render_one.main([str(script), str(tmp_path / "out")]) == 2
    assert fakes.calls == []


def test_voice_failure_stops_the_run(tmp_path: Path, fakes: Fakes,
                                     capsys: pytest.CaptureFixture[str]) -> None:
    fakes.voice_error = VoiceError("kokoro exploded")
    out = tmp_path / "out"
    assert render_one.main([str(SAMPLE), str(out)]) == 2
    assert fakes.steps() == ["voice"]
    assert "kokoro exploded" in capsys.readouterr().err
    assert not (out / "final.mp4").exists()
