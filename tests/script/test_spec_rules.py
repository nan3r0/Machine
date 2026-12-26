"""T8 rules of validate.problems for a toon script (task p3g-spec-rules; plan in
.harness/handoffs/p3g-writer-retry-plan.md, "T8 decision folded in", and p3g-gen-check.md,
"What T8 needs"). The owner decided T8 go on 2026-12-12.

Each rule applies to a script with a cast and toon specs, on top of the p3g-validate rules (a cast
with empty visual.data, as written from Phase 3h on, gets the kind rule only); a problem names
"scene N" (or "cast" for a cast member). What a scene says is its narration, with the hook before it
in scene 1 and the loop line after it in the last scene. A word is compared as validate's cue rule
does: lower-cased, every character that is not a letter or digit dropped.
- Kind: every cast member has a `kind`. A missing kind (None, as in files written before this task)
  is a problem.
- Accent: a member whose cast kind is "character" (a person or an animal) is never the accent.
- Beat order: the beats follow what the scene says. Each beat's cue is matched to the first word at
  or after the previous beat's matched word; a cue with no such word is a problem. Two beats may
  share a word.
- Camera: a `pull_out` or `follow` beat needs a moving subject, so its motion is never "still".
- Year: a "counter" whose value is digits and commas only (no unit) and reads as a whole number
  inside TOON_YEAR_RANGE (inclusive) is a year; years go to the calendar, so it is a problem.
- Label: every word of a counter's label is a word the scene says.
- Headline: a counter's label never equals the headline (on_screen_text), both read as their words.
  A counter that shows the headline's number is fine (sample-65s scene 2, the M3 parity fixture).
- Theory: a scene with a "theory" beat says a word of TOON_THEORY_WORDS or asks a question ("?").
Cast prompts (one isolated object on a plain ground, never green) are prompt rules backed by the
sprite key check, not validate rules.

tests/fixtures/toon/blood-falls-t8.json is a frozen copy of the writer-filled blood-falls spec that
p3g-gen-check reviewed (queue/approved/blood-falls.json on 2026-12-13, before its strip and respec).
It is a known-bad specimen: real writer output with beats out of order, a year counter and still
subjects under pull_out.
"""

import copy
from typing import Any

import pytest

from pipeline import constants as c
from tests.script.test_validate_toon import PAINT_DEMO, ROOT, SAMPLE, names_scene, problems, raw, scene_data

GEN_CHECK = ROOT / "tests" / "fixtures" / "toon" / "blood-falls-t8.json"


def beat(data: dict[str, Any], index: int, number: int, **update: Any) -> dict[str, Any]:
    """A copy of beat `number` of scene `index`, changed."""
    return {**copy.deepcopy(scene_data(data, index)["beats"][number]), **update}


def say(data: dict[str, Any], index: int, old: str, new: str) -> None:
    """Scene `index`'s narration with `old` replaced by `new`."""
    narration = data["scenes"][index]["narration"]
    assert old in narration
    data["scenes"][index]["narration"] = narration.replace(old, new)


def test_acceptance() -> None:
    """Both toon fixtures pass every rule; the gen-check specimen does not."""
    assert problems(raw(SAMPLE)) == []
    assert problems(raw(PAINT_DEMO)) == []
    test_the_gen_check_faults_are_found()
    test_a_cast_member_without_a_kind_is_a_problem()
    test_a_character_is_never_the_accent()
    test_beats_out_of_spoken_order_are_a_problem()
    test_a_still_subject_gets_no_pull_out_or_follow("pull_out")
    test_a_year_counter_is_a_problem("1911")
    test_a_label_word_the_scene_does_not_say_is_a_problem()
    test_a_theory_beat_without_a_theory_word_is_a_problem()


def test_constants_are_the_t8_ones() -> None:
    assert c.TOON_CAST_KINDS == ("object", "character")
    assert c.TOON_YEAR_RANGE == (1000, 2100)
    assert {"theory", "guesses", "suspected", "blamed"} <= set(c.TOON_THEORY_WORDS)
    assert all(word == word.lower() and word.isalpha() for word in c.TOON_THEORY_WORDS)


def test_the_gen_check_faults_are_found() -> None:
    """Scene 2's beats are out of order, scene 3 counts up to the year 1911 under a label the scene
    does not say (and, with kinds set, makes the explorers the accent), scenes 4 and 7 pull out on
    a still subject, and no cast member has a kind. Once the kinds are set, scene 1, scene 5 (a
    pull_out on a pulsing subject) and scene 6 pass."""
    found = problems(raw(GEN_CHECK))
    assert any(message.startswith("cast") for message in found)
    for number in (2, 3, 4, 7):
        assert names_scene(found, number), number
    data = raw(GEN_CHECK)
    for member in data["cast"]:
        member["kind"] = "character" if member["id"] == "early-explorer" else "object"
    found = problems(data)
    assert not any(message.startswith("cast") for message in found)
    assert not names_scene(found, 1) and not names_scene(found, 5) and not names_scene(found, 6)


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


# Beat order ---------------------------------------------------------------------------------------

def test_beats_out_of_spoken_order_are_a_problem() -> None:
    data = raw()
    beats = scene_data(data, 1)["beats"]
    beats[0], beats[1] = beats[1], beats[0]  # "powerful" before "strange"
    assert names_scene(problems(data), 2)


def test_the_hook_comes_before_scene_1() -> None:
    """"made" is a hook word only; "Researchers" is in the narration."""
    ordered, reversed_ = raw(), raw()
    scene_data(ordered, 0)["beats"] = [beat(ordered, 0, 0, cue="made"), beat(ordered, 0, 1)]
    scene_data(reversed_, 0)["beats"] = [beat(reversed_, 0, 1), beat(reversed_, 0, 0, cue="made")]
    assert problems(ordered) == []
    assert names_scene(problems(reversed_), 1)


def test_the_loop_line_comes_after_the_last_scene() -> None:
    """"closely" is a loop line word only; "95" is in the last narration."""
    ordered, reversed_ = raw(), raw()
    last = len(ordered["scenes"]) - 1
    scene_data(ordered, last)["beats"] = [beat(ordered, last, 1), beat(ordered, last, 0, cue="closely")]
    scene_data(reversed_, last)["beats"] = [beat(reversed_, last, 0, cue="closely"), beat(reversed_, last, 1)]
    assert problems(ordered) == []
    assert names_scene(problems(reversed_), last + 1)


def test_a_repeated_word_can_cue_a_later_beat() -> None:
    """"something" opens the hook and ends the narration, so it can follow "Researchers"."""
    data = raw()
    scene_data(data, 0)["beats"] = [beat(data, 0, 1), beat(data, 0, 2, cue="something")]
    assert problems(data) == []


def test_two_beats_may_share_a_word() -> None:
    data = raw()
    scene_data(data, 1)["beats"] = [beat(data, 1, 0), beat(data, 1, 0, camera="detail")]
    assert problems(data) == []


# Camera -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("camera", ["pull_out", "follow"])
def test_a_still_subject_gets_no_pull_out_or_follow(camera: str) -> None:
    data = raw()
    scene_data(data, 1)["beats"][2].update(camera=camera, motion="still")
    assert names_scene(problems(data), 2)


@pytest.mark.parametrize("motion", [m for m in c.TOON_MOTIONS if m != "still"])
@pytest.mark.parametrize("camera", ["pull_out", "follow"])
def test_a_moving_subject_may_get_a_pull_out_or_follow(camera: str, motion: str) -> None:
    data = raw()
    scene_data(data, 1)["beats"][2].update(camera=camera, motion=motion)
    assert problems(data) == []


@pytest.mark.parametrize("camera", ["wide", "detail"])
def test_a_still_subject_may_get_a_wide_or_detail_shot(camera: str) -> None:
    data = raw()
    scene_data(data, 1)["beats"][2].update(camera=camera, motion="still")
    assert problems(data) == []


# Counter: year, label words, headline -------------------------------------------------------------

@pytest.mark.parametrize("value", ["1911", "1,911", "1000", "2100", "2,021"])
def test_a_year_counter_is_a_problem(value: str) -> None:
    data = raw()
    scene_data(data, 1)["counter_value"] = value
    assert names_scene(problems(data), 2)


@pytest.mark.parametrize("value", ["999", "2101", "1911 km", "3,219", "11"])
def test_a_count_that_is_not_a_bare_year_passes(value: str) -> None:
    data = raw()
    scene_data(data, 1)["counter_value"] = value
    assert problems(data) == []


def test_a_label_word_the_scene_does_not_say_is_a_problem() -> None:
    data = raw()
    scene_data(data, 1)["counter_label"] = "km apart"  # the narration says "kilometres"
    assert names_scene(problems(data), 2)


@pytest.mark.parametrize("label", ["kilometres apart", "Apart!", "heard it", "3,219 kilometres"])
def test_a_label_of_words_the_scene_says_passes(label: str) -> None:
    data = raw()
    scene_data(data, 1)["counter_label"] = label
    assert problems(data) == []


def test_a_label_word_from_another_scene_is_a_problem() -> None:
    data = raw()
    scene_data(data, 1)["counter_label"] = "volcanic"  # scene 1 says it, scene 2 does not
    assert names_scene(problems(data), 2)


@pytest.mark.parametrize("headline", ["apart", "Apart.", "APART"])
def test_a_label_that_repeats_the_headline_is_a_problem(headline: str) -> None:
    data = raw()
    data["scenes"][1]["on_screen_text"] = headline
    assert scene_data(data, 1)["counter_label"] == "apart"
    assert names_scene(problems(data), 2)


def test_a_counter_may_show_the_headline_number() -> None:
    data = raw()
    assert data["scenes"][1]["on_screen_text"] == "Heard 3,219+ km apart"
    assert scene_data(data, 1)["counter_value"] == "3,219 km"
    assert problems(data) == []


# Theory -------------------------------------------------------------------------------------------

def test_a_theory_beat_without_a_theory_word_is_a_problem() -> None:
    data = raw()
    scene_data(data, 3)["beats"][1]["frame"] = "theory"  # "...eight years to find. And it was not alive."
    assert names_scene(problems(data), 4)


@pytest.mark.parametrize("word", c.TOON_THEORY_WORDS)
def test_any_theory_word_allows_a_theory_beat(word: str) -> None:
    data = raw()
    say(data, 3, "But the", f"But the {word.title()},")
    scene_data(data, 3)["beats"][1]["frame"] = "theory"
    assert problems(data) == []


def test_a_question_allows_a_theory_beat() -> None:
    data = raw()
    say(data, 3, "And it was not alive.", "Was it alive?")
    scene_data(data, 3)["beats"][1]["frame"] = "theory"
    assert problems(data) == []


def test_a_theory_word_inside_a_longer_word_does_not_count() -> None:
    data = raw()
    say(data, 3, "But the", "But the thoughtful")
    scene_data(data, 3)["beats"][1]["frame"] = "theory"
    assert names_scene(problems(data), 4)


def test_the_fixture_theory_scenes_pass() -> None:
    """sample-65s scene 3 says "guesses"; paint-demo scene 3 says "suspected"."""
    assert any(b["frame"] == "theory" for b in scene_data(raw(SAMPLE), 2)["beats"])
    assert any(b["frame"] == "theory" for b in scene_data(raw(PAINT_DEMO), 2)["beats"])
    assert problems(raw(SAMPLE)) == [] and problems(raw(PAINT_DEMO)) == []
