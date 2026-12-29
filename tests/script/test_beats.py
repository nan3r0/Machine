"""Locked tests of validate.beats and validate.shot_problems (task p3h-director). The fixture is
tests/fixtures/shots/blood-falls.json; its 12 beats are worked out by hand from the rule (BEAT_MIN_S
2.0 at TOON_DRY_WORD_S 0.42 means 5 words make a beat).
"""

import json
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.script import validate
from tests.script.scripts import problems_besides_pending_length
from tests.visuals.shots.kit import script

BEATS = [
    "A glacier in Antarctica is bleeding.",
    "In the arid Taylor Valley, silence rules the dry valleys of East Antarctica.",
    "Nothing should flow here. Yet something does.",
    "A stark red plume creeps down the tongue of Taylor Glacier, staining the frozen crust of West Lake "
    "Bonney.",
    "In nineteen eleven, explorers stumbled upon this scarlet cascade.",
    "At first, they blamed red algae.",
    "They were wrong. What could survive under miles of crushing ice to turn water red?",
    "The secret lay locked beneath.",
    "Trapped deep under the glacier rests ancient seawater, isolated for millennia into a dense, salty "
    "brine.",
    "Rich in dissolved iron, this buried brine slowly forces its way upward through fissures in the ice.",
    "The moment the clear liquid touches open air, oxygen triggers a sudden reaction.",
    "The iron rusts on contact, painting the glacier in crimson iron oxides.",
]


def edited(update: dict[str, Any], shots: list[tuple[int, dict[str, Any]]] | None = None) -> Script:
    data = script().model_dump(mode="json")
    data.update(update)
    for i, shot in shots or []:
        data["shots"]["beats"][i] = shot
    return Script.model_validate_json(json.dumps(data))


def test_beats_of_the_fixture() -> None:
    assert [b.text for b in validate.beats(script())] == BEATS


def test_ranges_are_contiguous_word_spans_that_stop_at_the_loop_line() -> None:
    sc = script()
    words = sc.narration_words()
    bs = validate.beats(sc)
    assert bs[0].lo == 0
    assert all(a.hi == b.lo for a, b in zip(bs, bs[1:], strict=False))
    assert bs[-1].hi == len(words) - len(sc.loop_line.split())
    assert all(" ".join(words[b.lo : b.hi]) == b.text for b in bs)


def test_every_beat_but_a_lone_one_reaches_the_minimum() -> None:
    for b in validate.beats(script()):
        assert (b.hi - b.lo) * c.TOON_DRY_WORD_S >= c.BEAT_MIN_S, b.text


def test_a_short_tail_joins_the_beat_before() -> None:
    scene = script().model_dump(mode="json")["scenes"][0]
    scene["narration"] = "Silence rules the dry valleys of East Antarctica. Nothing flows."
    sc = edited({"scenes": [scene], "shots": None})
    assert [b.text for b in validate.beats(sc)] == [
        "A glacier in Antarctica is bleeding.",
        "Silence rules the dry valleys of East Antarctica. Nothing flows.",
    ]


def test_an_ellipsis_splits_like_the_voice_and_the_short_part_joins() -> None:
    """sentence_pauses ends a sentence at "...", so "It was a reconstruction..." (4 words) is short
    and joins the rest; the beats keep the voice's split rule rather than a rule of their own."""
    hook = "It was a reconstruction... of something far older than anyone thought."
    assert validate.beats(edited({"hook": hook, "shots": None}))[0].text == hook


def test_the_fixture_plan_has_no_problems() -> None:
    assert validate.shot_problems(script()) == []


def test_no_shots_no_problems() -> None:
    assert validate.shot_problems(edited({"shots": None})) == []


def test_a_plan_with_the_wrong_beat_count_is_a_problem() -> None:
    data = script().model_dump(mode="json")
    data["shots"]["beats"].append({"kind": "detail", "subject": "red-algae", "focus": "centre"})
    problems = validate.shot_problems(Script.model_validate_json(json.dumps(data)))
    assert problems and "13" in problems[0] and "12" in problems[0]


@pytest.mark.parametrize("start", ["1911", "nineteen eleven"])
def test_a_year_spoken_in_its_beat_passes_in_digits_or_words(start: str) -> None:
    assert validate.shot_problems(edited({}, [(4, {"kind": "timeline", "start": start})])) == []


def test_a_number_not_in_its_beat_is_a_problem() -> None:
    problems = validate.shot_problems(edited({}, [(4, {"kind": "timeline", "start": "1912"})]))
    assert problems and "beat 4" in problems[0]
    problems = validate.shot_problems(edited({}, [(2, {"kind": "many", "subject": "glacier-valley",
                                                       "count": 3, "number": "35"})]))
    assert problems and "beat 2" in problems[0]


def test_part_of_a_number_word_does_not_count() -> None:
    sc = edited({}, [(4, {"kind": "timeline", "start": "nine"})])
    assert validate.shot_problems(sc), "'nine' must not match inside 'nineteen'"


def test_an_unknown_place_is_a_problem() -> None:
    problems = validate.shot_problems(edited({}, [(1, {"kind": "locate", "place": "Atlantis"})]))
    assert problems and "beat 1" in problems[0]


@pytest.mark.parametrize("text", ["{\\an8}1911", "19\u200b11", "x" * (c.SHOT_TEXT_MAX_CHARS + 1)])
def test_unsafe_or_long_shot_text_is_a_problem(text: str) -> None:
    assert validate.shot_problems(edited({}, [(4, {"kind": "timeline", "start": text})]))


@pytest.mark.parametrize(("i", "shot"), [
    (7, {"kind": "xray", "shell": "glacier-tongue", "inner": "glacier-tongue"}),
    (6, {"kind": "crack", "subject": "glacier-tongue", "inner": "glacier-tongue"}),
    (11, {"kind": "versus", "left": "red-algae", "right": "red-algae", "struck": "left"}),
])
def test_a_shot_naming_one_subject_twice_is_a_problem(i: int, shot: dict[str, Any]) -> None:
    assert validate.shot_problems(edited({}, [(i, shot)]))


def test_old_toon_specs_are_ignored() -> None:
    """The fixture's scenes still hold pre-T8 toon data; no rule reads visual.data since
    p3i-scene-contracts, so the fixture validates clean with or without shots."""
    assert problems_besides_pending_length(edited({"shots": None})) == []
    assert problems_besides_pending_length(script()) == []


def test_problems_include_shot_problems() -> None:
    sc = edited({}, [(1, {"kind": "locate", "place": "Atlantis"})])
    assert any("Atlantis" in p or "beat 1" in p for p in validate.problems(sc))
