"""Locked tests of pipeline/script/director.py (task p3h-director). Gemini is faked by replacing
gemini.generate_json; answers are built from the fixture's own plan (tests/fixtures/shots).
"""

import json
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import BeatVerdict, Script
from pipeline.script import director, gemini, validate
from tests.visuals.shots.kit import script

KINDS = ("hero", "locate", "timeline", "many", "xray", "crack", "versus", "cause", "travel", "detail", "act")


def answer(sc: Script | None = None) -> dict[str, Any]:
    """The fixture plan in the flat answer shape, with junk fields of other kinds on every shot."""
    sc = sc or script()
    assert sc.shots is not None
    shots = []
    for i, shot in enumerate(sc.shots.beats):
        shots.append({"focus": "", "place": None, "count": 0, "beat": i, **shot.model_dump(mode="json")})
    return {"setting": sc.shots.setting, "tints": [{"id": k, "tint": v} for k, v in sc.shots.tints.items()],
            "shots": shots}


def bare() -> Script:
    return script().model_copy(update={"shots": None})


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


def test_schema_offers_every_kind_and_closed_list() -> None:
    text = json.dumps(director.schema())
    assert all(f'"{k}"' in text for k in KINDS)
    for value in ("question", "detective", "street", "sit", "shock", "ice", "wood", "centre", "struck"):
        assert f'"{value}"' in text, value


def test_prompt_has_beats_cast_rules_setting_tints_and_the_loop_line() -> None:
    sc = bare()
    bs = validate.beats(sc)
    prompt = director.build_prompt(sc, bs)
    assert all(b.text in prompt for b in bs)
    assert all(m.id in prompt for m in sc.cast)
    assert sc.loop_line in prompt
    for word in ("sea", "space", "land", "gold", "rock", "red", "wood", "twice in a row"):
        assert word in prompt, word
    assert "beat 0" in prompt.lower()


def test_parse_keeps_only_each_kinds_fields_and_orders_by_beat() -> None:
    raw = answer()
    raw["shots"].reverse()
    plan = director.parse(raw, bare())
    assert plan == script().shots


@pytest.mark.parametrize("breakage", ["missing_beat", "bad_cast", "repeat", "bad_place", "bad_kind"])
def test_parse_rejects_bad_answers_with_a_reason(breakage: str) -> None:
    raw = answer()
    shots = raw["shots"]
    if breakage == "missing_beat":
        shots.pop(3)
    elif breakage == "bad_cast":
        shots[0]["subject"] = "unicorn"
    elif breakage == "repeat":
        shots[2] = {"beat": 2, "kind": "locate", "place": "Antarctica"}
    elif breakage == "bad_place":
        shots[1]["place"] = "Atlantis"
    else:
        shots[0]["kind"] = "spin"
    with pytest.raises(director.DirectorError) as err:
        director.parse(raw, bare())
    assert str(err.value).strip() and len(str(err.value)) <= c.REASON_MAX_CHARS


def test_direct_returns_the_first_good_plan_on_the_director_model(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, answer())
    assert director.direct(bare()) == script().shots
    assert len(fake.calls) == 1 and fake.calls[0][0] == c.DIRECTOR_MODEL != c.WRITER_MODEL


def test_direct_retries_once_with_the_first_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = answer()
    bad["shots"][0]["subject"] = "unicorn"
    fake = install(monkeypatch, bad, answer())
    assert director.direct(bare()) == script().shots
    assert len(fake.calls) == c.DIRECTOR_ATTEMPTS == 2
    assert "unicorn" in fake.calls[1][1] and "unicorn" not in fake.calls[0][1]


def test_direct_gives_up_after_the_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = answer()
    bad["shots"].pop()
    fake = install(monkeypatch, bad, bad, answer())
    with pytest.raises(director.DirectorError):
        director.direct(bare())
    assert len(fake.calls) == c.DIRECTOR_ATTEMPTS


def test_direct_lets_gemini_errors_through_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, gemini.GeminiQuotaError("per day"), answer())
    with pytest.raises(gemini.GeminiQuotaError):
        director.direct(bare())
    assert len(fake.calls) == 1


def test_redo_sends_the_plan_and_the_failed_reasons_once(monkeypatch: pytest.MonkeyPatch) -> None:
    new = answer()
    new["shots"][8] = {"beat": 8, "kind": "hero", "subject": "subglacial-pocket", "mark": "none"}
    fake = install(monkeypatch, new)
    verdicts = [BeatVerdict(beat=8, passed=False, reason="the pocket is cut off at the top"),
                BeatVerdict(beat=2, passed=True, reason="fine")]
    plan = director.redo(script(), verdicts)
    assert plan.beats[8].kind == "hero"
    prompt = fake.calls[0][1]
    assert "the pocket is cut off at the top" in prompt and "detail" in prompt
    assert len(fake.calls) == 1


def test_redo_has_no_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = answer()
    bad["shots"].pop()
    fake = install(monkeypatch, bad, answer())
    with pytest.raises(director.DirectorError):
        director.redo(script(), [BeatVerdict(beat=0, passed=False, reason="no subject")])
    assert len(fake.calls) == 1
