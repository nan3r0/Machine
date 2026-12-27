"""Loudnorm parsing, filter escaping and the FFmpeg run of a compose with FFmpeg faked.

Task p1-qa-tests, QA lead items 4, 5 and 13. No FFmpeg needed: `subprocess.run` is replaced. The
painted compose() and its argument tests went with p3i-retire-tests; the run checks go through
compose_toon's pass 1, which shares compose's FFmpeg runner.
"""

import subprocess
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from pipeline import constants
from pipeline.render import compose
from pipeline.render.compose import ComposeError
from tests.wavs import write_wav

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "ffmpeg"
PASS1_LOG = (FIXTURES / "loudnorm_pass1.log").read_text(encoding="utf-8")
# The values loudnorm printed in PASS1_LOG, by the loudnorm pass 2 option they feed.
MEASURED = {"measured_I": "-25.38", "measured_TP": "-2.94", "measured_LRA": "2.80",
            "measured_thresh": "-35.89", "offset": "0.94"}
TAIL_LINES = 20
VOICE_S = 1.0


# --- item 5: parse_loudnorm_json -----------------------------------------------------------------

def test_parse_real_loudnorm_log() -> None:
    assert compose.parse_loudnorm_json(PASS1_LOG) == MEASURED


@pytest.mark.parametrize("stderr", [
    "",
    PASS1_LOG[:PASS1_LOG.index("{")],
    PASS1_LOG.replace('"target_offset"', '"other_offset"'),
    PASS1_LOG.replace('"input_tp" : "-2.94",', ""),
    PASS1_LOG.replace("}", ""),
])
def test_parse_missing_or_broken_measurement_raises(stderr: str) -> None:
    with pytest.raises(ComposeError):
        compose.parse_loudnorm_json(stderr)


# --- item 4: the FFmpeg run of compose_toon's pass 1, faked ---------------------------------------

class FakeFFmpeg:
    """subprocess.run: pass 1 prints `stderr` and exits `code`, or raises `error`."""

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], dict[str, Any]]] = []
        self.stderr = "pass 1 error\n"
        self.code = 1
        self.error: Exception | None = None

    def run(self, args: list[str], **kwargs: Any) -> SimpleNamespace:
        self.calls.append((list(args), kwargs))
        if self.error:
            raise self.error
        return SimpleNamespace(args=args, returncode=self.code, stdout="", stderr=self.stderr)


@pytest.fixture
def work(tmp_path: Path) -> SimpleNamespace:
    voice = tmp_path / "voice.wav"
    write_wav(voice, VOICE_S, constants.VOICE_SAMPLE_RATE)
    layers = []
    for name in ("under", "over", "captions"):
        layers.append(tmp_path / f"{name}.ass")
        layers[-1].write_text("[Script Info]\n", encoding="utf-8")
    return SimpleNamespace(voice=voice, layers=layers, out=tmp_path / "final.mp4",
                           fonts=tmp_path / "fonts", log=tmp_path / "logs" / "deep" / "compose.log")


@pytest.fixture
def ffmpeg(monkeypatch: pytest.MonkeyPatch) -> FakeFFmpeg:
    fake = FakeFFmpeg()
    monkeypatch.setattr(subprocess, "run", fake.run)
    return fake


def run_compose(work: SimpleNamespace) -> Path:
    return compose.compose_toon(work.voice, *work.layers, lambda n: iter([]), work.out, work.fonts, work.log)


def test_log_is_truncated_first(work: SimpleNamespace, ffmpeg: FakeFFmpeg) -> None:
    work.log.parent.mkdir(parents=True)
    work.log.write_text("stale log from the last run\n", encoding="utf-8")
    with pytest.raises(ComposeError):
        run_compose(work)
    assert work.log.read_text(encoding="utf-8") == "pass 1 error\n", "a failed pass is logged too"


def test_ffmpeg_failure_carries_exactly_the_stderr_tail(work: SimpleNamespace, ffmpeg: FakeFFmpeg) -> None:
    lines = [f"ffmpeg error line {i:02d}" for i in range(30)]
    ffmpeg.stderr = "\n".join(lines) + "\n"
    with pytest.raises(ComposeError) as exc:
        run_compose(work)
    message = str(exc.value)
    assert message.endswith("\n".join(lines[-TAIL_LINES:]))
    assert lines[-TAIL_LINES - 1] not in message
    for _, kwargs in ffmpeg.calls:
        assert not kwargs.get("shell")


def test_ffmpeg_that_cannot_start_raises_compose_error(work: SimpleNamespace, ffmpeg: FakeFFmpeg) -> None:
    ffmpeg.error = FileNotFoundError("ffmpeg not found")
    with pytest.raises(ComposeError):
        run_compose(work)


# --- item 13: filter path escaping ----------------------------------------------------------------

def take(text: str, i: int, terms: str) -> tuple[str, int]:
    """One FFmpeg token from `text[i:]` up to an unquoted, unescaped char of `terms` (av_get_token)."""
    out = []
    while i < len(text) and text[i] not in terms:
        if text[i] == "\\":
            out.append(text[i + 1])
            i += 2
        elif text[i] == "'":
            end = text.index("'", i + 1)
            out.append(text[i + 1:end])
            i = end + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out), i


def subtitles_options(vf: str) -> dict[str, str]:
    """Undo both FFmpeg escaping levels: the filtergraph, then the filter's key=value options."""
    name, i = take(vf, 0, "=,;[")
    assert (name, vf[i]) == ("subtitles", "=")
    args, i = take(vf, i + 1, "[],;")
    assert i == len(vf), f"unescaped graph separator in {vf!r}"
    options, i = {}, 0
    while i < len(args):
        key, i = take(args, i, "=:")
        value, i = take(args, i + 1, ":")
        options[key] = value
        i += 1
    return options


def test_awkward_posix_path_is_escaped_exactly() -> None:
    value = compose.subtitles_filter_value(PurePosixPath("/tmp/a b/it's:x\\y.ass"))
    assert value == r"'/tmp/a b/it\'\''s\:x\\y.ass'"


path_text = st.text(st.characters(blacklist_categories=("Cs", "Cc")), min_size=1, max_size=30)


@settings(deadline=None, max_examples=200)
@given(name=path_text, fonts=path_text)
def test_any_path_survives_both_escaping_levels(name: str, fonts: str) -> None:
    """FFmpeg reads back exactly the paths given, whatever characters they hold."""
    captions, fonts_dir = PurePosixPath("/w", name), PurePosixPath("/f", fonts)
    vf = (f"subtitles=filename={compose.subtitles_filter_value(captions)}"
          f":fontsdir={compose.subtitles_filter_value(fonts_dir)}")
    assert subtitles_options(vf) == {"filename": captions.as_posix(), "fontsdir": fonts_dir.as_posix()}
