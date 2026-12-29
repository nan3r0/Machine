"""The Gemini voice step (task p3i-voice; plan .harness/handoffs/p3i-voice-plan.md, "Voice step"; owner
2026-12-29: a take outside 62 to 90 s is voiced once more, then the run fails, and each tag's quiet is
lengthened to 1.2 s). gemini.speak and FFmpeg are faked except in the heavy acceptance test."""

import io
import json
import shutil
import subprocess
import time
import wave
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from pipeline import constants
from pipeline.schema import WordTiming
from pipeline.script import gemini
from pipeline.script.gemini import GeminiError, GeminiQuotaError
from pipeline.voice import gemini_tts
from pipeline.voice.gemini_tts import VoiceError
from tests.voice_kit import RATE, read_wav, script, speech, wav_bytes

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "voice"
HOOK = json.loads((FIXTURES / "hook_words.json").read_text(encoding="utf-8"))
TAG = constants.TTS_PAUSE_TAG
# Three pauses: after the hook, after the question, before the reveal scene (index 2).
THREE_TAGS = script(
    "Thirty-five bronze gears.",
    ["Who built it?", "Nobody knew for years.", "A Greek workshop did."],
    "And it began like this.",
    reveal=2,
)
EXTRA_S = 3 * (constants.TTS_TAG_PAUSE_S - constants.TTS_TAG_GIVES_S)


def quiet_runs(audio: np.ndarray, rate: int) -> list[tuple[float, float]]:
    """(start, length) of every run of 5 ms blocks under TTS_QUIET_DB of the peak, as the contract says."""
    block = int(rate * constants.TTS_QUIET_BLOCK_S)
    peaks = np.abs(audio[: len(audio) // block * block].astype(np.float64)).reshape(-1, block).max(axis=1)
    quiet = peaks < np.abs(audio.astype(np.float64)).max() * 10 ** (constants.TTS_QUIET_DB / 20)
    runs, start = [], None
    for i, flag in enumerate([*quiet, False]):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            runs.append((start * block / rate, (i - start) * block / rate))
            start = None
    return runs


# ---- tts_text, estimated_seconds -------------------------------------------------------------------


def test_the_tag_follows_each_pause_point_and_nothing_else_is_added() -> None:
    assert gemini_tts.tts_text(THREE_TAGS) == (
        f"Thirty-five bronze gears. {TAG} Who built it? {TAG} Nobody knew for years. {TAG} "
        "A Greek workshop did. And it began like this."
    )


def test_a_script_without_questions_or_reveal_gets_the_hook_tag_only() -> None:
    plain = script("A hook here.", ["One scene.", "Two scene."], "The end.")
    assert gemini_tts.tts_text(plain) == f"A hook here. {TAG} One scene. Two scene. The end."


def test_the_estimate_counts_each_tag_at_the_lengthened_pause() -> None:
    assert gemini_tts.estimated_seconds(60.0, 3) == pytest.approx(60.0 + EXTRA_S)
    assert gemini_tts.estimated_seconds(70.0, 0) == pytest.approx(70.0)


# ---- cut_quiet ---------------------------------------------------------------------------------------


def test_a_long_quiet_is_cut_to_the_cut_length_in_its_middle_only() -> None:
    audio = speech(6.0, quiet=((2.0, 2.0),))
    out = gemini_tts.cut_quiet(audio, RATE)
    assert len(out) / RATE == pytest.approx(6.0 - (2.0 - constants.TTS_CUT_S), abs=0.006)
    sound = int(1.99 * RATE)
    assert np.array_equal(out[:sound], audio[:sound])
    assert np.array_equal(out[-sound:], audio[-sound:])
    longest = max(length for _, length in quiet_runs(out, RATE))
    assert longest == pytest.approx(constants.TTS_CUT_S, abs=0.011)


def test_a_quiet_no_longer_than_the_cut_is_unchanged() -> None:
    audio = speech(6.0, quiet=((2.0, constants.TTS_CUT_S - 0.05), (4.0, 0.3)))
    assert np.array_equal(gemini_tts.cut_quiet(audio, RATE), audio)


def test_quiet_is_measured_against_the_track_peak() -> None:
    """A soft passage 30 dB down is speech, not quiet, so it is never cut."""
    audio = speech(6.0).astype(np.float64)
    audio[int(2 * RATE) : int(4.5 * RATE)] *= 10 ** (-30 / 20)
    soft = audio.astype(np.int16)
    assert np.array_equal(gemini_tts.cut_quiet(soft, RATE), soft)


# ---- synthesize: retake and failures -------------------------------------------------------------


class FakeVoice:
    """gemini.speak gives the next answer (bytes, or an exception); FFmpeg's atempo is imitated by
    taking every 1.25th sample. Records the texts, the FFmpeg argument lists and the sleeps."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.texts: list[str] = []
        self.ffmpeg: list[list[str]] = []
        self.sleeps: list[float] = []
        self.ffmpeg_fails = False

    def speak(self, text: str) -> bytes:
        self.texts.append(text)
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer  # type: ignore[no-any-return]

    def run(self, args: list[str], **kwargs: Any) -> SimpleNamespace:
        assert args[0] == "ffmpeg" and not kwargs.get("shell") and kwargs.get("timeout")
        self.ffmpeg.append(list(args))
        if self.ffmpeg_fails:
            return SimpleNamespace(args=args, returncode=1, stdout="", stderr="atempo: broken")
        with wave.open(args[args.index("-i") + 1]) as source:
            rate = source.getframerate()
            audio = np.frombuffer(source.readframes(source.getnframes()), "<i2")
        index = np.arange(0, len(audio), constants.TTS_TEMPO).astype(int)
        Path(args[-1]).write_bytes(wav_bytes(audio[index], rate))
        return SimpleNamespace(args=args, returncode=0, stdout="", stderr="")


@pytest.fixture
def install(monkeypatch: pytest.MonkeyPatch) -> Any:
    def make(*answers: Any) -> FakeVoice:
        fake = FakeVoice(*answers)
        monkeypatch.setattr(gemini, "speak", fake.speak)
        monkeypatch.setattr(subprocess, "run", fake.run)
        monkeypatch.setattr(time, "sleep", fake.sleeps.append)
        return fake

    return make


def answer(final_s: float) -> bytes:
    """An answer that is `final_s` long after atempo, with no quiet to cut."""
    return wav_bytes(speech(final_s * constants.TTS_TEMPO))


def test_a_take_inside_the_bounds_is_kept(install: Any, tmp_path: Path) -> None:
    fake = install(answer(70.0))
    out = tmp_path / "voice.wav"
    seconds = gemini_tts.synthesize(THREE_TAGS, out)
    assert seconds == pytest.approx(70.0, abs=0.01)
    assert gemini_tts.check_wav(out) == pytest.approx(seconds)
    assert read_wav(out)[1] == RATE
    assert fake.texts == [gemini_tts.tts_text(THREE_TAGS)]
    assert fake.sleeps == []


def test_the_ffmpeg_call_is_one_atempo_on_the_whole_track(install: Any, tmp_path: Path) -> None:
    fake = install(answer(70.0))
    gemini_tts.synthesize(THREE_TAGS, tmp_path / "voice.wav")
    [args] = fake.ffmpeg
    assert args[args.index("-af") + 1] == f"atempo={constants.TTS_TEMPO:g}"
    assert "-hide_banner" in args and args[args.index("-loglevel") + 1] == "error"
    assert args[args.index("-i") - 2 : args.index("-i")] == ["-f", "wav"]


@pytest.mark.parametrize("ffmpeg_fails", [False, True], ids=["kept", "ffmpeg failed"])
def test_the_temporary_answer_wav_is_deleted(install: Any, tmp_path: Path, ffmpeg_fails: bool) -> None:
    fake = install(answer(70.0))
    fake.ffmpeg_fails = ffmpeg_fails
    if ffmpeg_fails:
        with pytest.raises(VoiceError):
            gemini_tts.synthesize(THREE_TAGS, tmp_path / "voice.wav")
    else:
        gemini_tts.synthesize(THREE_TAGS, tmp_path / "voice.wav")
    [args] = fake.ffmpeg
    assert not Path(args[args.index("-i") + 1]).exists()


def test_the_retake_is_decided_on_the_estimate_not_the_raw_length(install: Any, tmp_path: Path) -> None:
    """61.5 s raw is under 62, but the render adds 0.42 s at each of three tags: 62.76 s, inside."""
    low = constants.TIKTOK_SECONDS[0]
    fake = install(answer(low - 0.5))
    assert gemini_tts.synthesize(THREE_TAGS, tmp_path / "voice.wav") < low
    assert len(fake.texts) == 1


@pytest.mark.parametrize("first_s", [50.0, 95.0], ids=["too short", "too long"])
def test_a_take_outside_is_voiced_once_more_after_the_gap(
    install: Any, tmp_path: Path, first_s: float
) -> None:
    fake = install(answer(first_s), answer(68.0))
    out = tmp_path / "voice.wav"
    assert gemini_tts.synthesize(THREE_TAGS, out) == pytest.approx(68.0, abs=0.01)
    assert len(fake.texts) == constants.TTS_MAX_TAKES == 2
    assert fake.sleeps == [constants.TTS_REQUEST_GAP_S]


def test_two_takes_outside_fail_naming_both_and_leave_no_file(install: Any, tmp_path: Path) -> None:
    fake = install(answer(50.4), answer(55.6), answer(70.0))
    out = tmp_path / "voice.wav"
    with pytest.raises(VoiceError) as caught:
        gemini_tts.synthesize(THREE_TAGS, out)
    estimates = [f"{gemini_tts.estimated_seconds(s, 3):.1f}" for s in (50.4, 55.6)]
    assert all(text in str(caught.value) for text in estimates), (estimates, str(caught.value))
    assert len(fake.texts) == 2
    assert not out.exists()


def test_the_request_budget_covers_every_take_with_its_retry() -> None:
    assert constants.TTS_MAX_REQUESTS == 2 * constants.TTS_MAX_TAKES


@pytest.mark.parametrize("error", [GeminiQuotaError("per day"), GeminiError("503 twice")])
def test_a_gemini_failure_is_voice_error_with_no_retake(
    install: Any, tmp_path: Path, error: Exception
) -> None:
    fake = install(error, answer(70.0))
    out = tmp_path / "voice.wav"
    with pytest.raises(VoiceError) as caught:
        gemini_tts.synthesize(THREE_TAGS, out)
    assert caught.value.__cause__ is error
    assert len(fake.texts) == 1 and not out.exists()


def _wav_with(channels: int, width: int) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(width)
        out.setframerate(RATE)
        out.writeframes(b"\x40" * channels * width * RATE * 80)
    return buffer.getvalue()


NOT_A_MONO_16_BIT_WAV = {
    "empty": b"",
    "no samples": wav_bytes(np.zeros(0, np.int16)),
    "html": b"<html>not audio</html>",
    "broken riff": b"RIFF\x00\x00\x00\x00WAVEjunk",
    "hls playlist": b"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nfile:///proc/self/environ\n#EXT-X-ENDLIST\n",
    "concat list": b"ffconcat version 1.0\nfile '/proc/self/environ'\n",
    "stereo": _wav_with(2, 2),
    "8-bit": _wav_with(1, 1),
}


@pytest.mark.parametrize("body", NOT_A_MONO_16_BIT_WAV.values(), ids=NOT_A_MONO_16_BIT_WAV.keys())
def test_an_answer_that_is_not_a_mono_16_bit_wav_never_reaches_ffmpeg(
    install: Any, tmp_path: Path, body: bytes
) -> None:
    fake = install(body)
    out = tmp_path / "voice.wav"
    with pytest.raises(VoiceError):
        gemini_tts.synthesize(THREE_TAGS, out)
    assert fake.ffmpeg == []
    assert not out.exists()


def test_a_silent_answer_is_voice_error(install: Any, tmp_path: Path) -> None:
    install(wav_bytes(np.zeros(int(80 * RATE), np.int16)))
    out = tmp_path / "voice.wav"
    with pytest.raises(VoiceError):
        gemini_tts.synthesize(THREE_TAGS, out)
    assert not out.exists()


def test_a_failed_ffmpeg_is_voice_error(install: Any, tmp_path: Path) -> None:
    fake = install(answer(70.0))
    fake.ffmpeg_fails = True
    out = tmp_path / "voice.wav"
    with pytest.raises(VoiceError):
        gemini_tts.synthesize(THREE_TAGS, out)
    assert not out.exists()


def test_a_long_quiet_in_the_answer_is_cut(install: Any, tmp_path: Path) -> None:
    raw = speech(85.0, quiet=((30.0, 4.0),))  # 3.2 s after atempo
    install(wav_bytes(raw))
    seconds = gemini_tts.synthesize(THREE_TAGS, tmp_path / "voice.wav")
    assert seconds == pytest.approx(
        85.0 / constants.TTS_TEMPO - (4.0 / constants.TTS_TEMPO - constants.TTS_CUT_S), abs=0.02
    )


# ---- check_wav -----------------------------------------------------------------------------------------


def test_check_wav(tmp_path: Path) -> None:
    good = tmp_path / "good.wav"
    good.write_bytes(wav_bytes(speech(2.0)))
    assert gemini_tts.check_wav(good) == pytest.approx(2.0)
    silent = tmp_path / "silent.wav"
    silent.write_bytes(wav_bytes(np.zeros(RATE, np.int16)))
    broken = tmp_path / "broken.wav"
    broken.write_bytes(b"not a wav")
    for bad in (silent, broken, tmp_path / "missing.wav"):
        with pytest.raises(VoiceError):
            gemini_tts.check_wav(bad)


# ---- lengthen_tags -------------------------------------------------------------------------------------


def _timings(rows: list[dict[str, Any]]) -> list[WordTiming]:
    return [WordTiming(word=row["word"], start=row["start"], end=row["end"]) for row in rows]


def _write(path: Path, audio: np.ndarray) -> Path:
    path.write_bytes(wav_bytes(audio))
    return path


TWO = script("Alpha.", ["Beta"], "gamma")  # one pause point, after "Alpha."


def test_a_short_tag_quiet_is_lengthened_inside_the_gap(tmp_path: Path) -> None:
    audio = speech(10.0, quiet=((4.0, 0.5),))
    timings = _timings(
        [
            {"word": "Alpha.", "start": 0.1, "end": 3.9},
            {"word": "Beta", "start": 4.6, "end": 7.0},
            {"word": "gamma", "start": 7.0, "end": 9.9},
        ]
    )
    out = tmp_path / "long.wav"
    moved = gemini_tts.lengthen_tags(_write(tmp_path / "v.wav", audio), timings, TWO, out)
    added = constants.TTS_TAG_PAUSE_S - 0.5
    result, rate = read_wav(out)
    assert len(result) / rate == pytest.approx(10.0 + added, abs=0.006)
    assert moved[0] == timings[0]
    for before, after in zip(timings[1:], moved[1:], strict=True):
        assert (after.start, after.end) == pytest.approx(
            (before.start + added, before.end + added), abs=0.006
        )
    split = int(4.0 * RATE)
    assert np.array_equal(result[:split], audio[:split])
    assert np.array_equal(result[-int(5.4 * RATE) :], audio[-int(5.4 * RATE) :])
    assert max(length for _, length in quiet_runs(result, RATE)) == pytest.approx(
        constants.TTS_TAG_PAUSE_S, abs=0.011
    )


def test_the_whole_run_counts_when_the_words_spill_into_it(tmp_path: Path) -> None:
    """The aligner put the word edges inside the quiet (4.0 to 4.5 s); silence goes in between them."""
    audio = speech(10.0, quiet=((4.0, 0.5),))
    timings = _timings(
        [
            {"word": "Alpha.", "start": 0.1, "end": 4.2},
            {"word": "Beta", "start": 4.4, "end": 7.0},
            {"word": "gamma", "start": 7.0, "end": 9.9},
        ]
    )
    out = tmp_path / "long.wav"
    gemini_tts.lengthen_tags(_write(tmp_path / "v.wav", audio), timings, TWO, out)
    result, _ = read_wav(out)
    assert len(result) / RATE == pytest.approx(10.0 + constants.TTS_TAG_PAUSE_S - 0.5, abs=0.006)
    keep = int(4.2 * RATE)
    assert np.array_equal(result[:keep], audio[:keep])


def test_a_tag_quiet_already_long_enough_is_unchanged(tmp_path: Path) -> None:
    audio = speech(10.0, quiet=((3.9, constants.TTS_TAG_PAUSE_S + 0.1),))
    timings = _timings(
        [
            {"word": "Alpha.", "start": 0.1, "end": 3.9},
            {"word": "Beta", "start": 5.2, "end": 7.0},
            {"word": "gamma", "start": 7.0, "end": 9.9},
        ]
    )
    out = tmp_path / "long.wav"
    assert gemini_tts.lengthen_tags(_write(tmp_path / "v.wav", audio), timings, TWO, out) == timings
    assert np.array_equal(read_wav(out)[0], audio)


def test_a_pause_point_with_no_quiet_is_voice_error(tmp_path: Path) -> None:
    timings = _timings(
        [
            {"word": "Alpha.", "start": 0.1, "end": 3.9},
            {"word": "Beta", "start": 4.0, "end": 7.0},
            {"word": "gamma", "start": 7.0, "end": 9.9},
        ]
    )
    with pytest.raises(VoiceError):
        gemini_tts.lengthen_tags(_write(tmp_path / "v.wav", speech(10.0)), timings, TWO, tmp_path / "out.wav")


def test_the_real_hook_take_gets_a_full_pause(tmp_path: Path) -> None:
    """antikythera, run 52527901068: the hook's tag gave 0.71 s; afterwards it is 1.2 s."""
    hook = script("Thirty-five bronze gears. Inside a lump of rock.", ["In 1901,", "divers"], "searched")
    timings = _timings(HOOK["words"])
    assert [t.word for t in timings] == hook.narration_words()
    out = tmp_path / "long.wav"
    moved = gemini_tts.lengthen_tags(FIXTURES / "hook.wav", timings, hook, out)
    added = constants.TTS_TAG_PAUSE_S - 0.71
    assert moved[:8] == timings[:8]
    assert moved[8].start == pytest.approx(timings[8].start + added, abs=0.011)
    result, rate = read_wav(out)
    around = [length for start, length in quiet_runs(result, rate) if 4.0 < start < 4.5]
    assert around == [pytest.approx(constants.TTS_TAG_PAUSE_S, abs=0.011)]


# ---- acceptance (real FFmpeg) ----------------------------------------------------------------------------


@pytest.mark.heavy
def test_acceptance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A real take's audio, tiled to about 82 s, through the real atempo: a readable mono wav, 1.25x shorter
    and with no quiet over the cut, in one request."""
    real, rate = read_wav(FIXTURES / "hook.wav")
    raw = np.tile(real, 11)
    texts: list[str] = []
    monkeypatch.setattr(gemini, "speak", lambda text: texts.append(text) or wav_bytes(raw, rate))
    assert shutil.which("ffmpeg")
    out = tmp_path / "voice.wav"
    seconds = gemini_tts.synthesize(THREE_TAGS, out)
    result, out_rate = read_wav(out)
    assert out_rate == rate and len(texts) == 1
    assert seconds == pytest.approx(len(result) / rate)
    assert seconds <= len(raw) / rate / constants.TTS_TEMPO + 0.05
    assert max(length for _, length in quiet_runs(result, rate)) <= constants.TTS_CUT_S + 0.011
