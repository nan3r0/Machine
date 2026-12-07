"""Silence between sentences in voice.wav (task p3e-pauses, .harness/handoffs/p3e-pauses-plan.md).

Kokoro alone runs one sentence into the next, so synthesize() writes digital silence (zero samples,
the pause times VOICE_SAMPLE_RATE, rounded) after each sentence of validate.py
`sentence_pauses(text, sentence_pause_s, question_pause_s)` but the last. `sentence_pause_s` and
`question_pause_s` are keyword arguments of synthesize() that default to SPEECH_SENTENCE_PAUSE_S
and SPEECH_QUESTION_PAUSE_S, as `speed` defaults to VOICE_SPEED.

The narration is still one KPipeline call with the whole text (revised plan, p3e-pauses-fix):
kokoro 0.9.4 picks the style row by phoneme count (`pack[len(ps)-1]`, pipeline.py infer), so one
call per sentence spoke about 1.6 times slower. The speech stays the audio that call makes, and the
silence is spliced into it:
- Each Result carries `tokens` (misaki MTokens; the fake gives `text`, `phonemes` and `end_ts` in
  seconds from the start of that Result's audio). A sentence ends after the last token, walking the
  text in order, whose text ends at or before the sentence's end in the narration; a token whose
  text is not found in the narration is skipped.
- If that token is its Result's last token, the pause goes after that Result's audio. Otherwise
  the cut is the quietest sample (smallest absolute value, the first if tied) within
  VOICE_CUT_SNAP_S of `round(end_ts * VOICE_SAMPLE_RATE)`, clamped to the audio: the silence goes
  in before that sample. No audio sample is dropped or repeated.
- A token with no `end_ts` (kokoro sets none for a token without phonemes, or after it stops
  timing) uses the nearest earlier token of the same Result that has one; if none has, the pause
  goes at that Result's start. A sentence end that no found token reaches gets its pause at the
  start of the first Result. None of these fail the voice step.
- Text with no pause (one sentence) needs no tokens.

The fake Kokoro makes one Result per line of text (real Kokoro also splits at about 510 phonemes),
with tokens of words, numbers ("3.5") and punctuation runs. Each token sounds for 1000 samples a
character at 0.5; a punctuation run that holds `.`, `!` or `?` has one quiet sample (0.01) QUIET
samples before its end. Its `end_ts` is exact, so the snap has to find the quiet sample to pass.
The heavy tests check the real voice.
"""

import hashlib
import inspect
import re
import sys
import wave
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest

from pipeline import constants, render_one
from pipeline.schema import Script
from pipeline.script import validate
from pipeline.voice import kokoro

ROOT = Path(__file__).resolve().parent.parent.parent
RATE = constants.VOICE_SAMPLE_RATE
PER_CHAR = 1000  # samples of sound per character of a token
QUIET = 300  # the quiet sample sits this many samples before a sentence-end token's end
TOKEN = re.compile(r"\d+(?:\.\d+)?|\w+|[^\w\s]+")


def kpipeline_call(text: str, voice: str | None = None, speed: float = 1.0, split_pattern: str | None = None,
                   model: object = None) -> None:
    """The signature of kokoro.KPipeline.__call__, to read a recorded call however it was made."""


def sound(text: str) -> int:
    """Samples of sound the fake Kokoro makes for `text`."""
    return PER_CHAR * sum(not c.isspace() for c in text)


def token_audio(text: str) -> np.ndarray:
    audio = np.full(sound(text), 0.5, dtype=np.float32)
    if not any(c.isalnum() for c in text) and set(text) & set(".!?"):
        audio[-QUIET] = 0.01
    return audio


def fake_results(text: str, rename: dict[str, str], untimed: set[str]) -> list[SimpleNamespace]:
    results = []
    for line in re.split(r"\n+", text.strip()):
        tokens, audios, end = [], [], 0
        for match in TOKEN.finditer(line):
            audios.append(token_audio(match.group()))
            end += len(audios[-1])
            end_ts = None if match.group() in untimed else end / RATE
            tokens.append(SimpleNamespace(text=rename.get(match.group(), match.group()),
                                          phonemes=match.group(), end_ts=end_ts))
        audio = np.concatenate(audios)
        results.append(SimpleNamespace(audio=SimpleNamespace(numpy=lambda a=audio: a), tokens=tokens))
    return results


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> SimpleNamespace:
    """huggingface_hub writes small files with matching pinned hashes; each KPipeline call records
    its text and yields the fake Results. A token text in `rename` comes back changed, as misaki
    may hand back a token Kokoro rewrote; a token text in `untimed` gets no end_ts."""
    state = SimpleNamespace(texts=[], rename={}, untimed=set(), cache=tmp_path / "cache",
                            module=ModuleType("kokoro"))

    def hf_hub_download(repo_id: str, filename: str, **kwargs: Any) -> str:
        path = Path(kwargs["cache_dir"]) / "fake" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(filename.encode())
        return str(path)

    def speak(*args: Any, **kwargs: Any) -> Any:
        text = inspect.signature(kpipeline_call).bind(*args, **kwargs).arguments["text"]
        state.texts.append(text)
        yield from fake_results(text, state.rename, state.untimed)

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
    is_sound = samples != 0
    edges = np.flatnonzero(np.diff(is_sound.astype(np.int8))) + 1
    bounds = [0, *edges.tolist(), len(is_sound)]
    return [(bool(is_sound[a]), b - a) for a, b in zip(bounds, bounds[1:], strict=False)]


def expected_runs(parts: list[tuple[str, float]]) -> list[tuple[bool, int]]:
    """Runs when every sentence ends inside one Result: each cut lands QUIET samples before the
    sentence's end, so those samples move to the start of the next sentence's run."""
    out = []
    for i, (sentence, pause) in enumerate(parts):
        moved_in = QUIET if i else 0
        moved_out = QUIET if pause else 0
        out.append((True, sound(sentence) + moved_in - moved_out))
        if pause:
            out.append((False, round(pause * RATE)))
    return out


def assert_runs(got: list[tuple[bool, int]], want: list[tuple[bool, int]]) -> None:
    """Same runs in the same order; a silence may differ from its pause by one sample (rounding)."""
    assert [kind for kind, _ in got] == [kind for kind, _ in want], (got, want)
    for (kind, size), (_, size_wanted) in zip(got, want, strict=True):
        assert abs(size - size_wanted) <= (0 if kind else 1), (got, want)


def test_the_whole_narration_is_one_call_with_one_model(tmp_path: Path, fake: SimpleNamespace) -> None:
    """One call keeps Kokoro's pacing: per-sentence calls get slower style rows."""
    text = "What was it? Nobody knew. Gone."
    kokoro.synthesize(text, tmp_path / "voice.wav", fake.cache)
    assert fake.texts == [text]
    assert fake.module.KModel.call_count == 1
    assert fake.module.KPipeline.call_count == 1
    bound = inspect.signature(kpipeline_call).bind(
        *fake.module.KPipeline.return_value.call_args.args,
        **fake.module.KPipeline.return_value.call_args.kwargs).arguments
    assert bound["voice"] == str(fake.cache / "fake" / f"voices/{constants.VOICE_NAME}.pt")
    assert bound["speed"] == constants.VOICE_SPEED


def test_acceptance(tmp_path: Path, fake: SimpleNamespace) -> None:
    """A question is followed by the question pause, a full stop by the sentence pause, each cut
    lands on the quiet sample in the gap, and the narration ends on speech, not silence."""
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


def test_a_decimal_point_is_not_a_sentence_end(tmp_path: Path, fake: SimpleNamespace) -> None:
    out = kokoro.synthesize("It cost 3.5 dollars. Then? Done.", tmp_path / "voice.wav", fake.cache)
    assert_runs(runs(out), expected_runs([
        ("It cost 3.5 dollars.", constants.SPEECH_SENTENCE_PAUSE_S),
        ("Then?", constants.SPEECH_QUESTION_PAUSE_S),
        ("Done.", 0.0),
    ]))


def test_a_sentence_ending_a_result_gets_its_pause_after_that_result(
        tmp_path: Path, fake: SimpleNamespace) -> None:
    """Kokoro splits long text into Results, mostly at a sentence end: the whole first Result
    plays, then the pause, then the next Result."""
    out = kokoro.synthesize("Is it? Yes.\nIt is.", tmp_path / "voice.wav", fake.cache)
    assert_runs(runs(out), [
        (True, sound("Is it?") - QUIET),
        (False, round(constants.SPEECH_QUESTION_PAUSE_S * RATE)),
        (True, QUIET + sound("Yes.")),
        (False, round(constants.SPEECH_SENTENCE_PAUSE_S * RATE)),
        (True, sound("It is.")),
    ])


def test_a_token_missing_from_the_text_does_not_move_the_pauses(
        tmp_path: Path, fake: SimpleNamespace) -> None:
    """misaki can hand back a token whose text differs from the narration; it is skipped, and the
    pauses still follow the sentence ends."""
    fake.rename = {"dollars": "dollarz"}
    out = kokoro.synthesize("It cost 3.5 dollars. Then? Done.", tmp_path / "voice.wav", fake.cache)
    assert_runs(runs(out), expected_runs([
        ("It cost 3.5 dollars.", constants.SPEECH_SENTENCE_PAUSE_S),
        ("Then?", constants.SPEECH_QUESTION_PAUSE_S),
        ("Done.", 0.0),
    ]))


def test_a_sentence_end_with_no_timestamp_uses_the_token_before_it(
        tmp_path: Path, fake: SimpleNamespace) -> None:
    """kokoro leaves end_ts unset on some tokens; the pause still lands in the gap after the
    sentence, found from the earlier token's timestamp, and the voice step does not fail."""
    fake.untimed = {"?"}
    out = kokoro.synthesize("Is it? Yes. Done.", tmp_path / "voice.wav", fake.cache)
    assert_runs(runs(out), expected_runs([
        ("Is it?", constants.SPEECH_QUESTION_PAUSE_S),
        ("Yes.", constants.SPEECH_SENTENCE_PAUSE_S),
        ("Done.", 0.0),
    ]))


def test_one_sentence_has_no_silence(tmp_path: Path, fake: SimpleNamespace) -> None:
    """Kokoro's chunks of one sentence stay back to back, and nothing trails the last sentence."""
    out = kokoro.synthesize("It ended.", tmp_path / "voice.wav", fake.cache)
    assert runs(out) == [(True, sound("It ended."))]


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


@pytest.mark.heavy
def test_real_voice_length_matches_the_length_model(tmp_path: Path) -> None:
    """The voice and predicted_seconds stay in step on a real narration (sample-65s, 31 sentences):
    a change that slows the speech or drops the pauses fails here, not only at the 90 s cap."""
    sample = ROOT / "queue" / "approved" / "sample-65s.json"
    script = Script.model_validate_json(sample.read_text(encoding="utf-8"))
    text = script.narration_text()
    out = kokoro.synthesize(text, tmp_path / "voice.wav", ROOT / render_one.DEFAULT_CACHE_DIR)
    predicted = validate.predicted_seconds(text)
    assert abs(kokoro.check_wav(out) - predicted) <= predicted * constants.SPEECH_LENGTH_TOLERANCE
