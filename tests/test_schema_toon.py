"""Cast shapes and their caps (task p3g-contracts-spec; the ToonScene cases went with p3i-scene-contracts).

Expected values come from spike/toon/spec.schema.json at e2c22e7 and the owner decisions of
2026-12-08, never from the code under test (lessons.md 2026-11-16).
"""

import calendar
import hashlib
import json
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from pipeline import constants as c
from pipeline.schema import CastMember, Script

ROOT = Path(__file__).resolve().parent.parent
TOON = ROOT / "tests" / "fixtures" / "toon"
FIXTURES = [TOON / "sample-65s.json", TOON / "paint-demo.json"]
WORLD = ROOT / "assets" / "geo" / "world.json"
WORLD_SHA256 = "5c2aab808d5a1276dfcc0817342f707b7d287765d4f1e4bfa94c05ae127eefef"


def load(path: Path) -> Script:
    return Script.model_validate_json(path.read_text(encoding="utf-8"))


def test_cast_kinds_equal_the_constants() -> None:
    """kind is optional (None for files written before p3g-spec-rules-contracts). Phase 3i adds animal and
    person; the writer still asks for TOON_CAST_KINDS until p3i-workflow."""
    kinds = get_args(get_args(CastMember.model_fields["kind"].annotation)[0])
    assert kinds == ("object", "animal", "person", "character")
    assert set(c.TOON_CAST_KINDS) <= set(kinds)


def test_caps_are_the_planned_ones() -> None:
    assert c.CAST_MAX == 8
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
def test_fixtures_parse_with_a_cast(path: Path) -> None:
    assert 1 <= len(load(path).cast) <= c.CAST_MAX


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
