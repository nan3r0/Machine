"""The writer fills a cast in its one call (task p3g-writer; plan in .harness/handoffs/p3g-toon-port-plan.md
section 3, wave 3). From Phase 3h the director plans the shots, so new scripts carry no toon spec (task
p3h-writer-slim, tests in tests/script/test_writer_slim.py). The `write_spec` and cue-keeping cases went
with the respec code (p3i-retire-tests); what is left holds before and after p3i-retire-painted.

Contract:
- `write_script`: still exactly one `gemini.generate_json` call. The top-level writer keys are
  today's plus a required `cast` (items `{"id", "prompt"}`, plus `kind` from p3g-spec-writer). Each
  scene item keeps narration, on_screen_text and source_fact_ids. The old image, camera, motion,
  overlay, diagram and items fields are gone. No anyOf or oneOf anywhere. The answer's cast becomes
  `Script.cast`. The fake answers only the scene fields the schema asks for, as Gemini does.
- Cast cleaning, never another call: members with a bad id or prompt, a repeated cast id (the first
  kept) and members past CAST_MAX are dropped. A cast with no usable member raises GenerateError
  after the one call (the batch retries).
- An answer with an empty or missing cast gives a script with no cast whose scenes have empty
  `visual.data`, judged by today's rules.
- The prompt carries the cast rules: one subject with no text or letters, and the caps CAST_MAX,
  CAST_PROMPT_MAX_CHARS and ON_SCREEN_TEXT_MAX_CHARS.
- The per-scene word budget (task p3g-writer-retry) is tested in tests/script/test_writer_retry.py.
Prompt checks read the rules, not exact phrasing.
"""

import copy
import json
import re
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script, SourceFile
from pipeline.script import gemini, generate, validate
from pipeline.script.generate import GenerateError
from tests.script.scripts import LOOP_LINE
from tests.script.test_generate import (
    PUBLISH,
    SOURCE,
    WRITER_KEYS,
    FakeGemini,
    answer,
    install,
    outside_block,
)
from tests.script.test_validate_toon import PAINT_DEMO, SAMPLE, raw

OLD_FIELDS = {"diagram", "items", "image", "camera", "motion",
              "overlay_kind", "overlay_label", "overlay_value"}
def source_for(data: dict[str, Any]) -> SourceFile:
    ids = sorted({i for item in data["scenes"] for i in item["source_fact_ids"]})
    return SourceFile.model_validate({"topic": data["topic"], "facts": [
        {"id": i, "text": f"Fact {i} of the case.", "url": f"https://example.org/{i}"} for i in ids]})


def flat(spec: dict[str, Any]) -> dict[str, Any]:
    """One scene's old toon data as the writer's flat fields."""
    locate = spec.get("locate") or {}
    return {"ground": spec["ground"], "particles": spec["particles"],
            "members": copy.deepcopy(spec["members"]), "beats": copy.deepcopy(spec["beats"]),
            "counter_kind": spec["counter_kind"], "counter_value": spec.get("counter_value", ""),
            "counter_label": spec.get("counter_label", ""), "counter_cue": spec.get("counter_cue", ""),
            "grid_rows": spec.get("grid_rows") or 0, "grid_cols": spec.get("grid_cols") or 0,
            "grid_fill": spec.get("grid_fill") or 0,
            "locate_place": locate.get("place", ""), "locate_cue": locate.get("cue", "")}


def toon_answer(path: Path = SAMPLE) -> dict[str, Any]:
    """The fixture as a writer answer; its loop line ends as the writer's loop rule wants
    (tests/script/scripts.py LOOP_LINE): no full stop today, a full stop under p3i-voice-writer."""
    data = raw(path)
    loop_line = data["loop_line"].rstrip(".!?") + ("." if LOOP_LINE.endswith(".") else "")
    return {"template": data["template"], "hook": data["hook"], "loop_line": loop_line,
            "title": data["title"], "description": data["description"], "tags": data["tags"],
            "cast": copy.deepcopy(data["cast"]),
            "scenes": [{"narration": s["narration"], "on_screen_text": s["on_screen_text"],
                        "source_fact_ids": s["source_fact_ids"], **flat(s["visual"]["data"])}
                       for s in data["scenes"]]}


class Asked(FakeGemini):
    """Answers only the scene fields the schema asks for."""

    def __call__(self, model: str, prompt: str, schema: dict[str, Any], temperature: Any = None) -> Any:
        data = super().__call__(model, prompt, schema, temperature)
        fields = scene_item(schema)["properties"]
        return {**data, "scenes": [{k: v for k, v in s.items() if k in fields} for s in data["scenes"]]}


def ask_writer(monkeypatch: pytest.MonkeyPatch, data: dict[str, Any], path: Path = SAMPLE,
               ) -> tuple[Script, Asked]:
    fake = Asked(data)
    monkeypatch.setattr(gemini, "generate_json", fake)
    script = generate.write_script(source_for(raw(path)), raw(path)["id"], PUBLISH)
    assert len(fake.calls) == 1, "one writer call per script"
    assert validate.problems(script) == []
    return script, fake


def write(monkeypatch: pytest.MonkeyPatch, data: dict[str, Any], path: Path = SAMPLE) -> Script:
    return ask_writer(monkeypatch, data, path)[0]


def scene_item(schema: dict[str, Any]) -> dict[str, Any]:
    item: dict[str, Any] = schema["properties"]["scenes"]["items"]
    return item


def rules(monkeypatch: pytest.MonkeyPatch) -> str:
    """write_script's prompt without the facts."""
    return outside_block(ask_writer(monkeypatch, toon_answer())[1].calls[0][1])


def sentences(text: str) -> list[str]:
    return [s.lower() for s in re.split(r"(?<=[.:;])\s+", text)]


# --- write_script: a full answer ------------------------------------------------------------------

def test_acceptance(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both fixtures come back from one call with their cast and words, and pass validate."""
    for path in (SAMPLE, PAINT_DEMO):
        data = raw(path)
        script = write(monkeypatch, toon_answer(path), path)
        assert [m.model_dump() for m in script.cast] == data["cast"]
        assert [s.narration for s in script.scenes] == [s["narration"] for s in data["scenes"]]
    test_schema_asks_for_a_cast(monkeypatch)
    test_an_answer_without_a_cast_keeps_todays_shape(monkeypatch)


def test_schema_asks_for_a_cast(monkeypatch: pytest.MonkeyPatch) -> None:
    schema = ask_writer(monkeypatch, toon_answer())[1].calls[0][2]
    text = json.dumps(schema)
    assert "anyOf" not in text and "oneOf" not in text
    assert set(schema["properties"]) == WRITER_KEYS | {"cast"}
    assert "cast" in schema["required"]
    assert {"id", "prompt"} <= set(schema["properties"]["cast"]["items"]["properties"])
    item = set(scene_item(schema)["properties"])
    assert {"narration", "on_screen_text", "source_fact_ids"} <= item and not OLD_FIELDS & item


def says(text: str, about: str, phrase: str) -> bool:
    """A sentence about `about` holds `phrase`; a bare number also matches "Scene 4" or "40"."""
    return any(about in s and re.search(rf"\b{phrase}\b", s) for s in sentences(text))


def check_cast_rules(text: str) -> None:
    assert says(text, "cast", f"at most {c.CAST_MAX}")
    assert says(text, "cast prompt", f"at most {c.CAST_PROMPT_MAX_CHARS} characters")
    assert any("cast" in s and "letters" in s for s in sentences(text)), "no text or letters in a sprite"
    assert "overlay" not in text.lower() and "image prompt" not in text.lower(), "painted rules are gone"


def test_prompt_carries_the_cast_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch)
    check_cast_rules(text)
    assert says(text, "on_screen_text", f"at most {c.ON_SCREEN_TEXT_MAX_CHARS} characters")


def test_an_answer_without_a_cast_keeps_todays_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    script = write(monkeypatch, {**toon_answer(), "cast": []})
    assert script.cast == [] and all(s.visual.data == {} for s in script.scenes)
    install(monkeypatch, answer())
    plain = generate.write_script(SOURCE, "the-bloop", PUBLISH)
    assert plain.cast == [] and all(s.visual.data == {} for s in plain.scenes)


# --- cast cleaning in code -------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [
    {"id": "Giant Squid", "prompt": "a giant squid, side view", "kind": "character"},
    {"id": "squid", "prompt": "x" * (c.CAST_PROMPT_MAX_CHARS + 1), "kind": "character"},
    {"id": "squid", "prompt": "a squid from https://example.org", "kind": "character"},
    {"id": "squid", "prompt": "a squid\nside view", "kind": "character"},
], ids=["bad id", "long prompt", "url", "newline"])
def test_a_bad_cast_member_is_dropped(bad: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["cast"] = [bad if m["id"] == "squid" else m for m in data["cast"]]
    script = write(monkeypatch, data)
    assert [m.id for m in script.cast] == [m["id"] for m in raw()["cast"] if m["id"] != "squid"]


def test_a_repeated_cast_id_keeps_the_first(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["cast"].append({"id": "squid", "prompt": "a second squid, front view", "kind": "character"})
    assert [m.model_dump() for m in write(monkeypatch, data).cast] == raw()["cast"]


def test_cast_past_its_cap_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    assert len(data["cast"]) == c.CAST_MAX
    data["cast"].append({"id": "lighthouse", "prompt": "a tall lighthouse, side view", "kind": "object"})
    assert [m.model_dump() for m in write(monkeypatch, data).cast] == raw()["cast"]


def test_a_cast_with_no_usable_member_raises_after_one_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty cast is allowed until p3g-retire, but a cast the cleaning empties is a bad answer."""
    data = toon_answer()
    for item in data["cast"]:
        item["prompt"] += " from https://example.org"
    fake = Asked(data)
    monkeypatch.setattr(gemini, "generate_json", fake)
    with pytest.raises(GenerateError):
        generate.write_script(source_for(raw()), "sample-65s", PUBLISH)
    assert len(fake.calls) == 1
