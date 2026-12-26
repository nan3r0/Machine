"""Locked tests of the Phase 3h contracts (task p3h-contracts): Shot, ShotPlan, Script.shots, BeatVerdict
and the LOOK_*, SHOT_*, ACT_*, DIRECTOR_* and CRITIC_* constants. No task lists this file, so it always
runs.
"""

import json
import typing

import pytest
from pydantic import TypeAdapter, ValidationError

from pipeline import constants as c
from pipeline import schema as s
from tests.visuals.shots.kit import FIXTURE, script

KINDS = ("hero", "locate", "timeline", "many", "xray", "crack", "versus", "cause", "travel", "detail", "act")


def kinds_of_union() -> set[str]:
    union = typing.get_args(s.Shot)[0]
    return {typing.get_args(m.model_fields["kind"].annotation)[0] for m in typing.get_args(union)}


def plan(beats: list[dict[str, object]], tints: dict[str, str] | None = None) -> dict[str, object]:
    return {"setting": "sea", "tints": tints if tints is not None else {"a": "gold", "b": "rock"},
            "beats": beats}


def with_shots(shots: dict[str, object]) -> s.Script:
    data = script().model_dump(mode="json")
    data["cast"] = [{"id": "a", "prompt": "a thing"}, {"id": "b", "prompt": "another"}]
    data["shots"] = shots
    return s.Script.model_validate_json(json.dumps(data))


def test_the_library_has_exactly_the_eleven_kinds() -> None:
    assert kinds_of_union() == set(KINDS)


def test_the_fixture_parses_and_uses_every_kind() -> None:
    sc = script()
    assert sc.shots is not None and {b.kind for b in sc.shots.beats} == set(KINDS)
    assert FIXTURE.name == "blood-falls.json"


def test_a_script_without_shots_still_parses() -> None:
    data = script().model_dump(mode="json")
    del data["shots"]
    assert s.Script.model_validate_json(json.dumps(data)).shots is None


def test_shots_parse_by_kind_and_reject_unknown_kinds_and_extra_fields() -> None:
    adapter: TypeAdapter[s.Shot] = TypeAdapter(s.Shot)
    assert isinstance(adapter.validate_python({"kind": "travel", "subject": "a", "direction": "up"}),
                      s.TravelShot)
    for bad in ({"kind": "spin", "subject": "a"}, {"kind": "hero", "subject": "a", "mark": "none",
                                                     "place": "x"}, {"kind": "hero", "subject": "a",
                                                                     "mark": "star"}):
        with pytest.raises(ValidationError):
            adapter.validate_python(bad)


def test_hero_and_xray_dust_is_off_by_default() -> None:
    assert s.HeroShot(kind="hero", subject="a", mark="none").dust is False
    assert s.XrayShot(kind="xray", shell="a", inner="b").dust is False
    assert "dust" not in s.LocateShot.model_fields and "dust" not in s.ActShot.model_fields


def test_a_kind_twice_in_a_row_is_rejected() -> None:
    hero = {"kind": "hero", "subject": "a", "mark": "none"}
    with pytest.raises(ValidationError, match="twice in a row"):
        s.ShotPlan.model_validate(plan([hero, hero]))
    s.ShotPlan.model_validate(plan([hero, {"kind": "detail", "subject": "a", "focus": "top"}, hero]))


def test_two_many_shots_in_a_row_need_different_counts() -> None:
    """Two beats that each state a number both draw it in full; the same count again is a repeat."""
    thirty, more = ({"kind": "many", "subject": "a", "count": n} for n in (30, 35))
    parsed = s.ShotPlan.model_validate(plan([thirty, more, thirty]))
    assert [b.count for b in parsed.beats if isinstance(b, s.ManyShot)] == [30, 35, 30]
    for again in (more, more | {"subject": "b"}, more | {"number": "thirty-five"}):
        with pytest.raises(ValidationError, match="beat 2: kind many twice in a row"):
            s.ShotPlan.model_validate(plan([thirty, more, again]))


def test_shot_cast_ids_must_be_in_the_cast_and_tinted() -> None:
    hero_c = {"kind": "hero", "subject": "c", "mark": "none"}
    with pytest.raises(ValidationError, match="not in the cast"):
        with_shots(plan([hero_c], {"a": "gold", "b": "rock", "c": "ice"}))
    with pytest.raises(ValidationError, match="not in the cast"):
        with_shots(plan([{"kind": "locate", "place": "Greece"}], {"z": "gold"}))
    with pytest.raises(ValidationError, match="no tint"):
        with_shots(plan([{"kind": "cause", "cause": "a", "effect": "b"}], {"a": "gold"}))
    with_shots(plan([{"kind": "cause", "cause": "a", "effect": "b"}]))


def test_shot_cast_ids_lists_every_cast_field() -> None:
    assert s.shot_cast_ids(s.XrayShot(kind="xray", shell="a", inner="b")) == ["a", "b"]
    assert s.shot_cast_ids(s.CrackShot(kind="crack", subject="a")) == ["a"]
    assert s.shot_cast_ids(s.ActShot(kind="act", outfit="doctor", stage="lab", pose="sit",
                                     expression="calm")) == []


def test_beat_verdict_shape() -> None:
    assert s.BeatVerdict(beat=0, passed=False, reason="cut off").passed is False
    with pytest.raises(ValidationError):
        s.BeatVerdict(beat=-1, passed=True, reason="ok")
    with pytest.raises(ValidationError):
        s.BeatVerdict(beat=0, passed=True, reason=" ")


def test_closed_lists_match_the_look_constants() -> None:
    assert set(typing.get_args(s.Setting)) == set(c.LOOK_SETTINGS)
    assert set(typing.get_args(s.Tint)) == set(c.LOOK_TINTS)
    assert {"walk", "carry", "run"} == set(c.ACT_SPEED) and set(c.ACT_SPEED) <= set(typing.get_args(s.Pose))


def test_look_colours_are_rgb_and_the_approved_base_is_kept() -> None:
    assert c.LOOK_SETTINGS["sea"] == ((24, 92, 124), (6, 24, 52))
    colours = [*c.LOOK_RGB.values(), *c.LOOK_LAND, *(x for pair in c.LOOK_SETTINGS.values() for x in pair),
               *(x for pair in c.LOOK_TINTS.values() for x in pair)]
    assert all(len(rgb) == 3 and all(isinstance(v, int) and 0 <= v <= 255 for v in rgb) for rgb in colours)
    assert c.LOOK_TINTS["gold"] == ((255, 214, 84), (214, 112, 20))


def test_there_is_no_glow_and_grain_is_three() -> None:
    look = [name for name in vars(c) if name.startswith(("LOOK_", "SHOT_", "ACT_"))]
    assert not [name for name in look if any(w in name for w in ("GLOW", "HALO", "BLOOM", "BLUR"))]
    assert c.LOOK_GRAIN == 3.0
    assert 0 < c.LOOK_SHADOW_ALPHA < 1 and 0 < c.LOOK_VIGNETTE < 1


def test_director_and_critic_never_use_the_writer_model() -> None:
    assert c.DIRECTOR_MODEL != c.WRITER_MODEL and c.CRITIC_MODEL != c.WRITER_MODEL
    assert c.CRITIC_MODEL == c.CHECKER_MODEL
    assert c.CRITIC_FRAME_RESOLUTION in ("low", "medium", "high", "ultra_high")


def test_director_http_requests_per_run_are_24_at_most() -> None:
    """First try, retry and one redo per script, each doubled by the client retry."""
    per_run_calls = c.DIRECTOR_MAX_CALLS_PER_BATCH + c.SCRIPTS_PER_BATCH
    assert 2 * per_run_calls == 24
    assert 2 * c.CRITIC_ATTEMPTS * c.CRITIC_MAX_CALLS_PER_BATCH == 16


def test_pr_body_and_both_reports_fit_github() -> None:
    headings = len("\n## Paintings\n\n") + len("\n## Shots\n\n")
    assert c.PR_BODY_MAX_CHARS + headings + c.PAINT_REPORT_MAX_CHARS + c.SHOTS_REPORT_MAX_CHARS <= 65_536


def test_the_render_budget_covers_the_measured_numpy_speed() -> None:
    worst_s_per_frame, video_s = 0.92, 90  # the locate spike, the longest allowed video
    assert worst_s_per_frame * video_s * c.FPS / c.SHOTS_WORKERS <= c.SHOTS_RENDER_TIMEOUT_S
    assert c.SHOTS_RENDER_TIMEOUT_S <= c.RENDER_JOB_TIMEOUT_MIN * 60 / 2


def test_sprite_prefix_forbids_green_on_the_subject() -> None:
    prefix = c.SPRITE_STYLE_PREFIX.lower()
    assert "no green" in prefix and "no scenery" in prefix
