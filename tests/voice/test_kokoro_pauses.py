"""Silence between sentences in voice.wav (tasks p3e-pauses and p3e-pause-gap,
.harness/handoffs/p3e-pauses-plan.md and its revisions).

Kokoro alone can run one sentence into the next, so after each sentence of validate.py
`sentence_pauses(text, sentence_pause_s, question_pause_s)` but the last, synthesize() inserts the
pause as digital silence (zero samples), cut back so the whole gap stays within GAP_CAP_S.
`sentence_pause_s` and `question_pause_s` are keyword arguments of synthesize() that default to
SPEECH_SENTENCE_PAUSE_S and SPEECH_QUESTION_PAUSE_S, as `speed` defaults to VOICE_SPEED.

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

The gap is capped (owner, 2026-12-07, revision P1). At each cut, the silence Kokoro already left
there is the run of contiguous near-silent samples on both sides of the cut, near-silent meaning
`abs(sample) < 10 ** (SILENCE_NOISE_DB / 20)` (the floor render QA uses), on the audio of all
Results joined in order: at a cut after a whole Result, the run is that Result's quiet tail plus
the next Result's quiet head. The cut gets `max(0, min(round(pause * VOICE_SAMPLE_RATE),
round(GAP_CAP_S * VOICE_SAMPLE_RATE) - existing samples))` zero samples: the whole pause while
Kokoro's gap plus the pause fits under GAP_CAP_S, less where it would not, none where Kokoro's gap
alone reaches it. Each cut is measured on Kokoro's audio, before any zeros go in.

The fake Kokoro makes one Result per line of text (real Kokoro also splits at about 510 phonemes),
with tokens of words, numbers ("3.5") and punctuation runs. Each token sounds for 1000 samples a
character at 0.5; a punctuation run that holds `.`, `!` or `?` has one quiet sample (0.02, above
the silence floor) QUIET samples before its end. Its `end_ts` is exact, so the snap has to find the
quiet sample to pass. A token text in `fake.after` (or `fake.before`) is followed (or preceded) by
that many samples at `fake.level`, inside the token's own span, so its `end_ts` comes after them.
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
# The texts the pause audition measured (run 47934021942). Named, not globbed: queue/approved/ grows
# with every weekly batch, and CI voices each one on every PR.
MEASURED = [*(ROOT / "queue" / "approved" / f"{name}.json" for name in (
    "antikythera-mechanism", "blood-falls", "clever-hans", "face-on-mars", "linear-b", "sample-65s")),
    ROOT / "tests" / "fixtures" / "scripts" / "demo-data.json"]
RATE = constants.VOICE_SAMPLE_RATE
PER_CHAR = 1000  # samples of sound per character of a token
QUIET = 300  # the quiet sample sits this many samples before a sentence-end token's end
SILENT = 0.005  # Kokoro's own near-silence: below the SILENCE_NOISE_DB floor (0.01), not zero
FLOOR = 10 ** (constants.SILENCE_NOISE_DB / 20)
TOKEN = re.compile(r"\d+(?:\.\d+)?|\w+|[^\w\s]+")


def kpipeline_call(text: str, voice: str | None = None, speed: float = 1.0, split_pattern: str | None = None,
                   model: object = None) -> None:
    """The signature of kokoro.KPipeline.__call__, to read a recorded call however it was made."""


def sound(text: str) -> int:
    """Samples of sound the fake Kokoro makes for `text`."""
    return PER_CHAR * sum(not c.isspace() for c in text)


def token_audio(text: str, state: SimpleNamespace) -> np.ndarray:
    audio = np.full(sound(text), 0.5, dtype=np.float32)
    if not any(c.isalnum() for c in text) and set(text) & set(".!?"):
        audio[-QUIET] = 0.02
    lead = np.full(state.before.get(text, 0), state.level, dtype=np.float32)
    gap = np.full(state.after.get(text, 0), state.level, dtype=np.float32)
    return np.concatenate([lead, audio, gap])


def fake_results(text: str, state: SimpleNamespace) -> list[SimpleNamespace]:
    rename, untimed = state.rename, state.untimed
    results = []
    for line in re.split(r"\n+", text.strip()):
        tokens, audios, end = [], [], 0
        for match in TOKEN.finditer(line):
            audios.append(token_audio(match.group(), state))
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
    may hand back a token Kokoro rewrote; a token text in `untimed` gets no end_ts; `after` and
    `before` give a token Kokoro's own silence (samples at `level`)."""
    state = SimpleNamespace(texts=[], rename={}, untimed=set(), after={}, before={}, level=SILENT,
                            cache=tmp_path / "cache", module=ModuleType("kokoro"))

    def hf_hub_download(repo_id: str, filename: str, **kwargs: Any) -> str:
        path = Path(kwargs["cache_dir"]) / "fake" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(filename.encode())
        return str(path)

    def speak(*args: Any, **kwargs: Any) -> Any:
        text = inspect.signature(kpipeline_call).bind(*args, **kwargs).arguments["text"]
        state.texts.append(text)
        yield from fake_results(text, state)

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


def quiet_runs(path: Path) -> list[tuple[bool, int]]:
    """The wav as (is sound, length) runs, where silence is anything below the SILENCE_NOISE_DB
    floor, as render QA hears it."""
    with wave.open(str(path), "rb") as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    is_sound = np.abs(samples.astype(np.float64) / 32768) >= FLOOR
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


def capped_gap(existing: int, pause_s: float) -> int:
    """Samples of silence at a cut where Kokoro left `existing` near-silent samples: the pause on
    top, cut back to GAP_CAP_S, and never less than what Kokoro left."""
    return min(existing + round(pause_s * RATE), max(existing, round(constants.GAP_CAP_S * RATE)))


@pytest.mark.parametrize("kokoro_s", [constants.SPEECH_QUESTION_PAUSE_S / 3,
                                      constants.GAP_CAP_S - constants.SPEECH_QUESTION_PAUSE_S / 2,
                                      constants.GAP_CAP_S + 0.1])
def test_kokoro_gap_inside_a_result_gets_the_pause_up_to_the_cap(
        tmp_path: Path, fake: SimpleNamespace, kokoro_s: float) -> None:
    """Kokoro's own near-silence after a question keeps the whole pause on top while the sum fits
    under GAP_CAP_S; a longer one is cut back to the cap, and one already over the cap gets no
    zeros. The cut lands inside the gap, so both sides of it count."""
    kokoro_n = round(kokoro_s * RATE)
    fake.after = {"?": kokoro_n}
    out = kokoro.synthesize("What was it? Nobody knew. Gone.", tmp_path / "voice.wav", fake.cache)
    assert_runs(quiet_runs(out), [
        (True, sound("What was it?")),
        (False, capped_gap(kokoro_n, constants.SPEECH_QUESTION_PAUSE_S)),
        (True, sound("Nobody knew.") - QUIET),
        (False, round(constants.SPEECH_SENTENCE_PAUSE_S * RATE)),
        (True, QUIET + sound("Gone.")),
    ])


@pytest.mark.parametrize("part_s", [0.5, 0.1])
def test_kokoro_gap_across_results_counts_toward_the_cap(
        tmp_path: Path, fake: SimpleNamespace, part_s: float) -> None:
    """Where Kokoro splits its output, one Result's quiet tail and the next one's quiet head make
    one gap (the pause audition's worst case: about 1.09 s, plus the pause, reached QA's 1.5 s
    limit). Tail and head of 0.5 s each plus the pause pass the cap, so the gap is cut back to it,
    though either part alone plus the pause fits; parts of 0.1 s keep the whole pause."""
    part = round(part_s * RATE)
    fake.after, fake.before = {"!": part}, {"It": part}
    out = kokoro.synthesize("Is it? Yes!\nIt is.", tmp_path / "voice.wav", fake.cache)
    assert_runs(quiet_runs(out), [
        (True, sound("Is it?") - QUIET),
        (False, round(constants.SPEECH_QUESTION_PAUSE_S * RATE)),
        (True, QUIET + sound("Yes!")),
        (False, capped_gap(2 * part, constants.SPEECH_QUESTION_PAUSE_S)),
        (True, sound("It is.")),
    ])


def test_a_gap_above_the_silence_floor_is_not_counted(tmp_path: Path, fake: SimpleNamespace) -> None:
    """Quiet sound that QA would not call silence (above SILENCE_NOISE_DB) does not count toward
    the cap, however long: the full pause of zeros still goes in."""
    fake.after = {"?": round((constants.GAP_CAP_S + 0.1) * RATE)}
    fake.level = 2 * FLOOR
    out = kokoro.synthesize("What was it? Nobody knew. Gone.", tmp_path / "voice.wav", fake.cache)
    silences = [size for kind, size in runs(out) if not kind]
    wanted = [round(pause * RATE)
              for pause in (constants.SPEECH_QUESTION_PAUSE_S, constants.SPEECH_SENTENCE_PAUSE_S)]
    assert len(silences) == len(wanted), silences
    assert all(abs(got - want) <= 1 for got, want in zip(silences, wanted, strict=True)), silences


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
@pytest.mark.retired_by("p3i-voice-writer")  # predicted_seconds becomes the Gemini model and takes the Script
@pytest.mark.parametrize("path", MEASURED, ids=lambda path: path.stem)
def test_real_voice_fits_the_length_model_and_the_silence_limit(tmp_path: Path, path: Path) -> None:
    """Each measured script (sample-65s among them) voiced with the real Kokoro: its length stays
    within SPEECH_LENGTH_TOLERANCE of predicted_seconds, so a change that slows the speech or adds
    to the pauses fails here and not only at the 90 s cap, and no silence reaches MAX_SILENCE_S,
    the render QA limit (no music bed, so the voice's silence is the video's)."""
    text = Script.model_validate_json(path.read_text(encoding="utf-8")).narration_text()
    out = kokoro.synthesize(text, tmp_path / "voice.wav", ROOT / render_one.DEFAULT_CACHE_DIR)
    predicted = validate.predicted_seconds(text)
    assert abs(kokoro.check_wav(out) - predicted) <= predicted * constants.SPEECH_LENGTH_TOLERANCE
    longest = max(size for kind, size in quiet_runs(out) if not kind) / RATE
    assert longest < constants.MAX_SILENCE_S
