"""The signature tune and its mix (task p3i-music; docs/DESIGN.md "Music"; plan
.harness/handoffs/p3i-voice-plan.md, "Tune and mix"). The golden fixture pins assets/music/signature.py
before the port deletes it (tests/fixtures/music/README.md). FFmpeg is faked except in the heavy test."""

import shutil
import subprocess
import wave
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from pipeline import constants
from pipeline.render import music
from pipeline.render.music import Cue
from pipeline.schema import Script, WordTiming
from tests.voice_kit import read_wav, script

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
GOLDEN = np.load(FIXTURES / "music" / "golden.npz")
STEP_S = 1.5  # one word every 1.5 s, so no cue below lands at 0
WORD_S = 1.2


def timings(story: Script) -> list[WordTiming]:
    return [WordTiming(word=word, start=i * STEP_S, end=i * STEP_S + WORD_S)
            for i, word in enumerate(story.narration_words())]


def expected(build: float, reveal_word: int) -> Cue:
    r = reveal_word * STEP_S
    return Cue(build=build, cut=r - constants.MUSIC_CUT_LEAD_S, resume=r - constants.MUSIC_RESUME_LEAD_S)


def golden_matches(samples: np.ndarray, key: str) -> None:
    stride = int(GOLDEN["stride"])
    assert samples.shape == (int(constants.MUSIC_SAMPLE_RATE * float(GOLDEN["seconds"])), 2)
    assert samples.dtype == np.float64
    np.testing.assert_allclose(samples[::stride], GOLDEN[key], atol=1e-6)


HOOK, LOOP, ANSWER = "A hook here.", "And it began like this.", "A Greek workshop did."
# The hook is words 0 to 2; each comment gives the last question's word and the reveal's first word.
QUESTION_THEN_REVEAL = script(HOOK, ["Who built it?", "Nobody knew for years.", ANSWER], LOOP, 2)  # 5, 10
NO_QUESTION = script(HOOK, ["Nobody knew.", "For many years.", ANSWER], LOOP, reveal=2)  # none, 8
QUESTION_RIGHT_BEFORE = script(HOOK, ["Nobody knew for years.", "Who built it?", ANSWER], LOOP, 2)  # 9, 10
QUESTION_AFTER_TOO = script(HOOK, ["Who built it?", "Nobody knew.", ANSWER, "Why does it matter?"], LOOP,
                            reveal=2)  # 5, 8
NO_REVEAL = script(HOOK, ["Who built it?", "Nobody knew for years.", ANSWER], LOOP)


def cued(story: Script) -> Cue | None:
    return music.cue(story, timings(story))


def test_acceptance() -> None:
    """The port sounds the same as signature.py for the same cues, and the cues come from the reveal mark."""
    golden_cue = Cue(*(float(x) for x in GOLDEN["cue"]))
    golden_matches(music.tune(float(GOLDEN["seconds"]), golden_cue), "cued")
    golden_matches(music.tune(float(GOLDEN["seconds"]), None), "plain")
    assert cued(QUESTION_THEN_REVEAL) == pytest.approx(expected(6 * STEP_S, 10))


# ---- cue -----------------------------------------------------------------------------------------------


def test_the_build_up_starts_after_the_last_question_before_the_reveal() -> None:
    assert cued(QUESTION_THEN_REVEAL) == pytest.approx(expected(6 * STEP_S, 10))


def test_a_question_after_the_reveal_does_not_move_the_build_up() -> None:
    assert cued(QUESTION_AFTER_TOO) == pytest.approx(expected(6 * STEP_S, 8))


def test_no_question_gives_a_fixed_build_up_before_the_reveal() -> None:
    assert cued(NO_QUESTION) == pytest.approx(expected(8 * STEP_S - constants.MUSIC_BUILD_S, 8))


def test_a_question_right_before_the_reveal_falls_back_to_the_fixed_build_up() -> None:
    """Blood-falls: the first word after the question is the reveal itself, which is after the cut."""
    assert cued(QUESTION_RIGHT_BEFORE) == pytest.approx(expected(10 * STEP_S - constants.MUSIC_BUILD_S, 10))


def test_the_fixed_build_up_never_starts_before_the_voice() -> None:
    fast = [WordTiming(word=w, start=i * 0.3, end=i * 0.3 + 0.25)
            for i, w in enumerate(NO_QUESTION.narration_words())]
    found = music.cue(NO_QUESTION, fast)
    assert found is not None and found.build == 0.0
    assert found.cut == pytest.approx(8 * 0.3 - constants.MUSIC_CUT_LEAD_S)


def test_no_reveal_mark_gives_no_cue_even_with_long_pauses() -> None:
    """Never a guess from pauses (lessons 2026-12-27, 2026-12-29)."""
    spaced = timings(NO_REVEAL)
    spaced[6:] = [t.model_copy(update={"start": t.start + 3.0, "end": t.end + 3.0}) for t in spaced[6:]]
    assert music.cue(NO_REVEAL, spaced) is None


# ---- tune, write ---------------------------------------------------------------------------------------


def test_the_tune_peaks_at_one_half_and_is_as_long_as_asked() -> None:
    samples = music.tune(7.3, None)
    assert samples.shape == (int(constants.MUSIC_SAMPLE_RATE * 7.3), 2)
    assert np.abs(samples).max() == pytest.approx(0.5)


def test_the_music_is_silent_between_the_cut_and_the_chord() -> None:
    at = Cue(build=12.0, cut=20.35, resume=20.95)
    samples = music.tune(30.0, at)
    rate = constants.MUSIC_SAMPLE_RATE
    # The cut fades over 0.05 s; the chord is struck 0.12 s before the resume.
    assert np.abs(samples[int((at.cut + 0.06) * rate):int((at.resume - 0.13) * rate)]).max() < 1e-9


def test_write_stores_16_bit_stereo_at_the_tune_rate(tmp_path: Path) -> None:
    samples = np.array([[0.0, 0.5], [-0.5, 0.25], [0.1, -0.1]])
    out = tmp_path / "tune.wav"
    music.write(samples, out)
    with wave.open(str(out)) as wav:
        shape = (wav.getnchannels(), wav.getsampwidth(), wav.getframerate())
        assert shape == (2, 2, constants.MUSIC_SAMPLE_RATE)
        data = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").reshape(-1, 2)
    np.testing.assert_array_equal(data, (samples * 32767).astype("<i2"))


# ---- mix -----------------------------------------------------------------------------------------------


class FakeFFmpeg:
    def __init__(self, returncode: int = 0, error: Exception | None = None) -> None:
        self.returncode, self.error = returncode, error
        self.calls: list[tuple[list[str], dict[str, Any]]] = []

    def run(self, args: list[str], **kwargs: Any) -> SimpleNamespace:
        self.calls.append((list(args), kwargs))
        Path(args[-1]).write_bytes(b"partial")
        if self.error:
            raise self.error
        return SimpleNamespace(args=args, returncode=self.returncode, stdout="", stderr="mix broke\n")


@pytest.fixture
def paths(tmp_path: Path) -> SimpleNamespace:
    voice, tune_wav = tmp_path / "voice.wav", tmp_path / "tune.wav"
    voice.write_bytes(b"RIFF")
    tune_wav.write_bytes(b"RIFF")
    return SimpleNamespace(voice=voice, tune=tune_wav, out=tmp_path / "mix.wav")


def test_mix_is_one_ffmpeg_call_with_the_design_numbers(monkeypatch: pytest.MonkeyPatch,
                                                         paths: SimpleNamespace) -> None:
    fake = FakeFFmpeg()
    monkeypatch.setattr(subprocess, "run", fake.run)
    music.mix(paths.voice, paths.tune, paths.out)
    assert len(fake.calls) == 1
    args, kwargs = fake.calls[0]
    assert args[0] == "ffmpeg" and args[-1] == str(paths.out)
    assert "-hide_banner" in args and args[args.index("-loglevel") + 1] == "error"
    assert str(paths.voice) in args and str(paths.tune) in args
    voice_at = args.index(str(paths.voice))
    assert args[voice_at - 3 : voice_at] == ["-f", "wav", "-i"]
    graph = " ".join(args)
    for needed in (f"{constants.MUSIC_GAIN_DB}dB", "sidechaincompress",
                   f"threshold={constants.MUSIC_DUCK_THRESHOLD}", f"ratio={constants.MUSIC_DUCK_RATIO}",
                   f"attack={constants.MUSIC_DUCK_ATTACK_MS}", f"release={constants.MUSIC_DUCK_RELEASE_MS}",
                   "amix", "normalize=0", "alimiter", f"limit={constants.MUSIC_LIMIT}", "level=0"):
        assert needed in graph, needed
    voice_format = f"aformat=sample_rates={constants.MUSIC_SAMPLE_RATE}:channel_layouts=stereo"
    assert voice_format in graph and graph.index(voice_format) < graph.index("sidechaincompress")
    assert args[args.index("-c:a") + 1] == "pcm_s16le"
    assert not kwargs.get("shell")
    assert 0 < kwargs["timeout"] < float("inf")


@pytest.mark.parametrize("fake", [FakeFFmpeg(returncode=1),
                                  FakeFFmpeg(error=subprocess.TimeoutExpired(["ffmpeg"], 1)),
                                  FakeFFmpeg(error=FileNotFoundError("ffmpeg"))])
def test_a_failed_mix_raises_and_leaves_no_output(monkeypatch: pytest.MonkeyPatch, paths: SimpleNamespace,
                                                  fake: FakeFFmpeg) -> None:
    monkeypatch.setattr(subprocess, "run", fake.run)
    with pytest.raises(RuntimeError, match="mix"):
        music.mix(paths.voice, paths.tune, paths.out)
    assert not paths.out.exists()


@pytest.mark.heavy
def test_the_real_mix_is_exactly_as_long_as_the_voice(tmp_path: Path) -> None:
    assert shutil.which("ffmpeg")
    voice = FIXTURES / "voice" / "hook.wav"
    audio, rate = read_wav(voice)
    seconds = len(audio) / rate
    tune_wav, out = tmp_path / "tune.wav", tmp_path / "mix.wav"
    music.write(music.tune(seconds + 2.0, None), tune_wav)
    music.mix(voice, tune_wav, out)
    with wave.open(str(out)) as wav:
        shape = (wav.getnchannels(), wav.getsampwidth(), wav.getframerate())
        assert shape == (2, 2, constants.MUSIC_SAMPLE_RATE)
        assert wav.getnframes() / wav.getframerate() == pytest.approx(seconds, abs=0.002)
        mixed = np.frombuffer(wav.readframes(wav.getnframes()), "<i2") / 32768
    assert 0.05 < np.abs(mixed).max() <= constants.MUSIC_LIMIT + 0.01
