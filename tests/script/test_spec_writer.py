"""T8 rules in the writer and in write_spec (task p3g-spec-writer; plan in
.harness/handoffs/p3g-writer-retry-plan.md, "T8 decision folded in"). The validate side is
tests/script/test_spec_rules.py. New scripts carry no spec from Phase 3h on (p3h-writer-slim), so
the spec rules are tested on `write_spec`, which the respec dispatch uses until p3h-retire.

Contract:
- Schema: cast items have properties exactly `id`, `prompt` and `kind`, `kind` an enum of
  TOON_CAST_KINDS, all required (write_script and write_spec).
- Cast rules, in both prompts: every cast member gets a kind, "object" or "character" (a person or an
  animal); a cast prompt is one isolated object on a plain ground, never a landscape or a green
  subject, and names the visible feature the line needs.
- Spec rules, in write_spec's prompt: the accent is only ever an object; beats follow the order the
  scene says them; pull_out and follow only on a subject that moves; no year as a counter (dates go to
  the calendar); a counter label uses only words the scene says.
  Prompt checks read the rules, not exact phrasing.
- Cast cleaning, in both calls: a cast member with no valid kind goes.
- Spec cleaning in write_spec, never another call (the rules of test_spec_rules.py, so the result
  passes validate): the members and beats of a dropped cast member go; a character's
  `accent` becomes false; a beat whose cue is not at or after the previous kept beat's word goes
  (the beats are walked in order, as validate matches them); a pull_out or follow beat whose motion
  is "still" goes; a year counter, a label with a word the scene does not say, or a label that
  equals the headline turns the counter off (counter_kind "none"); a theory beat in a scene with no
  theory word and no question gets frame "fact". Everything else is kept as the writer gave it.
- Respec candidates do not change: p3g-spec-rules strips the toon scripts in queue/approved/ back to
  no cast (every queue file must pass validate, R12.3), so respec picks them up as it is.
"""

from typing import Any

import pytest

from pipeline import constants as c
from pipeline.script import generate
from tests.script.test_generate import install
from tests.script.test_generate_toon import (
    PAINTED,
    ask_writer,
    fill,
    got,
    parsed,
    rules,
    scene_item,
    sentences,
    source_for,
    spec_answer,
    spec_rules,
    specs,
    toon_answer,
    without,
    write,
)
from tests.script.test_validate_toon import SAMPLE, raw


def expected_with(index: int, **update: Any) -> list[dict[str, Any]]:
    """The fixture's specs with scene `index`'s spec updated."""
    found = specs(raw())
    found[index] = {**found[index], **update}
    return found


def counter_off(index: int) -> list[dict[str, Any]]:
    return expected_with(index, counter_kind="none", counter_value="", counter_label="", counter_cue="")


def test_acceptance(monkeypatch: pytest.MonkeyPatch) -> None:
    test_schema_asks_for_a_kind(monkeypatch)
    test_prompt_carries_the_t8_cast_rules(monkeypatch)
    test_write_spec_prompt_carries_the_t8_rules(monkeypatch)
    test_a_cast_member_without_a_kind_goes_with_its_members_and_beats(monkeypatch, None)
    test_a_character_is_never_the_accent(monkeypatch)
    test_beats_out_of_spoken_order_are_dropped(monkeypatch)
    test_a_year_counter_is_turned_off(monkeypatch)


# --- schema and prompt ----------------------------------------------------------------------------

def test_schema_asks_for_a_kind(monkeypatch: pytest.MonkeyPatch) -> None:
    schema = ask_writer(monkeypatch, toon_answer())[1].calls[0][2]
    fake = install(monkeypatch, spec_answer(SAMPLE))
    generate.write_spec(parsed(PAINTED[SAMPLE]), source_for(raw()))
    for item in (schema["properties"]["cast"]["items"], fake.calls[0][2]["properties"]["cast"]["items"]):
        assert set(item["properties"]) == {"id", "prompt", "kind"}
        assert set(item["required"]) == {"id", "prompt", "kind"}
        assert item["properties"]["kind"] == {"type": "string", "enum": list(c.TOON_CAST_KINDS)}
    assert "kind" not in scene_item(schema)["properties"]


def check_cast_rules(text: str) -> None:
    assert any("object" in s and "character" in s and "kind" in s for s in sentences(text)), "a kind each"
    for word in ("isolated", "plain", "landscape", "green", "feature"):
        assert word in text.lower(), word


def test_prompt_carries_the_t8_cast_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch)
    check_cast_rules(text)
    assert "rejected" not in text.lower(), "test_writer_retry: no prompt rule says rejected"


def test_write_spec_prompt_carries_the_t8_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    text = spec_rules(monkeypatch)
    check_cast_rules(text)
    lines = sentences(text)
    assert any("accent" in s and "object" in s for s in lines), "the accent is an object"
    assert any("beat" in s and "order" in s for s in lines), "beats in spoken order"
    assert any("pull_out" in s and "follow" in s and "mov" in s for s in lines), "camera on a moving subject"
    assert any("year" in s and "counter" in s for s in lines), "no year counter"
    assert any("label" in s and ("says" in s or "narrat" in s or "spoken" in s) for s in lines), "label words"


# --- cleaning in code: the cast in both calls, the spec in write_spec -------------------------------

@pytest.mark.parametrize("kind", [None, "animal", 3])
def test_a_cast_member_without_a_kind_goes_with_its_members_and_beats(
    monkeypatch: pytest.MonkeyPatch, kind: Any,
) -> None:
    data = toon_answer()
    squid = next(m for m in data["cast"] if m["id"] == "squid")
    if kind is None:
        del squid["kind"]
    else:
        squid["kind"] = kind
    filled = fill(monkeypatch, data)
    assert got(filled) == without(raw(), "squid")
    for script in (write(monkeypatch, data), filled):
        assert [m.id for m in script.cast] == [m["id"] for m in raw()["cast"] if m["id"] != "squid"]


def test_kinds_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    for script in (write(monkeypatch, toon_answer()), fill(monkeypatch, toon_answer())):
        assert [m.model_dump() for m in script.cast] == raw()["cast"]
        assert {m.id: m.kind for m in script.cast}["whale"] == "character"


def test_a_character_is_never_the_accent(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["scenes"][2]["members"][1]["accent"] = True  # the whale
    data["scenes"][2]["members"][0]["accent"] = True  # the submarine, an object, keeps it
    script = fill(monkeypatch, data)
    members = got(script)[2]["members"]
    assert [m["accent"] for m in members] == [True, False, False, False]


def test_beats_out_of_spoken_order_are_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    beats = data["scenes"][1]["beats"]
    beats[0], beats[1] = beats[1], beats[0]  # "powerful", then "strange", which is said before it
    script = fill(monkeypatch, data)
    kept = got(script)[1]["beats"]
    assert [b["cue"] for b in kept] == ["powerful", "3,219", "Bloop"]


def test_a_hook_word_beat_before_the_narration_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["scenes"][0]["beats"][0]["cue"] = "made"  # a hook word, said before scene 1's narration
    script = fill(monkeypatch, data)
    assert [b["cue"] for b in got(script)[0]["beats"]] == ["made", "Researchers", "something"]


@pytest.mark.parametrize("camera", ["pull_out", "follow"])
def test_a_still_pull_out_or_follow_is_dropped(camera: str, monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["scenes"][1]["beats"][2].update(camera=camera, motion="still")
    script = fill(monkeypatch, data)
    assert [b["cue"] for b in got(script)[1]["beats"]] == ["strange", "powerful", "Bloop"]


def test_a_moving_pull_out_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    script = fill(monkeypatch, toon_answer())
    assert got(script)[1]["beats"][2]["camera"] == "pull_out"


def test_a_year_counter_is_turned_off(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["scenes"][1]["counter_value"] = "1,911"
    assert got(fill(monkeypatch, data)) == counter_off(1)


def test_a_label_word_the_scene_does_not_say_turns_the_counter_off(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["scenes"][1]["counter_label"] = "km apart"
    assert got(fill(monkeypatch, data)) == counter_off(1)


def test_a_label_that_repeats_the_headline_turns_the_counter_off(monkeypatch: pytest.MonkeyPatch) -> None:
    before = parsed(PAINTED[SAMPLE])
    before.scenes[1] = before.scenes[1].model_copy(update={"on_screen_text": "Apart"})
    script = fill(monkeypatch, toon_answer(), before)
    assert got(script) == counter_off(1)
    assert script.scenes[1].on_screen_text == "Apart"


def test_a_theory_beat_without_a_theory_word_becomes_a_fact(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["scenes"][3]["beats"][1]["frame"] = "theory"
    assert got(fill(monkeypatch, data)) == specs(raw())


def test_a_named_theory_stays_a_theory(monkeypatch: pytest.MonkeyPatch) -> None:
    script = fill(monkeypatch, toon_answer())
    assert [b["frame"] for b in got(script)[2]["beats"]] == ["theory"] * 4
