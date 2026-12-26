"""Locked tests of task p3h-director-counts: two beats in a row that each state a number are both drawn as
that many copies, and the director is told so.
"""

import json
import re
from typing import Any

import pytest

from pipeline.schema import Script
from pipeline.script import director, validate
from tests.visuals.shots.kit import script


def gears() -> Script:
    """The two beats of antikythera-mechanism that state one count after the other."""
    data = script().model_dump(mode="json")
    first = data["scenes"][0]
    second = "The full machine held thirty five intricately interlocking wheels."
    data["hook"] = "Inside a lump of rock."
    data["scenes"] = [first | {"narration": "Thirty surviving bronze gears appeared."},
                      first | {"narration": second}]
    data["shots"] = None
    return Script.model_validate_json(json.dumps(data))


def answer(second: dict[str, Any]) -> dict[str, Any]:
    many = {"kind": "many", "subject": "red-algae"}
    return {"setting": "sea", "tints": [{"id": "red-algae", "tint": "red"}], "shots": [
        {"beat": 0, "kind": "hero", "subject": "red-algae", "mark": "none"},
        {"beat": 1, **many, "count": 30, "number": "Thirty"},
        {"beat": 2, **many, **second},
    ]}


def test_two_stated_counts_in_a_row_are_a_plan() -> None:
    plan = director.parse(answer({"count": 35, "number": "thirty five"}), gears())
    assert [(b.kind, getattr(b, "count", None)) for b in plan.beats] == [
        ("hero", None), ("many", 30), ("many", 35)]


def test_the_second_count_must_still_be_its_own_beats_number() -> None:
    for count, number in ((30, ""), (31, ""), (30, "Thirty"), (31, "Thirty")):
        with pytest.raises(director.DirectorError):
            director.parse(answer({"count": count, "number": number}), gears())


def test_acceptance() -> None:
    """The rule in the request matches the one in the check: no kind twice in a row, except many shots
    with different counts."""
    sc = gears()
    prompt = director.build_prompt(sc, validate.beats(sc))
    rule = re.search(r"[^.]*twice in a row[^.]*\.", prompt)
    assert rule and "except" in rule[0] and "many" in rule[0] and "different count" in rule[0]
