"""Toon spec shapes (task p3g-contracts-spec; .harness/handoffs/p3g-toon-port-plan.md section 2).

Expected values come from spike/toon/spec.schema.json at e2c22e7 and the owner decisions of
2026-12-08, never from the code under test (lessons.md 2026-11-16).
"""

import calendar
import hashlib
import json
from pathlib import Path
from typing import Any, get_args

import pytest
from pydantic import ValidationError

from pipeline import constants as c
from pipeline.schema import CastMember, Script, ToonBeat, ToonMember, ToonScene

ROOT = Path(__file__).resolve().parent.parent
TOON = ROOT / "tests" / "fixtures" / "toon"
FIXTURES = [TOON / "sample-65s.json", TOON / "paint-demo.json"]
WORLD = ROOT / "assets" / "geo" / "world.json"
WORLD_SHA256 = "5c2aab808d5a1276dfcc0817342f707b7d287765d4f1e4bfa94c05ae127eefef"


def scene(**overrides: Any) -> dict[str, Any]:
    """A valid toon scene: one rock on cracked ground, one beat, no counter, no grid."""
    data: dict[str, Any] = {
        "ground": "cracked", "particles": "dust", "counter_kind": "none",
        "members": [{"id": "rock", "place": "ground", "count": 3, "accent": True}],
        "beats": [{"cue": "rocks", "camera": "wide", "subject": "rock", "motion": "slide", "frame": "fact"}],
    }
    data.update(overrides)
    return data


def load(path: Path) -> Script:
    return Script.model_validate_json(path.read_text(encoding="utf-8"))


def literal(model: type, field: str) -> tuple[str, ...]:
    return get_args(model.model_fields[field].annotation)


@pytest.mark.parametrize(("model", "field", "expected"), [
    (ToonScene, "ground", c.TOON_GROUNDS),
    (ToonScene, "particles", c.TOON_PARTICLES),
    (ToonScene, "counter_kind", c.TOON_COUNTER_KINDS),
    (ToonMember, "place", c.TOON_PLACES),
    (ToonBeat, "camera", c.TOON_CAMERAS),
    (ToonBeat, "motion", c.TOON_MOTIONS),
    (ToonBeat, "frame", c.TOON_FRAMES),
])
def test_schema_enums_equal_the_constants(model: type, field: str, expected: tuple[str, ...]) -> None:
    assert literal(model, field) == expected


def test_cast_kinds_equal_the_constants() -> None:
    """kind is optional (None for files written before p3g-spec-rules-contracts). Phase 3i adds animal and
    person; the writer still asks for TOON_CAST_KINDS until p3i-workflow."""
    kinds = get_args(get_args(CastMember.model_fields["kind"].annotation)[0])
    assert kinds == ("object", "animal", "person", "character")
    assert set(c.TOON_CAST_KINDS) <= set(kinds)


def test_enums_are_the_spike_spec_enums() -> None:
    assert set(c.TOON_GROUNDS) == {"flat", "water", "ice", "cracked", "sky", "none"}
    assert set(c.TOON_PARTICLES) == {"none", "wind", "snow", "dust", "bubbles", "splash", "ripples"}
    assert set(c.TOON_PLACES) == {"sky", "horizon", "ground", "in_water", "on_water"}
    assert set(c.TOON_CAMERAS) == {"wide", "detail", "pull_out", "follow"}
    assert len(c.TOON_MOTIONS) == 16 and {"slide", "crack", "shove", "pulse"} <= set(c.TOON_MOTIONS)
    assert {"tap", "spin", "colour"} <= set(c.TOON_MOTIONS)  # owner T8, 2026-12-12
    assert set(c.TOON_FRAMES) == {"fact", "theory"}
    assert set(c.TOON_COUNTER_KINDS) == {"counter", "percent", "none"}


def test_caps_are_the_planned_ones() -> None:
    assert (c.CAST_MAX, c.TOON_MEMBERS_MAX, c.TOON_BEATS_MAX) == (8, 4, 6)
    assert c.TOON_COUNT == (1, 60)
    assert c.TOON_GRID_CELLS_MAX == 100
    assert c.CAST_MAX * c.SCRIPTS_PER_BATCH <= c.FLUX_MAX_IMAGES_PER_BATCH, "a full batch's casts fit the cap"


def test_a_cast_prompt_at_its_cap_fits_the_flux_prompt_limit() -> None:
    assert len(c.SPRITE_STYLE_PREFIX) + c.CAST_PROMPT_MAX_CHARS <= c.FLUX_PROMPT_MAX_CHARS


def test_sprite_prefix_asks_for_line_art_on_a_green_key_without_text() -> None:
    prefix = c.SPRITE_STYLE_PREFIX.lower()
    assert "line art" in prefix and "green" in prefix and "no text" in prefix
    assert c.SPRITE_STYLE_PREFIX != c.FLUX_STYLE_PREFIX


def test_respec_is_blocked_on_the_writer_days() -> None:
    """Pacific quota days of the Wednesday and Saturday 06:00 UTC runs, and the UTC days themselves
    for a late start (p3g-respec-guard)."""
    assert set(c.RESPEC_BLOCKED_WEEKDAYS) == {calendar.TUESDAY, calendar.WEDNESDAY, calendar.FRIDAY,
                                              calendar.SATURDAY}
    assert set(c.GEMINI_QUOTA_LAG_HOURS) == {7, 8}, "Pacific daylight and standard time"


def test_batch_body_plus_paint_report_fit_a_github_pr_body() -> None:
    """open-pr appends "\\n## Paintings\\n\\n" and the paint report to the batch body; GitHub refuses
    a PR body over 65,536 characters."""
    assert c.PR_BODY_MAX_CHARS + len("\n## Paintings\n\n") + c.PAINT_REPORT_MAX_CHARS <= 65_536


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_fixtures_parse_and_every_scene_is_a_toon_scene(path: Path) -> None:
    script = load(path)
    assert 1 <= len(script.cast) <= c.CAST_MAX
    cast = {member.id for member in script.cast}
    for item in script.scenes:
        toon = ToonScene.model_validate(item.visual.data)
        assert {member.id for member in toon.members} <= cast
        assert len(toon.members) <= c.TOON_MEMBERS_MAX and len(toon.beats) <= c.TOON_BEATS_MAX
        assert all(c.TOON_COUNT[0] <= member.count <= c.TOON_COUNT[1] for member in toon.members)


def test_fixture_texts_match_the_scripts_they_were_built_from() -> None:
    """The fixtures add a cast and toon data only; the words are the current scripts' words."""
    for fixture, original in [(FIXTURES[0], ROOT / "queue" / "approved" / "sample-65s.json"),
                              (FIXTURES[1], ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json")]:
        toon, old = load(fixture), load(original)
        assert toon.narration_text() == old.narration_text()
        assert [s.on_screen_text for s in toon.scenes] == [s.on_screen_text for s in old.scenes]
        assert [s.source_fact_ids for s in toon.scenes] == [s.source_fact_ids for s in old.scenes]
        assert old.cast == []


def test_a_script_without_cast_parses_with_an_empty_cast() -> None:
    raw = json.loads((ROOT / "queue" / "approved" / "sample-65s.json").read_text(encoding="utf-8"))
    assert "cast" not in raw
    assert Script.model_validate_json(json.dumps(raw)).cast == []


@pytest.mark.parametrize("cast_id", ["ship", "deep-sea-squid", "rock2"])
def test_cast_ids_that_are_accepted(cast_id: str) -> None:
    assert CastMember(id=cast_id, prompt="a ship").id == cast_id


@pytest.mark.parametrize("cast_id", ["1", "2rocks", "Ship", "deep_sea", "ship-", "", "ship.jpg", "../x"])
def test_cast_ids_that_could_clash_with_a_file_name_are_rejected(cast_id: str) -> None:
    with pytest.raises(ValidationError):
        CastMember(id=cast_id, prompt="a ship")


def test_a_blank_cast_prompt_is_rejected() -> None:
    with pytest.raises(ValidationError):
        CastMember(id="ship", prompt="   ")


def test_repeated_cast_ids_are_rejected() -> None:
    raw = json.loads(FIXTURES[0].read_text(encoding="utf-8"))
    raw["cast"].append(dict(raw["cast"][0]))
    with pytest.raises(ValidationError):
        Script.model_validate_json(json.dumps(raw))


def test_a_valid_scene_parses_and_defaults_are_empty() -> None:
    toon = ToonScene.model_validate(scene())
    assert toon.locate is None and toon.grid_rows is None
    assert (toon.counter_value, toon.counter_label, toon.counter_cue) == ("", "", "")


@pytest.mark.parametrize("bad", [
    scene(palette="A"),
    scene(script="x.json"),
    scene(cast=[]),
    scene(ground="lab"),
    scene(particles="rain"),
    scene(counter_kind="timer"),
    scene(members=[]),
    scene(beats=[]),
    scene(members=[{"id": "rock", "place": "cave", "count": 1, "accent": False}]),
    scene(members=[{"id": "rock", "place": "ground", "count": "3", "accent": True}]),
    scene(members=[{"id": "rock", "place": "ground", "count": 1}]),
    scene(beats=[{"cue": "rocks", "camera": "zoom", "subject": "rock", "motion": "slide", "frame": "fact"}]),
    scene(beats=[{"cue": "rocks", "camera": "wide", "subject": "rock", "motion": "orbit", "frame": "fact"}]),
    scene(beats=[{"cue": "rocks", "camera": "wide", "subject": "rock", "motion": "slide", "frame": "myth"}]),
    scene(beats=[{"cue": " ", "camera": "wide", "subject": "rock", "motion": "slide", "frame": "fact"}]),
    scene(locate={"place": "California"}),
    scene(locate={"place": "", "cue": "California"}),
])
def test_scenes_outside_the_spec_are_rejected(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ToonScene.model_validate(bad)


def test_a_beat_subject_must_be_a_member_of_the_scene() -> None:
    beat = {"cue": "ufo", "camera": "wide", "subject": "ufo", "motion": "appear", "frame": "theory"}
    with pytest.raises(ValidationError):
        ToonScene.model_validate(scene(beats=[beat]))


def test_member_ids_are_unique_in_a_scene() -> None:
    rock = {"id": "rock", "place": "ground", "count": 1, "accent": False}
    with pytest.raises(ValidationError):
        ToonScene.model_validate(scene(members=[rock, rock]))


@pytest.mark.parametrize("fields", [
    {"counter_kind": "none", "counter_value": "60"},
    {"counter_kind": "none", "counter_cue": "60"},
    {"counter_kind": "counter", "counter_value": "60", "counter_label": "rocks"},
    {"counter_kind": "percent", "counter_value": "95%", "counter_label": " ", "counter_cue": "95"},
    {"counter_kind": "counter"},
])
def test_counter_fields_are_set_exactly_when_there_is_a_counter(fields: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        ToonScene.model_validate(scene(**fields))


def test_a_full_counter_parses() -> None:
    toon = ToonScene.model_validate(scene(counter_kind="counter", counter_value="60",
                                          counter_label="rocks moving at once", counter_cue="60"))
    assert toon.counter_value == "60"


@pytest.mark.parametrize("grid", [
    {"grid_rows": 10, "grid_cols": 10},
    {"grid_fill": 5},
    {"grid_rows": 10, "grid_cols": 10, "grid_fill": 101},
    {"grid_rows": 0, "grid_cols": 10, "grid_fill": 0},
    {"grid_rows": 10, "grid_cols": 10, "grid_fill": -1},
])
def test_grid_fields_are_set_together_and_fill_fits(grid: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        ToonScene.model_validate(scene(**grid))


def test_a_full_grid_parses() -> None:
    toon = ToonScene.model_validate(scene(grid_rows=10, grid_cols=10, grid_fill=100))
    assert toon.grid_fill == 100


def test_world_json_is_the_archived_natural_earth_build() -> None:
    data = WORLD.read_bytes()
    assert hashlib.sha256(data).hexdigest() == WORLD_SHA256
    assert WORLD_SHA256 in (ROOT / "assets" / "LICENSES.md").read_text(encoding="utf-8")
    world = json.loads(data)
    names = {item["name"].lower() for key in ("countries", "states", "marine") for item in world[key]}
    for path in FIXTURES:
        for item in load(path).scenes:
            locate = item.visual.data.get("locate")
            if locate:
                assert locate["place"].lower() in names, locate["place"]
    assert max(len(n) for n in names) <= c.TOON_PLACE_MAX_CHARS
