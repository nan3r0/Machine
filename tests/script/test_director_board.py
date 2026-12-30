"""Locked tests of the board plan director (task p3i-director; contract in pipeline/script/director.py's
docstring) and of validate.board_problems. Gemini is faked by replacing gemini.generate_json; answers
are built from the antikythera board fixture (tests/fixtures/board), whose painted cast is shipwreck,
rock-lump and bronze-gear, with mechanism-dial and mechanism-frame left without images.
"""

import json
from collections.abc import Callable
from typing import Any, get_args

import pytest

from pipeline import constants as c
from pipeline.schema import BeatVerdict, BoardPlan, BoardSet, FigureAction, FigureFace, FigureOutfit, Script
from pipeline.script import director, gemini, validate
from tests.visuals.board import plans

PAINTED = ["shipwreck", "rock-lump", "bronze-gear"]
UNPAINTED = ("mechanism-dial", "mechanism-frame")
KINDS = ("date", "place", "count", "object", "figure")
SAID = "Greek island of Antikythera"


def planned() -> Script:
    return plans.antikythera()


def plan() -> BoardPlan:
    board = planned().board
    assert board is not None
    return board


def bare() -> Script:
    return planned().model_copy(update={"board": None})


def answer(board: BoardPlan | None = None) -> dict[str, Any]:
    """A plan in the flat answer shape, every thing carrying junk: empty and null fields, and an outfit
    on every thing that is not a figure."""
    board = board or plan()
    beats = []
    for i, beat in enumerate(board.beats):
        things = []
        for thing in beat.things:
            own = thing.model_dump(mode="json")
            junk = {"number": "", "place": None} if own["kind"] != "figure" else {"start": ""}
            things.append({**junk, **({"outfit": "diver"} if own["kind"] != "figure" else {}), **own})
        beats.append({"beat": i, "scenery": beat.scenery, "things": things})
    return {"beats": beats, "tints": [{"id": k, "tint": v} for k, v in board.tints.items()]}


class Fake:
    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def __call__(self, model: str, prompt: str, schema: dict[str, Any], temperature: float | None = None
                 ) -> dict[str, Any]:
        self.calls.append((model, prompt, schema))
        out = self.answers.pop(0)
        if isinstance(out, BaseException):
            raise out
        return out  # type: ignore[no-any-return]


def install(monkeypatch: pytest.MonkeyPatch, *answers: Any) -> Fake:
    fake = Fake(*answers)
    monkeypatch.setattr(gemini, "generate_json", fake)
    return fake


def enums(node: Any) -> dict[str, list[Any]]:
    """Every enum in a JSON schema, by the property name it sits under (last one wins)."""
    found: dict[str, list[Any]] = {}

    def walk(item: Any, name: str) -> None:
        if isinstance(item, dict):
            if "enum" in item:
                found[name] = item["enum"]
            for key, value in item.items():
                walk(value, key if key not in ("properties", "items") else name)
        elif isinstance(item, list):
            for value in item:
                walk(value, name)

    walk(node, "")
    return found


def subject_enum(schema: dict[str, Any]) -> list[str]:
    return enums(schema)["subject"]


def test_acceptance(monkeypatch: pytest.MonkeyPatch) -> None:
    """The fixture's plan, asked with the unpainted ids unusable, comes back as the fixture's plan from
    one call on the director model, and the unusable ids are never offered."""
    fake = install(monkeypatch, answer())
    assert director.direct(bare(), unusable=UNPAINTED) == plan()
    assert len(fake.calls) == 1
    model, prompt, schema = fake.calls[0]
    assert model == c.DIRECTOR_MODEL != c.WRITER_MODEL
    assert sorted(subject_enum(schema)) == sorted(PAINTED)
    assert not any(i in prompt for i in UNPAINTED)


def test_schema_offers_every_closed_list() -> None:
    found = enums(director.schema(PAINTED))
    assert set(found["scenery"]) == set(get_args(BoardSet))
    assert set(found["kind"]) == set(KINDS)
    assert set(found["outfit"]) == set(get_args(FigureOutfit))
    assert set(found["action"]) == set(get_args(FigureAction))
    assert set(found["face"]) == set(get_args(FigureFace))
    assert set(found["tint"]) == set(c.BOARD_PALETTE)
    assert set(found["subject"]) == set(PAINTED) and set(found["id"]) == set(PAINTED)


def test_schema_gives_place_no_enum() -> None:
    assert "place" not in enums(director.schema(PAINTED))
    assert "Greece" not in json.dumps(director.schema(PAINTED))


def test_people_are_never_offered_as_a_subject(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer())
    director.direct(bare())
    assert sorted(subject_enum(fake.calls[0][2])) == sorted([*PAINTED, *UNPAINTED])


def test_prompt_has_beats_lists_places_and_the_loop_line(monkeypatch: pytest.MonkeyPatch) -> None:
    sc = bare()
    fake = install(monkeypatch, answer())
    director.direct(sc)
    prompt = fake.calls[0][1]
    assert all(b.text in prompt for b in validate.beats(sc))
    assert sc.loop_line in prompt
    assert all(i in prompt for i in PAINTED)
    closed = [*get_args(BoardSet), *get_args(FigureOutfit), *get_args(FigureAction), *get_args(FigureFace),
              *c.BOARD_PALETTE]
    assert all(value in prompt for value in closed)
    assert all(name in prompt for name in sorted(validate._place_names())[::25])


def test_parse_keeps_only_each_kinds_fields_and_orders_by_beat() -> None:
    raw = answer()
    raw["beats"].reverse()
    assert director.parse(raw, bare(), UNPAINTED) == plan()


def _missing_beat(raw: dict[str, Any]) -> None:
    raw["beats"].pop(3)


def _unknown_subject(raw: dict[str, Any]) -> None:
    raw["beats"][1]["things"][0]["subject"] = "unicorn"


def _unusable_subject(raw: dict[str, Any]) -> None:
    raw["beats"][1]["things"][0]["subject"] = "mechanism-dial"
    raw["tints"].append({"id": "mechanism-dial", "tint": "brass"})


def _person_subject(raw: dict[str, Any]) -> None:
    raw["beats"][1]["things"][0]["subject"] = "diver"


def _unknown_place(raw: dict[str, Any]) -> None:
    raw["beats"][2]["things"][2] = {"kind": "place", "place": "Atlantis", "said": SAID}


def _unknown_kind(raw: dict[str, Any]) -> None:
    raw["beats"][1]["things"][0]["kind"] = "hero"


def _unknown_scenery(raw: dict[str, Any]) -> None:
    raw["beats"][1]["scenery"] = "volcano"


def _two_dates(raw: dict[str, Any]) -> None:
    raw["beats"][5]["things"] = [{"kind": "date", "start": "two hundred five BC"},
                                 {"kind": "date", "start": "eighty seven BC"}]


def _bad_tint(raw: dict[str, Any]) -> None:
    raw["tints"][0]["tint"] = "neon"


BREAKAGES: dict[str, Callable[[dict[str, Any]], None]] = {
    "missing_beat": _missing_beat, "unknown_subject": _unknown_subject, "unusable": _unusable_subject,
    "person": _person_subject, "unknown_place": _unknown_place, "unknown_kind": _unknown_kind,
    "unknown_scenery": _unknown_scenery, "two_dates": _two_dates, "bad_tint": _bad_tint}


@pytest.mark.parametrize("name", BREAKAGES)
def test_parse_rejects_bad_answers_with_a_reason(name: str) -> None:
    raw = answer()
    BREAKAGES[name](raw)
    with pytest.raises(director.DirectorError) as err:
        director.parse(raw, bare(), UNPAINTED)
    assert err.value.problems and all(p.strip() and len(p) <= c.REASON_MAX_CHARS for p in err.value.problems)


def test_parse_names_every_broken_beat_at_once() -> None:
    raw = answer()
    _unknown_kind(raw)
    raw["beats"][4]["things"][0]["kind"] = "hero"
    with pytest.raises(director.DirectorError) as err:
        director.parse(raw, bare(), UNPAINTED)
    assert any("beat 1" in p for p in err.value.problems)
    assert any("beat 4" in p for p in err.value.problems)


def test_parse_caps_the_problems() -> None:
    raw = answer()
    for beat in raw["beats"]:
        beat["scenery"] = "volcano"
    with pytest.raises(director.DirectorError) as err:
        director.parse(raw, bare(), UNPAINTED)
    assert len(err.value.problems) == c.DIRECTOR_PROBLEMS_MAX < len(raw["beats"])
    assert all(len(p) <= c.REASON_MAX_CHARS for p in err.value.problems)


def _rejected(raw: dict[str, Any]) -> director.DirectorError:
    with pytest.raises(director.DirectorError) as err:
        director.parse(raw, bare(), UNPAINTED)
    return err.value


def test_direct_retries_once_with_every_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = answer()
    _unknown_kind(bad)
    _unknown_scenery(bad)
    bad["beats"][4]["things"][0]["kind"] = "hero"
    problems = _rejected(bad).problems
    fake = install(monkeypatch, bad, answer())
    assert director.direct(bare(), unusable=UNPAINTED) == plan()
    assert len(fake.calls) == c.DIRECTOR_ATTEMPTS == 2
    first, retry = fake.calls[0][1], fake.calls[1][1]
    assert len(problems) >= 2
    assert all(p in retry and p not in first for p in problems)


def test_direct_gives_up_with_the_latest_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    first, latest = answer(), answer()
    _missing_beat(first)
    _bad_tint(latest)
    reason = str(_rejected(latest))
    fake = install(monkeypatch, first, latest, answer())
    with pytest.raises(director.DirectorError) as err:
        director.direct(bare(), unusable=UNPAINTED)
    assert len(fake.calls) == c.DIRECTOR_ATTEMPTS
    assert str(err.value) == reason != str(_rejected(first))


def test_direct_lets_gemini_errors_through_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, gemini.GeminiQuotaError("per day"), answer())
    with pytest.raises(gemini.GeminiQuotaError):
        director.direct(bare())
    assert len(fake.calls) == 1


def _redone() -> dict[str, Any]:
    new = answer()
    new["beats"][7]["things"] = [{"kind": "object", "subject": "shipwreck"}]
    return new


def test_redo_sends_the_plan_and_the_failed_reasons_once(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, _redone())
    verdicts = [BeatVerdict(beat=7, passed=False, reason="the rock is cut off at the top"),
                BeatVerdict(beat=2, passed=True, reason="the globe shows greece well")]
    new = director.redo(planned(), verdicts, unusable=UNPAINTED)
    assert new.beats[7].things[0].model_dump()["subject"] == "shipwreck"
    model, prompt, schema = fake.calls[0]
    assert len(fake.calls) == 1 and model == c.DIRECTOR_MODEL
    assert "the rock is cut off at the top" in prompt and "the globe shows greece well" not in prompt
    assert json.dumps(plan().model_dump(mode="json")) in prompt
    assert sorted(subject_enum(schema)) == sorted(PAINTED)


def test_redo_has_no_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = answer()
    _missing_beat(bad)
    fake = install(monkeypatch, bad, answer())
    with pytest.raises(director.DirectorError):
        director.redo(planned(), [BeatVerdict(beat=0, passed=False, reason="no gears")], unusable=UNPAINTED)
    assert len(fake.calls) == 1


def test_redo_needs_a_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer())
    with pytest.raises(director.DirectorError):
        director.redo(bare(), [BeatVerdict(beat=0, passed=False, reason="no gears")])
    assert not fake.calls


# validate.board_problems


def _with(script: Script, change: Callable[[dict[str, Any]], None]) -> Script:
    data = script.model_dump(mode="json")
    change(data)
    return Script.model_validate_json(json.dumps(data))


def _things(beat: int, *things: dict[str, Any]) -> Callable[[dict[str, Any]], None]:
    def change(d: dict[str, Any]) -> None:
        d["board"]["beats"][beat]["things"] = list(things)
    return change


def _fifty(subject: bool) -> Callable[[dict[str, Any]], None]:
    def change(d: dict[str, Any]) -> None:
        d["scenes"][0]["narration"] = "Fifty old coins lay off Greece."
        d["cast"] = [{"id": "coin", "prompt": "a gold coin", "kind": "object"}]
        d["board"]["beats"][1]["things"][0] = {"kind": "count", "number": "Fifty",
                                               **({"subject": "coin"} if subject else {})}
        d["board"]["tints"] = {"coin": "bronze"} if subject else {}
    return change


def _drop_beat(d: dict[str, Any]) -> None:
    d["board"]["beats"].pop()


def _tint(tints: dict[str, str]) -> Callable[[dict[str, Any]], None]:
    def change(d: dict[str, Any]) -> None:
        d["board"]["tints"] = tints
    return change


def test_the_fixture_plans_have_no_problems() -> None:
    assert validate.board_problems(plans.antikythera()) == []
    assert validate.board_problems(plans.tiny()) == []
    assert validate.board_problems(bare()) == []


def test_a_lettered_count_over_the_copies_limit_has_no_problems() -> None:
    assert validate.board_problems(_with(plans.tiny(), _fifty(subject=False))) == []


def test_a_place_name_longer_than_shot_text_has_no_problems() -> None:
    place = "Newfoundland and Labrador"
    assert len(place) > c.SHOT_TEXT_MAX_CHARS
    change = _tiny_change("scene", f"Twelve old coins lay off {place}.", 1,
                          {"kind": "count", "number": "Twelve"}, {"kind": "place", "place": place})
    assert validate.board_problems(_with(plans.tiny(), change)) == []


GEAR = {"kind": "object", "subject": "bronze-gear"}
BEAT_BREAKAGES: dict[str, tuple[int, Callable[[dict[str, Any]], None]]] = {
    "too_many_things": (1, _things(1, GEAR, GEAR, GEAR, {"kind": "object", "subject": "rock-lump"})),
    "two_dates": (5, _things(5, {"kind": "date", "start": "two hundred five BC"},
                             {"kind": "date", "start": "eighty seven BC"})),
    "date_not_spoken": (6, _things(6, {"kind": "date", "start": "1952"},
                                   {"kind": "figure", "outfit": "plain", "action": "look"})),
    "year_not_shown": (6, _things(6, {"kind": "figure", "outfit": "plain", "action": "look"})),
    "place_not_known": (2, _things(2, {"kind": "date", "start": "1901"},
                                   {"kind": "place", "place": "Atlantis", "said": SAID})),
    "place_not_said": (2, _things(2, {"kind": "date", "start": "1901"},
                                  {"kind": "place", "place": "Greece", "said": "coast of Crete"})),
    "count_not_spoken": (9, _things(9, {"kind": "count", "number": "thirty one", "subject": "bronze-gear"})),
    "figure_not_shown": (9, _things(9, GEAR)),
    "diver_above_water": (2, lambda d: d["board"]["beats"][2].update(scenery="sea")),
    "swim_in_a_room": (6, _things(6, {"kind": "date", "start": "1951"},
                                  {"kind": "figure", "outfit": "plain", "action": "swim"})),
}


@pytest.mark.parametrize("name", BEAT_BREAKAGES)
def test_board_problems_name_the_broken_beat(name: str) -> None:
    beat, change = BEAT_BREAKAGES[name]
    found = validate.board_problems(_with(planned(), change))
    assert found and all(f"beat {beat}" in p for p in found), found


GREECE = {"kind": "place", "place": "Greece"}


def _tiny_change(where: str, text: str, beat: int, *things: dict[str, Any]
                 ) -> Callable[[dict[str, Any]], None]:
    """Tiny with the hook (`where` "hook") or the scene narration replaced and one beat's things."""
    def change(d: dict[str, Any]) -> None:
        if where == "hook":
            d["hook"] = text
        else:
            d["scenes"][0]["narration"] = text
        d["board"]["beats"][beat]["things"] = list(things)
    return change


COINS = "Twelve old coins lay off Greece."
TINY_BREAKAGES: dict[str, tuple[int, Callable[[dict[str, Any]], None]]] = {
    "count_under_two": (1, _tiny_change("scene", "One old coin lay off Greece.", 1,
                                        {"kind": "count", "number": "One"}, GREECE)),
    "count_text": (1, _tiny_change("scene", COINS, 1, {"kind": "count", "number": "Twelve{}"}, GREECE)),
    "said_text": (1, _tiny_change("scene", COINS, 1, {"kind": "count", "number": "Twelve"},
                                  {**GREECE, "said": "Greece{}"})),
    "duration": (0, _tiny_change("hook", "For 1901 years a diver looked down.", 0,
                                 {"kind": "date", "start": "1901"})),
}


@pytest.mark.parametrize("name", TINY_BREAKAGES)
def test_board_problems_apply_the_number_and_text_rules(name: str) -> None:
    beat, change = TINY_BREAKAGES[name]
    found = validate.board_problems(_with(plans.tiny(), change))
    assert found and all(f"beat {beat}" in p for p in found), found


def test_problems_include_board_problems() -> None:
    broken = _with(planned(), BEAT_BREAKAGES["two_dates"][1])
    found = validate.board_problems(broken)
    assert found and set(found) <= set(validate.problems(broken))


def test_a_count_with_copies_over_the_limit_is_refused() -> None:
    found = validate.board_problems(_with(plans.tiny(), _fifty(subject=True)))
    assert found and all("beat 1" in p for p in found), found


def test_a_plan_of_the_wrong_length_is_refused() -> None:
    assert validate.board_problems(_with(planned(), _drop_beat))


def test_a_tint_must_be_a_palette_name() -> None:
    tints = {"bronze-gear": "neon", "rock-lump": "crust", "shipwreck": "wood"}
    found = validate.board_problems(_with(planned(), _tint(tints)))
    assert found and all("bronze-gear" in p for p in found), found
