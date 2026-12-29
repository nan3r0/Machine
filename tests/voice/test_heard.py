"""align.heard_problems, the heard-words check (task p3i-voice; plan "Voice step"). Forced alignment puts
every script word somewhere, so only a transcription shows a word the voice added or skipped. The real
cases are the takes of spike run 52527901068 (tests/fixtures/voice/heard.json, p3i-voice-measure)."""

import json
from pathlib import Path

import pytest

from pipeline import constants
from pipeline.schema import Script
from pipeline.voice import align

ROOT = Path(__file__).resolve().parent.parent.parent
HEARD: dict[str, str] = json.loads((ROOT / "tests/fixtures/voice/heard.json").read_text(encoding="utf-8"))


# The loop lines the spike voiced. p3i-voice-writer rewords antikythera's (owner, 2026-12-29), but the
# take in heard.json was read from this one.
SPOKEN_LOOP_LINES = {"antikythera-mechanism": "And it all started with"}


def words(name: str) -> list[str]:
    raw = (ROOT / "queue/approved" / f"{name}.json").read_text(encoding="utf-8")
    # The spike sent each ellipsis as a comma; the spoken words are the same.
    script = Script.model_validate_json(raw.replace("...", ","))
    if name in SPOKEN_LOOP_LINES:
        script = script.model_copy(update={"loop_line": SPOKEN_LOOP_LINES[name]})
    return script.narration_words()


@pytest.mark.parametrize("name", ["sample-65s", "clever-hans", "blood-falls", "linear-b"])
def test_the_measured_takes_pass_with_their_names_and_small_slips(name: str) -> None:
    """Names (Pfungst, Kober, Ventris), "von Austin", "from millennia", "the massive cache" are changed
    words under the tolerance; split compounds and spelled numbers are the same words."""
    assert align.heard_problems(HEARD[name], words(name)) == []


def test_the_antikythera_take_fails_on_the_word_it_added_after_the_last_line() -> None:
    problems = align.heard_problems(HEARD["antikythera-mechanism"], words("antikythera-mechanism"))
    assert problems and any("thirty" in problem for problem in problems), problems


def test_spelled_numbers_and_split_compounds_are_the_same_words() -> None:
    script = (
        "In 1901, divers found thirty-five gears in seawater near the island, 95 percent of them.".split()
    )
    assert (
        align.heard_problems(
            "In 1901 divers found 35 gears in sea water near the island, 95% of them.", script
        )
        == []
    )
    assert (
        align.heard_problems(
            "In nineteen oh one, divers found 35 gears in seawater near the island, "
            "ninety-five percent of them.",
            script,
        )
        == []
    )


def test_a_skipped_word_is_a_problem_naming_it() -> None:
    script = "The bronze gears were found inside a rock.".split()
    problems = align.heard_problems("The bronze gears were found a rock.", script)
    assert problems and "inside" in " ".join(problems)


def test_an_added_word_is_a_problem_naming_it() -> None:
    script = "The bronze gears were found inside a rock.".split()
    problems = align.heard_problems("The bronze gears were found inside a big rock.", script)
    assert problems and "big" in " ".join(problems)


def test_a_name_heard_as_two_words_is_changed_not_added() -> None:
    script = (
        "Oscar Pfungst watched the horse for weeks and noted every small move the crowd made " * 6
    ).split()
    heard = " ".join(script).replace("Pfungst", "Fun Gust", 1)
    assert align.heard_problems(heard, script) == []


def test_changed_words_fail_only_past_the_share() -> None:
    script = [f"w{chr(97 + i % 26)}{chr(97 + i // 26)}" for i in range(200)]
    allowed = int(constants.HEARD_MAX_CHANGED_SHARE * len(script))

    def heard_with(changed: int) -> str:
        return " ".join(f"x{w}" if i < changed else w for i, w in enumerate(script))

    assert align.heard_problems(heard_with(allowed), script) == []
    assert align.heard_problems(heard_with(allowed + 1), script) != []


def test_an_empty_transcription_fails() -> None:
    assert align.heard_problems("", "A short line.".split()) != []
