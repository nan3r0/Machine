"""Silence between sentences in voice.wav (task p3e-pauses, .harness/handoffs/p3e-pauses-plan.md).

Kokoro alone runs one sentence into the next, so synthesize() speaks each sentence of validate.py
`sentence_pauses(text, sentence_pause_s, question_pause_s)` with its own call to one KPipeline
(KModel and KPipeline are built once) and writes digital silence (zero samples, the pause times
VOICE_SAMPLE_RATE, rounded) after each sentence but the last. A sentence's chunks stay back to
back; the pause goes only between sentences. `sentence_pause_s` and `question_pause_s` are
keyword arguments of synthesize() that default to SPEECH_SENTENCE_PAUSE_S and
SPEECH_QUESTION_PAUSE_S, as `speed` defaults to VOICE_SPEED.

Kokoro is faked in sys.modules: each call yields two chunks of non-zero audio whose length depends
on the sentence, so the wav shows which sentence each run of sound is. The heavy test checks the
real voice.
"""

import hashlib
import inspect
import sys
import wave
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest

from pipeline import constants, render_one
from pipeline.voice import kokoro

ROOT = Path(__file__).resolve().parent.parent.parent
RATE = constants.VOICE_SAMPLE_RATE
TAIL = 7  # samples in each call's second chunk


def kpipeline_call(text: str, voice: str | None = None, speed: float = 1.0, split_pattern: str | None = None,
                   model: object = None) -> None:
    """The signature of kokoro.KPipeline.__call__, to read a recorded call however it was made."""


def spoken(sentence: str) -> int:
    """Samples of sound the fake Kokoro makes for one call."""
    return 10 * len(sentence) + TAIL


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> SimpleNamespace:
    """huggingface_hub writes small files with matching pinned hashes; each KPipeline call records
    its text and yields 10 samples a character at 0.5, then TAIL samples at -0.25."""
    state = SimpleNamespace(texts=[], cache=tmp_path / "cache", module=ModuleType("kokoro"))

    def hf_hub_download(repo_id: str, filename: str, **kwargs: Any) -> str:
        path = Path(kwargs["cache_dir"]) / "fake" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(filename.encode())
        return str(path)

    def speak(*args: Any, **kwargs: Any) -> Any:
        text = inspect.signature(kpipeline_call).bind(*args, **kwargs).arguments["text"]
        state.texts.append(text)
        for values in ([0.5] * 10 * len(text), [-0.25] * TAIL):
            audio = np.array(values, dtype=np.float32)
            yield SimpleNamespace(audio=SimpleNamespace(numpy=lambda a=audio: a))

    hub = ModuleType("huggingface_hub")
    hub.hf_hub_download = hf_hub_download  # type: ignore[attr-defined]
    state.module.KModel = MagicMock(name="KModel")
    state.module.KPipeline = MagicMock(name="KPipeline")
    state.module.KPipeline.return_value.side_effect = speak
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    monkeypatch.setitem(sys.modules, "kokoro", state.module)
    for repo_path in constants.VOICE_FILE_SHA256:
        digest = hashlib.sha256(repo_path.encode()).hexdigest()
        monkeypatch.setitem(constants.VOICE_FILE_SHA256, repo_path, digest)
    return state


def runs(path: Path) -> list[tuple[bool, int]]:
    """The wav as (is sound, length) runs: consecutive samples that are all non-zero or all zero."""
    with wave.open(str(path), "rb") as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    sound = samples != 0
    edges = np.flatnonzero(np.diff(sound.astype(np.int8))) + 1
    bounds = [0, *edges.tolist(), len(sound)]
    return [(bool(sound[a]), b - a) for a, b in zip(bounds, bounds[1:], strict=False)]


def expected_runs(parts: list[tuple[str, float]]) -> list[tuple[bool, int]]:
    out = []
    for sentence, pause in parts:
        out.append((True, spoken(sentence)))
        if pause:
            out.append((False, round(pause * RATE)))
    return out


def assert_runs(got: list[tuple[bool, int]], want: list[tuple[bool, int]]) -> None:
    """Same runs in the same order; a silence may differ from its pause by one sample (rounding)."""
    assert [kind for kind, _ in got] == [kind for kind, _ in want], (got, want)
    for (kind, size), (_, size_wanted) in zip(got, want, strict=True):
        assert abs(size - size_wanted) <= (0 if kind else 1), (got, want)


def test_each_sentence_is_its_own_call_with_one_model(tmp_path: Path, fake: SimpleNamespace) -> None:
    kokoro.synthesize("What was it? Nobody knew. Gone.", tmp_path / "voice.wav", fake.cache)
    assert fake.texts == ["What was it?", "Nobody knew.", "Gone."]
    assert fake.module.KModel.call_count == 1
    assert fake.module.KPipeline.call_count == 1
    for call in fake.module.KPipeline.return_value.call_args_list:
        bound = inspect.signature(kpipeline_call).bind(*call.args, **call.kwargs).arguments
        assert bound["voice"] == str(fake.cache / "fake" / f"voices/{constants.VOICE_NAME}.pt")
        assert bound["speed"] == constants.VOICE_SPEED


def test_acceptance(tmp_path: Path, fake: SimpleNamespace) -> None:
    """A question is followed by the question pause, a full stop by the sentence pause, and the
    narration ends on speech, not silence."""
    out = kokoro.synthesize("What was it? Nobody knew. Gone.", tmp_path / "voice.wav", fake.cache)
    assert_runs(runs(out), expected_runs([
        ("What was it?", constants.SPEECH_QUESTION_PAUSE_S),
        ("Nobody knew.", constants.SPEECH_SENTENCE_PAUSE_S),
        ("Gone.", 0.0),
    ]))


def test_sentences_are_never_joined_with_no_gap(tmp_path: Path, fake: SimpleNamespace) -> None:
    out = kokoro.synthesize("One. Two! Three... Four? Five.", tmp_path / "voice.wav", fake.cache)
    got = runs(out)
    assert [kind for kind, _ in got] == [True, False] * 4 + [True]
    assert all(size >= round(constants.SPEECH_SENTENCE_PAUSE_S * RATE) - 1 for kind, size in got if not kind)


def test_one_sentence_has_no_silence(tmp_path: Path, fake: SimpleNamespace) -> None:
    """Kokoro's chunks of one sentence stay back to back, and nothing trails the last sentence."""
    out = kokoro.synthesize("It ended.", tmp_path / "voice.wav", fake.cache)
    assert runs(out) == [(True, spoken("It ended."))]


def test_pause_lengths_can_be_set_per_call(tmp_path: Path, fake: SimpleNamespace) -> None:
    """The owner's listening run (p3e-pause-audition) voices the same text with other pauses."""
    out = kokoro.synthesize("Why? Because.  Done.", tmp_path / "voice.wav", fake.cache,
                            sentence_pause_s=0.1, question_pause_s=0.25)
    assert_runs(runs(out), expected_runs([("Why?", 0.25), ("Because.", 0.1), ("Done.", 0.0)]))


def test_the_pause_defaults_are_the_constants() -> None:
    params = inspect.signature(kokoro.synthesize).parameters
    assert params["sentence_pause_s"].default == constants.SPEECH_SENTENCE_PAUSE_S
    assert params["question_pause_s"].default == constants.SPEECH_QUESTION_PAUSE_S


@pytest.mark.heavy
def test_real_voice_pauses_after_a_question(tmp_path: Path) -> None:
    """With the real Kokoro, the gap after "?" is quiet (below SILENCE_NOISE_DB) for at least the
    question pause."""
    out = kokoro.synthesize("Is it real? It is.", tmp_path / "voice.wav", ROOT / render_one.DEFAULT_CACHE_DIR)
    with wave.open(str(out), "rb") as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float64) / 32768
    quiet = np.abs(samples) < 10 ** (constants.SILENCE_NOISE_DB / 20)
    loud = np.flatnonzero(~quiet)
    inner = quiet[loud[0]:loud[-1]]
    edges = np.flatnonzero(np.diff(np.concatenate(([0], inner.astype(np.int8), [0]))))
    longest = max((b - a for a, b in zip(edges[::2], edges[1::2], strict=True)), default=0)
    assert longest >= constants.SPEECH_QUESTION_PAUSE_S * RATE
