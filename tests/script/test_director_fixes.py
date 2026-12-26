"""Locked tests of task p3h-director-fix: the owner's findings on the first preview and the first real
director run (51982977914): hook beats, counts, dates, the director's request and feedback, the critic.
"""

import json
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import BeatVerdict, Script
from pipeline.script import director, validate
from pipeline.visuals import critic
from tests.script.test_beats import edited
from tests.script.test_director import answer, bare, install
from tests.visuals.shots.kit import script
from tests.visuals.test_critic import BEATS, JPEG, row
from tests.visuals.test_critic import install as install_critic

SUBJECTS = ("subject", "shell", "inner", "left", "right", "cause", "effect")


# beats


def beats_of(hook: str, narration: str = "Silence rules the dry valleys of East Antarctica.") -> list[str]:
    scene = script().model_dump(mode="json")["scenes"][0] | {"narration": narration}
    return [b.text for b in validate.beats(edited({"hook": hook, "scenes": [scene], "shots": None}))]


def test_acceptance() -> None:
    """The preview's hook: the gears and the rock are two pictures."""
    assert beats_of("Thirty-five bronze gears. Inside a lump of rock.")[:2] == [
        "Thirty-five bronze gears.", "Inside a lump of rock."]


@pytest.mark.parametrize("hook", ["Look up. Who made this?", "NASA photographed a face on Mars. Twice.",
                                  "It hums! Every night. Why?"])
def test_a_hook_sentence_is_never_joined_to_anything(hook: str) -> None:
    rest = "Silence rules the dry valleys of East Antarctica."
    sentences = [s for s, _ in validate.sentence_pauses(hook, 0.0, 0.0)]
    assert beats_of(hook) == [*sentences, rest]
    assert beats_of(hook, "It ended.") == [*sentences, "It ended."], "a short tail leaves the hook alone"


def test_an_ellipsis_does_not_end_a_hook_sentence() -> None:
    assert beats_of("It was a lump... of rock. Or not.")[:2] == ["It was a lump... of rock.", "Or not."]


def test_scene_sentences_still_join_and_ranges_stay_contiguous() -> None:
    sc = edited({"hook": "Look up. Who made this?", "shots": None})
    bs, words = validate.beats(sc), sc.narration_words()
    assert "Nothing should flow here. Yet something does." in [b.text for b in bs]
    assert bs[0].lo == 0 and bs[-1].hi == len(words) - len(sc.loop_line.split())
    assert all(a.hi == b.lo for a, b in zip(bs, bs[1:], strict=False))
    assert all(" ".join(words[b.lo : b.hi]) == b.text for b in bs)


# shot_problems


def problems(shot: dict[str, Any], beat: str) -> list[str]:
    """The problems of `shot` alone on a beat of this text (beat 1, after the hook)."""
    data = script().model_dump(mode="json")
    data["scenes"] = [data["scenes"][0] | {"narration": beat}]
    data["shots"]["beats"] = [data["shots"]["beats"][0], shot]
    return validate.shot_problems(Script.model_validate_json(json.dumps(data)))


def many(count: int, number: str = "") -> dict[str, Any]:
    return {"kind": "many", "subject": "red-algae", "count": count, "number": number}


GEARS = "Inside were thirty-five or thirty five bronze gears, not three, or 35 or 60."


@pytest.mark.parametrize(("count", "number"), [
    (35, "thirty-five"), (35, "Thirty five"), (35, "35"), (3, "three"), (35, ""),
])
def test_a_count_that_is_its_number_passes(count: int, number: str) -> None:
    assert problems(many(count, number), GEARS) == []


@pytest.mark.parametrize("count", [2, 12, c.SHOT_MANY_MAX])
@pytest.mark.parametrize("beat", ["The sea was full of red algae that year.",
                                  "In 1901 divers found red algae all over it."])
def test_any_drawable_count_passes_when_the_beat_gives_no_figure(beat: str, count: int) -> None:
    assert problems(many(count), beat) == []


@pytest.mark.parametrize(("count", "number"), [
    (12, ""),  # the rejected preview: 12 copies on "thirty-five", now without the number
    (30, "thirty"),  # only part of the beat's number
    (12, "thirty-five"), (36, "35"), (4, "three"), (60, "60"), (c.SHOT_MANY_MAX + 1, ""), (5, "thirty five"),
    (35, "thirty five bronze"),
])
def test_a_count_that_is_not_its_number_or_is_too_big_is_a_problem(count: int, number: str) -> None:
    found = problems(many(count, number), GEARS)
    assert found and "beat 1" in found[0]


def dates(start: str, end: str = "") -> dict[str, Any]:
    return {"kind": "timeline", "start": start, "end": end}


DATED = "Scientists dated its creation between two hundred five and eighty seven BC."


@pytest.mark.parametrize(("beat", "start", "end"), [
    (DATED, "two hundred five", "eighty seven BC"),
    (DATED, "205 BC", "87 BC"),
    ("The ship had rested on the seabed since sixty BC.", "sixty BC", ""),
    ("In 2021, researchers built the whole thing again.", "2021", ""),
    ("In July 1976 the probe took a picture of it.", "July 1976", ""),
    ("In 1901, 35 divers went down to the wreck.", "1901", ""),
    ("The records run from 1998 to 2015 without a gap.", "1998", "2015"),
])
def test_stated_years_pass(beat: str, start: str, end: str) -> None:
    assert problems(dates(start, end), beat) == []


@pytest.mark.parametrize(("beat", "start", "end"), [
    ("It lay there for a very long time ago.", "long time ago", ""),
    ("The ship had rested on the seabed since sixty BC.", "sixty", ""),  # would show 60, not 60 BC
    ("The ship was lost in the year sixty, they said.", "sixty BC", ""),
    (DATED, "eighty seven BC", "two hundred five BC"),
    (DATED, "two hundred five", ""),
    (DATED, "two hundred five", "eighty BC"),
    ("Then in nineteen fifty-two an architect read it.", "nineteen fifty", ""),
    ("It fooled crowds for eighty-four continuous years.", "eighty-four", ""),
    (DATED, "two hundred six", "eighty seven BC"),
    ("It was lost for two thousand years under the sea.", "two thousand", ""),
    ("It was lost for two thousand years under the sea.", "two thousand years", ""),
])
def test_dates_the_ruler_cannot_state_truly_are_problems(beat: str, start: str, end: str) -> None:
    found = problems(dates(start, end), beat)
    assert found and "beat 1" in found[0]


# the director's request


def shot_fields(schema: dict[str, Any]) -> dict[str, Any]:
    fields: dict[str, Any] = schema["properties"]["shots"]["items"]["properties"]
    return fields


def test_the_request_only_allows_cast_ids_and_drawable_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer(), answer())
    director.direct(bare())
    director.redo(script(), [BeatVerdict(beat=0, passed=False, reason="no subject")])
    ids = [m.id for m in bare().cast]
    for _, _, schema in fake.calls:
        fields = shot_fields(schema)
        assert all(fields[name]["enum"] == ids for name in SUBJECTS)
        assert schema["properties"]["tints"]["items"]["properties"]["id"]["enum"] == ids
        assert (fields["count"]["minimum"], fields["count"]["maximum"]) == (2, c.SHOT_MANY_MAX)
        assert "enum" not in fields["place"], "491 names are too many for a response schema"


def test_the_prompt_lists_the_known_places_and_the_rules() -> None:
    prompt = director.build_prompt(bare(), validate.beats(bare())).lower()
    for place in ("greece", "antarctica", "texas", "indian ocean", "united states of america"):
        assert place in prompt, place
    assert "cydonia" not in prompt
    for word in ("ruler", "bc", str(c.SHOT_MANY_MAX)):
        assert word in prompt, word
    assert "calendar" not in prompt


def test_a_timeline_subject_reaches_the_plan_and_must_be_in_the_cast() -> None:
    raw = answer()
    raw["shots"][4] |= {"subject": "red-algae"}
    assert getattr(director.parse(raw, bare()).beats[4], "subject") == "red-algae"  # noqa: B009
    raw["shots"][4] |= {"subject": "unicorn"}
    with pytest.raises(director.DirectorError, match="unicorn"):
        director.parse(raw, bare())
    untinted = answer()
    untinted["shots"] = [s | {"subject": "red-algae"} if s["beat"] == 4 else s for s in untinted["shots"]]
    untinted["shots"][11] = {"beat": 11, "kind": "act", "outfit": "doctor", "stage": "lab", "pose": "sit",
                             "expression": "calm"}
    untinted["tints"] = [t for t in untinted["tints"] if t["id"] != "red-algae"]
    with pytest.raises(director.DirectorError, match="no tint"):
        director.parse(untinted, bare())


# the director's feedback


def broken(*edits: tuple[int, dict[str, Any]]) -> dict[str, Any]:
    raw = answer()
    for i, fields in edits:
        raw["shots"][i] |= fields
    return raw


@pytest.mark.parametrize("bad", [
    broken((2, {"count": 1}), (8, {"focus": "edge"})),  # shots that do not build
    broken((1, {"place": "Cydonia"}), (4, {"start": "long ago"})),  # shots that fail validate
])
def test_the_retry_names_every_bad_beat(bad: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, bad, answer())
    assert director.direct(bare()) == script().shots
    first, retry = (prompt for _, prompt, _ in fake.calls)
    extra = retry.removeprefix(first)
    beats = [2, 8] if bad["shots"][2]["count"] == 1 else [1, 4]
    assert all(f"beat {i}" in extra for i in beats), extra


def test_the_feedback_is_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = broken(*((i, {"kind": "spin" * 500}) for i in range(12)))
    fake = install(monkeypatch, bad, answer())
    director.direct(bare())
    extra = fake.calls[1][1].removeprefix(fake.calls[0][1])
    assert extra.count("beat ") <= c.DIRECTOR_PROBLEMS_MAX + 1
    assert len(extra) <= (c.DIRECTOR_PROBLEMS_MAX + 1) * (c.REASON_MAX_CHARS + 10)


def test_a_later_retry_and_the_flag_carry_the_latest_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(c, "DIRECTOR_ATTEMPTS", 3)
    old, new = broken((1, {"place": "Cydonia"})), broken((1, {"place": "Atlantis"}))
    fake = install(monkeypatch, old, new, new)
    with pytest.raises(director.DirectorError, match="Atlantis") as err:
        director.direct(bare())
    assert len(str(err.value)) <= c.REASON_MAX_CHARS
    assert "Cydonia" in fake.calls[1][1]
    assert "Atlantis" in fake.calls[2][1] and "Cydonia" not in fake.calls[2][1]


# the critic


def test_a_frame_that_contradicts_its_beat_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    install_critic(monkeypatch, {"verdicts": [row(0), row(1) | {"contradicts": True}, row(2)]})
    assert [v.passed for v in critic.judge(BEATS, [JPEG] * 3)] == [True, False, True]


@pytest.mark.parametrize("answered", [{}, {"contradicts": "no"}])
def test_the_critic_must_answer_whether_the_frame_contradicts(answered: dict[str, Any],
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    last = {k: v for k, v in row(2).items() if k != "contradicts"} | answered
    install_critic(monkeypatch, {"verdicts": [row(0), row(1), last]})
    with pytest.raises(critic.CriticError):
        critic.judge(BEATS, [JPEG] * 3)


def test_the_critic_is_asked_about_numbers_dates_and_named_things() -> None:
    assert "contradicts" in critic.SCHEMA["properties"]["verdicts"]["items"]["required"]
    text = critic.build_input(BEATS, [JPEG] * 3)[0]["text"].lower()
    for word in ("contradicts", "number", "date", "object"):
        assert word in text, word
