"""T8 cast rules of validate.problems (task p3g-spec-rules; plan in
.harness/handoffs/p3g-writer-retry-plan.md, "T8 decision folded in"). The owner decided T8 go on
2026-12-12. The scene spec rules (beat order, camera, year counters, labels, theory beats) and the
gen-check specimen went with p3i-retire-tests; what is left holds before and after p3i-retire-painted.

A problem names "scene N" (or "cast" for a cast member).
- Kind: every cast member has a `kind`. A missing kind (None, as in files written before this task)
  is a problem.
The accent rule went with ToonScene (p3i-scene-contracts); scene visual.data is not read.
Cast prompts (one isolated object on a plain ground, never green) are prompt rules backed by the
sprite key check, not validate rules.
"""



from pipeline import constants as c
from tests.script.test_validate_toon import PAINT_DEMO, ROOT, SAMPLE, problems, raw, scene_data


def test_acceptance() -> None:
    """Both toon fixtures pass every rule."""
    assert problems(raw(SAMPLE)) == []
    assert problems(raw(PAINT_DEMO)) == []
    test_a_cast_member_without_a_kind_is_a_problem()


def test_cast_kinds_are_the_t8_ones() -> None:
    assert c.TOON_CAST_KINDS == ("object", "character")


# Kind and accent ----------------------------------------------------------------------------------

def test_a_cast_member_without_a_kind_is_a_problem() -> None:
    data = raw()
    del data["cast"][0]["kind"]
    assert any(message.startswith("cast") for message in problems(data))


def test_a_script_without_a_cast_needs_no_kind() -> None:
    assert problems(raw(ROOT / "queue" / "approved" / "sample-65s.json")) == []


def test_old_toon_scene_data_is_never_read() -> None:
    """The accent rule went with ToonScene (p3i-scene-contracts): scene data no longer counts."""
    data = raw()
    scene_data(data, 2)["members"][1]["accent"] = True  # the whale, a "character"
    scene_data(data, 2)["beats"] = "not a list of beats"
    assert problems(data) == []
