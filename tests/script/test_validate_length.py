"""Predicted spoken length (tasks p3c-syllables and p3e-pauses, p3c-plan.md "Syllable check",
p3e-pauses-plan.md, lessons.md 2026-11-27).

Kokoro paces by syllables, not words, and the voice inserts a pause after each sentence but the
last (tests/voice/test_kokoro_pauses.py). So validate predicts the seconds of
`script.narration_text()` as syllables / SPEECH_SYLLABLES_PER_MIN * 60 plus the pauses of
`sentence_pauses(text, SPEECH_SENTENCE_PAUSE_S, SPEECH_QUESTION_PAUSE_S)` (rules in
tests/script/test_sentence_pauses.py), the same pauses the voice inserts, and rejects a script
outside TIKTOK_SECONDS. The word
range stays as a size cap. The rate was fitted in the p3c-voice-liam spike (am_liam at 0.75) with
exactly the counting rules below, so these tests lock those rules and nothing more (no silent-e
rule).

Public functions in pipeline/script/validate.py, each on any text:
- `spell_numbers(text) -> str`: every `\\d+(?:,\\d{3})*(?:\\.\\d+)?` spelled as Kokoro reads it, the
  rest of the text unchanged. A four-digit number from 1100 to 1999 or 2010 up, with no comma and
  no decimal part, reads as two pairs ("1997" nineteen ninety-seven, "1905" nineteen oh five,
  "1900" nineteen hundred). Every other number is a cardinal without "and" ("3,219" three
  thousand two hundred nineteen, "2005" two thousand five). A decimal part reads "point" and then
  each digit. Tens and units join with a hyphen ("ninety-seven").
- `syllables(text) -> int`: after spell_numbers, each whitespace word that contains a letter
  counts its lowercased `[aeiouy]+` groups, at least 1.
- `predicted_seconds(text) -> float`: the formula above. `full_stops` is gone: nothing uses it.
`problems(script)` reports a script whose predicted seconds lie outside TIKTOK_SECONDS with a
message that starts "narration" and contains "seconds".
"""

from pathlib import Path

import pytest

from pipeline import constants
from pipeline.schema import Script
from pipeline.script import validate
from tests.script.scripts import make_script, scene

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "queue" / "approved" / "sample-65s.json"
DEMO = ROOT / "tests" / "fixtures" / "scripts" / "demo-data.json"
LOW_S, HIGH_S = constants.TIKTOK_SECONDS
PER_SYLLABLE_S = 60 / constants.SPEECH_SYLLABLES_PER_MIN
PAUSE_S = constants.SPEECH_SENTENCE_PAUSE_S
QUESTION_S = constants.SPEECH_QUESTION_PAUSE_S
MARGIN_S = 0.5  # boundary cases sit this far from a bound, so float rounding cannot flip them
# The short-word text the Phase 2 tests used. It passes the word rule, but the spike's short-word
# text (175 words) spoke in only 46.62 s, so this one (180 words, 249 syllables, about 59 s
# predicted) is under the 62 s floor too.
SHORT_WORDS = ("the sound came back again and again across the cold dark water "
               "and nobody on the ships could say what made it")


def narration(path: Path) -> str:
    return Script.model_validate_json(path.read_text(encoding="utf-8")).narration_text()


def length_problems(script: Script) -> list[str]:
    return [m for m in validate.problems(script) if m.startswith("narration") and "seconds" in m]


def script_of(words: int, syllables: int) -> Script:
    """`words` words and `syllables` syllables under the locked rules, two sentence ends (hook
    "Listen." and loop line "Gone.", 2 syllables each, so one pause) and none in the scenes. The body mixes
    "over" (2 syllables) and "word" (1), short enough to stay under NARRATION_MAX_CHARS."""
    body = words - 2
    twos = syllables - 4 - body
    assert 0 <= twos <= body, (words, syllables)
    pool = ["over"] * twos + ["word"] * (body - twos)
    sizes = [len(pool[i::7]) for i in range(7)]
    chunks, start = [], 0
    for size in sizes:
        chunks.append(" ".join(pool[start:start + size]))
        start += size
    return make_script(hook="Listen.", loop_line="Gone.", scenes=[scene(c, [101]) for c in chunks])


def syllables_for(seconds: float) -> int:
    """Syllables of a script_of() script whose predicted seconds are closest to `seconds` (one
    syllable is about 0.24 s, well inside MARGIN_S)."""
    return round((seconds - PAUSE_S) / PER_SYLLABLE_S)


# --- spelling numbers ----------------------------------------------------------------------------

@pytest.mark.parametrize(("text", "spoken"), [
    ("1997", "nineteen ninety-seven"),
    ("1905", "nineteen oh five"),
    ("1900", "nineteen hundred"),
    ("1100", "eleven hundred"),
    ("2010", "twenty ten"),
    ("2013", "twenty thirteen"),
    ("2005", "two thousand five"),
    ("2000", "two thousand"),
    ("2009", "two thousand nine"),
    ("1099", "one thousand ninety-nine"),
    ("1,900", "one thousand nine hundred"),
    ("3,219", "three thousand two hundred nineteen"),
    ("100", "one hundred"),
    ("300", "three hundred"),
    ("95", "ninety-five"),
    ("7", "seven"),
    ("3.5", "three point five"),
    ("2.75", "two point seven five"),
])
def test_numbers_are_spelled_as_kokoro_reads_them(text: str, spoken: str) -> None:
    assert validate.spell_numbers(text) == spoken


def test_text_around_numbers_is_kept() -> None:
    assert (validate.spell_numbers("In 1997, about 3,219 people saw it.")
            == "In nineteen ninety-seven, about three thousand two hundred nineteen people saw it.")
    assert validate.spell_numbers("No numbers here...") == "No numbers here..."


# --- syllables -----------------------------------------------------------------------------------

@pytest.mark.parametrize(("text", "count"), [
    ("the", 1),
    ("make", 2),  # no silent-e rule: the fitted rate absorbs that bias
    ("came back", 3),
    ("mysterious", 3),
    ("rhythm", 1),
    ("queue", 1),
    ("Hmm", 1),  # a letter but no vowel group still counts 1
    ("Bloop.", 1),
    ("SIGNAL", 2),
    ("twenty-one", 4),  # one whitespace word, but the hyphen splits "y" from "o"
    ("— ...", 0),  # no letter, no syllable
    ("1997", 8),  # nineteen (3) ninety-seven (5)
    ("3.5", 4),  # three (1) point (1) five (2)
    ("", 0),
])
def test_syllables_count_vowel_groups_after_spelling(text: str, count: int) -> None:
    assert validate.syllables(text) == count


def test_the_spike_texts_count_as_the_fit_counted_them() -> None:
    """p3c-voice-samples counted these with the same rules; the fitted rate holds only for them.
    Neither has a question, so every pause is the sentence pause."""
    for path, words, syllables, sentences in ((SAMPLE, 167, 315, 31), (DEMO, 181, 292, 21)):
        text = narration(path)
        assert len(text.split()) == words, path.name
        assert validate.syllables(text) == syllables, path.name
        pauses = [pause for _, pause in validate.sentence_pauses(text, PAUSE_S, QUESTION_S)]
        assert pauses == [PAUSE_S] * (sentences - 1) + [0.0], path.name


KOKORO_MODEL = pytest.mark.retired_by("p3i-voice-writer")  # the Gemini model: tests/script/test_reveal.py


@KOKORO_MODEL
def test_predicted_seconds_formula() -> None:
    text = narration(SAMPLE)
    assert validate.predicted_seconds(text) == pytest.approx(315 * PER_SYLLABLE_S + 30 * PAUSE_S)
    assert validate.predicted_seconds("") == 0


@pytest.mark.parametrize(("text", "syllables", "pauses"), [
    ("Listen.", 2, 0.0),  # no pause after the last sentence
    ("What was it? Nobody knew. Gone.", 9, QUESTION_S + PAUSE_S),
    ("Really?! Yes. Wait... and then", 6, QUESTION_S + 2 * PAUSE_S),
    ("about 3.5 million.", 8, 0.0),
])
@KOKORO_MODEL
def test_predicted_seconds_count_the_inserted_pauses(text: str, syllables: int, pauses: float) -> None:
    assert validate.syllables(text) == syllables
    assert validate.predicted_seconds(text) == pytest.approx(syllables * PER_SYLLABLE_S + pauses)


# --- the length rule -----------------------------------------------------------------------------

@pytest.mark.parametrize(("words", "seconds"), [
    (constants.TIKTOK_WORDS[0], LOW_S + MARGIN_S),
    (constants.TIKTOK_WORDS[1], HIGH_S - MARGIN_S),
])
@KOKORO_MODEL
def test_predicted_seconds_just_inside_pass(words: int, seconds: float) -> None:
    script = script_of(words, syllables_for(seconds))
    assert LOW_S < validate.predicted_seconds(script.narration_text()) < HIGH_S
    assert validate.problems(script) == []


@pytest.mark.parametrize(("words", "seconds"), [
    (constants.TIKTOK_WORDS[0], LOW_S - MARGIN_S),
    (constants.TIKTOK_WORDS[1], HIGH_S + MARGIN_S),
])
@KOKORO_MODEL
def test_predicted_seconds_just_outside_fail(words: int, seconds: float) -> None:
    script = script_of(words, syllables_for(seconds))
    found = validate.problems(script)
    assert length_problems(script), found
    assert not any(f"{words} words" in m for m in found), "the word rule passes this script"


@KOKORO_MODEL
def test_hook_and_loop_line_count() -> None:
    """The rule reads narration_text(), not only the scenes: 69 more hook sentences add about 33 s."""
    inside = script_of(constants.TIKTOK_WORDS[0], syllables_for(LOW_S + MARGIN_S))
    assert validate.problems(inside) == []
    long_hook = make_script(hook="Listen. " * 70, loop_line=inside.loop_line,
                            scenes=[s.model_dump() for s in inside.scenes])
    assert length_problems(long_hook)


def test_long_words_inside_the_word_range_are_rejected() -> None:
    """156 words, mostly of three syllables, predict about 110 s."""
    script = make_script(hook="Listen.", loop_line="Gone.",
                         scenes=[scene(" ".join(["memory"] * 22), [101]) for _ in range(7)])
    assert constants.TIKTOK_WORDS[0] <= len(script.narration_words()) <= constants.TIKTOK_WORDS[1]
    assert length_problems(script)


@KOKORO_MODEL
def test_acceptance() -> None:
    """The spike's counts hold, a good script passes, and a short-word script that the word rule
    passes is rejected for its predicted seconds (the demo-data miss of lessons.md 2026-11-27)."""
    sample = narration(SAMPLE)
    assert validate.syllables(sample) == 315
    assert validate.problems(make_script()) == []
    short = make_script(scenes=[scene(SHORT_WORDS, [101 + i]) for i in range(8)])
    low, high = constants.TIKTOK_WORDS
    assert low <= len(short.narration_words()) <= high
    assert validate.predicted_seconds(short.narration_text()) < LOW_S - MARGIN_S
    found = validate.problems(short)
    assert length_problems(short), found
    assert len(found) == 1, found
