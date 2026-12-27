"""Cast rules of validate.problems for a script with a cast (task p3g-validate; plan in
.harness/handoffs/p3g-toon-port-plan.md section 3, wave 2). The ToonScene rules (scene data, members,
cues, places, counters, labels, beats and grid caps) went with p3i-retire-tests; what is left holds
before and after p3i-retire-painted. Each cap is proven by a case at the cap that passes and one over it
that fails, so the tests check behaviour, not message wording.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.script import validate

ROOT = Path(__file__).resolve().parents[2]
TOON = ROOT / "tests" / "fixtures" / "toon"
SAMPLE = TOON / "sample-65s.json"
PAINT_DEMO = TOON / "paint-demo.json"


def raw(path: Path = SAMPLE) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def problems(data: dict[str, Any]) -> list[str]:
    return validate.problems(Script.model_validate_json(json.dumps(data)))


def scene_data(data: dict[str, Any], index: int) -> dict[str, Any]:
    found: dict[str, Any] = data["scenes"][index]["visual"]["data"]
    return found


def names_scene(found: list[str], number: int) -> bool:
    return any(f"scene {number}" in message for message in found)


def test_acceptance() -> None:
    """Both toon fixtures pass, and so do the plain scripts they were made from."""
    assert problems(raw(SAMPLE)) == []
    assert problems(raw(PAINT_DEMO)) == []
    assert problems(raw(ROOT / "queue" / "approved" / "sample-65s.json")) == []
    assert problems(raw(ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json")) == []


def test_a_cast_member_no_scene_uses_is_allowed() -> None:
    data = raw(PAINT_DEMO)
    data["cast"].append({"id": "lighthouse", "prompt": "a lighthouse, side view", "kind": "object"})
    assert problems(data) == []


# Cast -----------------------------------------------------------------------------------------------

def test_cast_size_cap() -> None:
    def with_extra(count: int) -> dict[str, Any]:
        data = raw()
        data["cast"] = data["cast"][:c.CAST_MAX]
        data["cast"] += [{"id": f"extra{n}", "prompt": "a rock", "kind": "object"} for n in range(count)]
        return data

    assert len(raw()["cast"]) == c.CAST_MAX
    assert problems(with_extra(0)) == []
    assert any("cast" in m for m in problems(with_extra(1)))


def test_cast_id_length_cap() -> None:
    def with_id(cast_id: str) -> list[str]:
        data = raw()
        data["cast"][-1]["id"] = cast_id
        for item in data["scenes"]:
            for member in item["visual"]["data"]["members"]:
                member["id"] = cast_id if member["id"] == "droplet" else member["id"]
            for beat in item["visual"]["data"]["beats"]:
                beat["subject"] = cast_id if beat["subject"] == "droplet" else beat["subject"]
        return problems(data)

    assert raw()["cast"][-1]["id"] == "droplet"
    assert with_id("d" * c.CAST_ID_MAX_CHARS) == []
    assert any("cast" in m for m in with_id("d" * (c.CAST_ID_MAX_CHARS + 1)))


@pytest.mark.parametrize(("prompt", "ok"), [
    ("a" * c.CAST_PROMPT_MAX_CHARS, True),
    ("a" * (c.CAST_PROMPT_MAX_CHARS + 1), False),
    ("a ship from www.example.com", False),
    ("a ship <b>", False),
    ("a ship​, side view", False),
    ("a ship\nside view", False),
    ("a ship with ３ masts", False),
])
def test_cast_prompt_cap_and_text_checks(prompt: str, ok: bool) -> None:
    data = raw()
    data["cast"][0]["prompt"] = prompt
    found = problems(data)
    assert (found == []) if ok else any("cast" in m for m in found)
