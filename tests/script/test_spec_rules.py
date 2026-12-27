"""T8 cast rules of validate.problems (task p3g-spec-rules; plan in
.harness/handoffs/p3g-writer-retry-plan.md, "T8 decision folded in"). The owner decided T8 go on
2026-12-12. The scene spec rules (beat order, camera, year counters, labels, theory beats) and the
gen-check specimen went with p3i-retire-tests; what is left holds before and after p3i-retire-painted.

A problem names "scene N" (or "cast" for a cast member).
- Kind: every cast member has a `kind`. A missing kind (None, as in files written before this task)
  is a problem.
- Accent: a member whose cast kind is "character" (a person or an animal) is never the accent.
Cast prompts (one isolated object on a plain ground, never green) are prompt rules backed by the
sprite key check, not validate rules.
"""



from pipeline import constants as c
from tests.script.test_validate_toon import PAINT_DEMO, ROOT, SAMPLE, names_scene, problems, raw, scene_data


def test_acceptance() -> None:
    """Both toon fixtures pass every rule."""
    assert problems(raw(SAMPLE)) == []
    assert problems(raw(PAINT_DEMO)) == []
    test_a_cast_member_without_a_kind_is_a_problem()
    test_a_character_is_never_the_accent()


def test_cast_kinds_are_the_t8_ones() -> None:
    assert c.TOON_CAST_KINDS == ("object", "character")


# Kind and accent ----------------------------------------------------------------------------------

def test_a_cast_member_without_a_kind_is_a_problem() -> None:
    data = raw()
    del data["cast"][0]["kind"]
    assert any(message.startswith("cast") for message in problems(data))


def test_a_script_without_a_cast_needs_no_kind() -> None:
    assert problems(raw(ROOT / "queue" / "approved" / "sample-65s.json")) == []


def test_a_character_is_never_the_accent() -> None:
    data = raw()
    assert {m["id"]: m["kind"] for m in data["cast"]}["whale"] == "character"
    scene_data(data, 2)["members"][1]["accent"] = True  # the whale
    assert names_scene(problems(data), 3)


def test_an_object_may_be_the_accent() -> None:
    data = raw()
    scene_data(data, 2)["members"][0]["accent"] = True  # the submarine
    assert problems(data) == []


def test_a_character_that_is_not_the_accent_is_fine() -> None:
    data = raw()
    assert [m["accent"] for m in scene_data(data, 2)["members"]] == [False] * 4
    assert problems(data) == []
