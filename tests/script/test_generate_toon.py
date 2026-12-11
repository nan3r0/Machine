"""The writer fills a cast and a toon spec per scene in its one call (task p3g-writer; plan in
.harness/handoffs/p3g-toon-port-plan.md section 3, wave 3).

Contract:
- `write_script`: still exactly one `gemini.generate_json` call. The top-level writer keys are
  today's plus a required `cast` (items `{"id", "prompt"}`). Each scene item keeps narration,
  on_screen_text and source_fact_ids and gains the flat toon fields of TOON_FIELDS below: ground,
  particles, members (`{id, place, count, accent}`) and beats (`{cue, camera, subject, motion,
  frame}`) as enums from constants, counter_kind, counter_value, counter_label and counter_cue,
  grid_rows, grid_cols and grid_fill (0 means no grid), locate_place and locate_cue ("" means no
  locate). The old image, camera, motion, overlay, diagram and items fields are gone. No anyOf or
  oneOf anywhere. The answer becomes `Script.cast` and each scene's `visual.data` (a ToonScene).
- Anything validate would reject is dropped in code, never another call: a member outside the cast
  or with a bad field, a beat whose cue is not a word of its scene (validate's cue rule) or whose
  subject is not a member of the scene, members and beats past their caps (the first kept), a counter
  that fails (kind "none" then), a grid or locate that fails, cast members with a bad id or prompt,
  a repeated cast id, cast members no scene uses (no Flux call for an unused sprite) and cast members
  past CAST_MAX (with their members and beats). A scene left with no member or no beat, or with a
  ground or particles outside the enums, raises GenerateError after the one call (the batch retries).
- Until p3g-retire an answer with an empty or missing cast gives a script with no cast whose scenes have empty
  `visual.data`, judged by today's rules (the plan's "main stays green"; respec later gives it a cast).
- The prompt carries the spec rules: cues are words the scene says; counters and labels use only
  cited numbers and words; a theory beat shows only a theory the narration names (lessons
  2026-12-05); a label never repeats the headline (on_screen_text, at most ON_SCREEN_TEXT_MAX_CHARS);
  cast prompts name one subject with no text or letters; the caps CAST_MAX, TOON_MEMBERS_MAX,
  TOON_BEATS_MAX and CAST_PROMPT_MAX_CHARS.
- The prompt gives a scene count and a word count per scene (task p3g-writer-length): TARGET_SCENES
  scenes, whose per-scene counts (one for every scene, or one each) sum to TARGET_WORDS -
  HOOK_MAX_WORDS - LOOP_LINE_WORDS within TARGET_SCENES - 1 words. The numbers come from constants.
- `rewrite_line` keeps the cast and every spec; its prompt names the scene's cue words so the new line
  keeps them, and a line that loses one fails validate (GenerateError after one call).
- New `write_spec(script, source) -> Script` for p3g-respec: one call whose schema has top-level
  properties exactly `cast` and `scenes`, scene items exactly TOON_FIELDS. The prompt holds every
  scene's narration and on_screen_text, and the source facts in the one data block. The result
  equals `script` except `cast` and each scene's `visual.data`; the same cleaning applies; a scene
  count that differs, or a result validate rejects, raises GenerateError. The loop line rule is not
  applied (old scripts may end on a full stop). GeminiError propagates.
Prompt checks read the rules, not exact phrasing.
"""

import copy
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script, SourceFile, ToonScene
from pipeline.script import generate, validate
from pipeline.script.gemini import GeminiError
from pipeline.script.generate import GenerateError
from tests.script.test_generate import (
    PUBLISH,
    SOURCE,
    WRITER_KEYS,
    answer,
    data_block,
    install,
    outside_block,
)
from tests.script.test_validate_toon import PAINT_DEMO, ROOT, SAMPLE, raw

TOON_FIELDS = {"ground", "particles", "members", "beats", "counter_kind", "counter_value", "counter_label",
               "counter_cue", "grid_rows", "grid_cols", "grid_fill", "locate_place", "locate_cue"}
OLD_FIELDS = {"diagram", "items", "image", "camera", "motion",
              "overlay_kind", "overlay_label", "overlay_value"}
PAINTED = {SAMPLE: ROOT / "queue" / "approved" / "sample-65s.json",
           PAINT_DEMO: ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json"}


def source_for(data: dict[str, Any]) -> SourceFile:
    ids = sorted({i for item in data["scenes"] for i in item["source_fact_ids"]})
    return SourceFile.model_validate({"topic": data["topic"], "facts": [
        {"id": i, "text": f"Fact {i} of the case.", "url": f"https://example.org/{i}"} for i in ids]})


def flat(spec: dict[str, Any]) -> dict[str, Any]:
    """One scene's ToonScene data as the writer's flat fields."""
    locate = spec.get("locate") or {}
    return {"ground": spec["ground"], "particles": spec["particles"],
            "members": copy.deepcopy(spec["members"]), "beats": copy.deepcopy(spec["beats"]),
            "counter_kind": spec["counter_kind"], "counter_value": spec.get("counter_value", ""),
            "counter_label": spec.get("counter_label", ""), "counter_cue": spec.get("counter_cue", ""),
            "grid_rows": spec.get("grid_rows") or 0, "grid_cols": spec.get("grid_cols") or 0,
            "grid_fill": spec.get("grid_fill") or 0,
            "locate_place": locate.get("place", ""), "locate_cue": locate.get("cue", "")}


def toon_answer(path: Path = SAMPLE) -> dict[str, Any]:
    """The fixture as a writer answer; its loop line loses the full stop so write_script accepts it."""
    data = raw(path)
    return {"template": data["template"], "hook": data["hook"], "loop_line": data["loop_line"].rstrip(".!?"),
            "title": data["title"], "description": data["description"], "tags": data["tags"],
            "cast": copy.deepcopy(data["cast"]),
            "scenes": [{"narration": s["narration"], "on_screen_text": s["on_screen_text"],
                        "source_fact_ids": s["source_fact_ids"], **flat(s["visual"]["data"])}
                       for s in data["scenes"]]}


def parsed(path: Path) -> Script:
    """The script file as the strict model reads it (dates come as JSON strings)."""
    return Script.model_validate_json(path.read_text(encoding="utf-8"))


def specs(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [ToonScene.model_validate(s["visual"]["data"]).model_dump() for s in data["scenes"]]


def got(script: Script) -> list[dict[str, Any]]:
    return [ToonScene.model_validate(s.visual.data).model_dump() for s in script.scenes]


def write(monkeypatch: pytest.MonkeyPatch, data: dict[str, Any], path: Path = SAMPLE) -> Script:
    fake = install(monkeypatch, data)
    script = generate.write_script(source_for(raw(path)), raw(path)["id"], PUBLISH)
    assert len(fake.calls) == 1, "one writer call per script"
    assert validate.problems(script) == []
    return script


def scene_item(schema: dict[str, Any]) -> dict[str, Any]:
    item: dict[str, Any] = schema["properties"]["scenes"]["items"]
    return item


def rules(monkeypatch: pytest.MonkeyPatch) -> str:
    fake = install(monkeypatch, toon_answer())
    generate.write_script(source_for(raw()), "sample-65s", PUBLISH)
    return outside_block(fake.calls[0][1])


def sentences(text: str) -> list[str]:
    return [s.lower() for s in re.split(r"(?<=[.:;])\s+", text)]


# --- write_script: a full answer ------------------------------------------------------------------

def test_acceptance(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both fixtures come back from one call as their cast and specs, and pass validate."""
    for path in (SAMPLE, PAINT_DEMO):
        data = raw(path)
        script = write(monkeypatch, toon_answer(path), path)
        assert [m.model_dump() for m in script.cast] == data["cast"]
        assert got(script) == specs(data)
        assert [s.narration for s in script.scenes] == [s["narration"] for s in data["scenes"]]
    test_schema_asks_for_a_cast_and_flat_scene_specs(monkeypatch)
    test_an_answer_without_a_cast_keeps_todays_shape(monkeypatch)
    test_prompt_gives_a_word_budget_per_scene(monkeypatch)


def test_schema_asks_for_a_cast_and_flat_scene_specs(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, toon_answer())
    generate.write_script(source_for(raw()), "sample-65s", PUBLISH)
    schema = fake.calls[0][2]
    text = json.dumps(schema)
    assert "anyOf" not in text and "oneOf" not in text
    assert set(schema["properties"]) == WRITER_KEYS | {"cast"}
    assert "cast" in schema["required"]
    assert set(schema["properties"]["cast"]["items"]["properties"]) == {"id", "prompt"}
    item = scene_item(schema)["properties"]
    assert TOON_FIELDS <= set(item) and not OLD_FIELDS & set(item)
    assert item["ground"]["enum"] == list(c.TOON_GROUNDS)
    assert item["particles"]["enum"] == list(c.TOON_PARTICLES)
    assert item["counter_kind"]["enum"] == list(c.TOON_COUNTER_KINDS)
    member, beat = item["members"]["items"]["properties"], item["beats"]["items"]["properties"]
    assert set(member) == {"id", "place", "count", "accent"}
    assert member["place"]["enum"] == list(c.TOON_PLACES)
    assert set(beat) == {"cue", "camera", "subject", "motion", "frame"}
    assert beat["camera"]["enum"] == list(c.TOON_CAMERAS)
    assert beat["motion"]["enum"] == list(c.TOON_MOTIONS)
    assert beat["frame"]["enum"] == list(c.TOON_FRAMES)


def test_prompt_carries_the_spec_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch)
    lines = sentences(text)
    for cap in (c.CAST_MAX, c.TOON_MEMBERS_MAX, c.TOON_BEATS_MAX, c.CAST_PROMPT_MAX_CHARS,
                c.ON_SCREEN_TEXT_MAX_CHARS):
        assert str(cap) in text, cap
    assert any("cue" in s and "word" in s for s in lines), "cues are words the scene says"
    assert any("counter" in s and "cite" in s for s in lines), "counters use cited numbers"
    assert any("theory" in s and "narration" in s for s in lines), "a theory beat needs a named theory"
    assert any("label" in s and ("headline" in s or "on_screen_text" in s) for s in lines), "label rule"
    assert any("cast" in s and "letters" in s for s in lines), "no text or letters in a sprite"
    assert "overlay" not in text.lower() and "image prompt" not in text.lower(), "painted rules are gone"


def numbers(text: str) -> list[int]:
    return [int(n) for n in re.findall(r"(?<![\d,.])\d+(?![\d,.]\d)", text)]


def budget_fits(counts: list[int]) -> bool:
    """One count for every scene, or TARGET_SCENES counts in a row, sums to the scene budget."""
    budget = c.TARGET_WORDS - c.HOOK_MAX_WORDS - c.LOOP_LINE_WORDS
    runs = [sum(counts[i:i + c.TARGET_SCENES]) for i in range(len(counts) - c.TARGET_SCENES + 1)]
    totals = [n * c.TARGET_SCENES for n in counts] + runs
    return any(abs(total - budget) <= c.TARGET_SCENES - 1 for total in totals)


def test_prompt_gives_a_word_budget_per_scene(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bug: weekly-scripts run 48398431452 wrote 87 to 126 words against the 137 minimum."""
    lines = [s for s in sentences(rules(monkeypatch)) if "scene" in s]
    assert any(c.TARGET_SCENES in numbers(s) for s in lines), "the prompt names TARGET_SCENES scenes"
    counts = []
    for s in lines:
        if "word" in s:
            found = numbers(s)
            if c.TARGET_SCENES in found:
                found.remove(c.TARGET_SCENES)
            counts.append(found)
    assert any(budget_fits(found) for found in counts), "per-scene words sum to the scene budget"


def test_an_answer_without_a_cast_keeps_todays_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    script = write(monkeypatch, {**toon_answer(), "cast": []})
    assert script.cast == [] and all(s.visual.data == {} for s in script.scenes)
    install(monkeypatch, answer())
    plain = generate.write_script(SOURCE, "the-bloop", PUBLISH)
    assert plain.cast == [] and all(s.visual.data == {} for s in plain.scenes)


# --- write_script: cleaning in code ---------------------------------------------------------------

def beat(cue: str, subject: str, motion: str = "drift") -> dict[str, Any]:
    return {"cue": cue, "camera": "wide", "subject": subject, "motion": motion, "frame": "fact"}


def member(id_: str, place: str = "in_water", count: int = 1) -> dict[str, Any]:
    return {"id": id_, "place": place, "count": count, "accent": False}


def no_counter(spec: dict[str, Any]) -> None:
    for key in ("counter_value", "counter_label", "counter_cue"):
        spec.pop(key, None)
    spec["counter_kind"] = "none"


def no_grid(spec: dict[str, Any]) -> None:
    for key in ("grid_rows", "grid_cols", "grid_fill"):
        spec.pop(key, None)


Change = Callable[[dict[str, Any]], Any]
# (scene index, change to that scene's answer item, change to its expected spec)
DROPS: dict[str, tuple[int, Change, Change]] = {
    "cue not said": (2, lambda s: s["beats"].append(beat("dragon", "whale")), lambda e: None),
    "subject not in scene": (2, lambda s: s["beats"].append(beat("military", "ship")), lambda e: None),
    "bad motion": (2, lambda s: s["beats"].append(beat("military", "whale", "spin")), lambda e: None),
    "member outside cast": (3, lambda s: s["members"].append(member("lighthouse")), lambda e: None),
    "bad place": (3, lambda s: s["members"].append(member("whale", "orbit")), lambda e: None),
    "count zero": (3, lambda s: s["members"].append(member("whale", count=0)), lambda e: None),
    "count over": (3, lambda s: s["members"].append(member("whale", count=c.TOON_COUNT[1] + 1)),
                   lambda e: None),
    "fifth member": (2, lambda s: s["members"].append(member("ship", "on_water")), lambda e: None),
    "seventh beat": (2, lambda s: s["beats"].extend(copy.deepcopy(s["beats"][:3])),
                     lambda e: e["beats"].extend(copy.deepcopy(e["beats"][:2]))),
    "counter cue not said": (1, lambda s: s.update(counter_cue="999"), no_counter),
    "counter value not a number": (1, lambda s: s.update(counter_value="lots"), no_counter),
    "counter label too long": (1, lambda s: s.update(counter_label="x" * (c.VISUAL_LABEL_MAX_CHARS + 1)),
                               no_counter),
    "unknown place": (0, lambda s: s.update(locate_place="Atlantis"), lambda e: e.pop("locate")),
    "locate cue not said": (0, lambda s: s.update(locate_cue="dragon"), lambda e: e.pop("locate")),
    "grid overfull": (6, lambda s: s.update(grid_fill=101), no_grid),
    "grid too big": (6, lambda s: s.update(grid_rows=11), no_grid),
    "grid partial": (6, lambda s: s.update(grid_cols=0), no_grid),
}


@pytest.mark.parametrize("case", list(DROPS))
def test_a_field_validate_would_reject_is_dropped(case: str, monkeypatch: pytest.MonkeyPatch) -> None:
    index, change, expect = DROPS[case]
    data = toon_answer()
    change(data["scenes"][index])
    expected = specs(raw())
    spec = copy.deepcopy(raw()["scenes"][index]["visual"]["data"])
    expect(spec)
    expected[index] = ToonScene.model_validate(spec).model_dump()
    assert got(write(monkeypatch, data)) == expected


def without(data: dict[str, Any], cast_id: str) -> list[dict[str, Any]]:
    """The fixture's specs with every member and beat of `cast_id` removed."""
    out = []
    for item in data["scenes"]:
        spec = copy.deepcopy(item["visual"]["data"])
        spec["members"] = [m for m in spec["members"] if m["id"] != cast_id]
        spec["beats"] = [b for b in spec["beats"] if b["subject"] != cast_id]
        assert spec["members"] and spec["beats"], "fixture choice leaves a scene empty"
        out.append(ToonScene.model_validate(spec).model_dump())
    return out


@pytest.mark.parametrize("bad", [
    {"id": "Giant Squid", "prompt": "a giant squid, side view"},
    {"id": "squid", "prompt": "x" * (c.CAST_PROMPT_MAX_CHARS + 1)},
    {"id": "squid", "prompt": "a squid from https://example.org"},
    {"id": "squid", "prompt": "a squid\nside view"},
], ids=["bad id", "long prompt", "url", "newline"])
def test_a_bad_cast_member_goes_with_its_members_and_beats(bad: dict[str, Any],
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["cast"] = [bad if m["id"] == "squid" else m for m in data["cast"]]
    script = write(monkeypatch, data)
    assert [m.id for m in script.cast] == [m["id"] for m in raw()["cast"] if m["id"] != "squid"]
    assert got(script) == without(raw(), "squid")


def test_a_repeated_cast_id_keeps_the_first(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    data["cast"].append({"id": "squid", "prompt": "a second squid, front view"})
    script = write(monkeypatch, data)
    assert [m.model_dump() for m in script.cast] == raw()["cast"]


def test_a_cast_member_no_scene_uses_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    for item in data["scenes"]:
        item["members"] = [m for m in item["members"] if m["id"] != "squid"]
        item["beats"] = [b for b in item["beats"] if b["subject"] != "squid"]
    script = write(monkeypatch, data)
    assert "squid" not in [m.id for m in script.cast]
    assert got(script) == without(raw(), "squid")


def test_cast_past_its_cap_goes_with_its_members_and_beats(monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    assert len(data["cast"]) == c.CAST_MAX and len(data["scenes"][3]["members"]) < c.TOON_MEMBERS_MAX
    data["cast"].append({"id": "lighthouse", "prompt": "a tall lighthouse, side view"})
    data["scenes"][3]["members"].append(member("lighthouse", "horizon"))
    data["scenes"][3]["beats"].append(beat("answer", "lighthouse"))
    script = write(monkeypatch, data)
    assert [m.model_dump() for m in script.cast] == raw()["cast"]
    assert got(script) == specs(raw())


@pytest.mark.parametrize("change", [
    lambda s: s.update(beats=[beat("dragon", "ship")]),
    lambda s: s.update(members=[member("lighthouse")]),
    lambda s: s.update(ground="lab"),
    lambda s: s.update(particles="fireworks"),
], ids=["no beat left", "no member left", "bad ground", "bad particles"])
def test_an_unusable_scene_raises_after_one_call(change: Change, monkeypatch: pytest.MonkeyPatch) -> None:
    data = toon_answer()
    change(data["scenes"][3])
    fake = install(monkeypatch, data)
    with pytest.raises(GenerateError):
        generate.write_script(source_for(raw()), "sample-65s", PUBLISH)
    assert len(fake.calls) == 1


# --- rewrite_line ---------------------------------------------------------------------------------

LINE = ("It was strange. It was powerful. Hydrophones over 3,219 kilometres apart heard it. "
        "It earned a name. The Bloop.")


def test_rewrite_keeps_the_spec_and_names_the_cues(monkeypatch: pytest.MonkeyPatch) -> None:
    script = write(monkeypatch, toon_answer())
    fake = install(monkeypatch, {"narration": LINE})
    rewritten = generate.rewrite_line(script, 1, source_for(raw()), "more than is not in the fact")
    assert len(fake.calls) == 1
    prompt = fake.calls[0][1]
    for cue in ("strange", "powerful", "3,219", "Bloop"):
        assert cue in prompt, cue
    assert rewritten.scenes[1].narration == LINE
    assert rewritten.cast == script.cast and got(rewritten) == got(script)


def test_a_rewrite_that_loses_a_cue_raises_after_one_call(monkeypatch: pytest.MonkeyPatch) -> None:
    script = write(monkeypatch, toon_answer())
    fake = install(monkeypatch, {"narration": LINE.replace("The Bloop.", "A strange one.")})
    with pytest.raises(GenerateError):
        generate.rewrite_line(script, 1, source_for(raw()), "reason")
    assert len(fake.calls) == 1


# --- write_spec (for p3g-respec) ------------------------------------------------------------------

def spec_answer(path: Path) -> dict[str, Any]:
    data = toon_answer(path)
    return {"cast": data["cast"], "scenes": [{k: s[k] for k in TOON_FIELDS} for s in data["scenes"]]}


@pytest.mark.parametrize("path", [SAMPLE, PAINT_DEMO], ids=["sample-65s", "paint-demo"])
def test_write_spec_changes_only_cast_and_scene_data(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = parsed(PAINTED[path])
    assert before.cast == []
    source = source_for(raw(path))
    fake = install(monkeypatch, spec_answer(path))
    after = generate.write_spec(before, source)
    assert len(fake.calls) == 1
    _, prompt, schema, _ = fake.calls[0]
    assert set(schema["properties"]) == {"cast", "scenes"}
    assert set(scene_item(schema)["properties"]) == TOON_FIELDS
    for item in before.scenes:
        assert item.narration in prompt and item.on_screen_text in prompt
    assert all(fact.text in data_block(prompt) for fact in source.facts)
    assert after.model_dump() == parsed(path).model_dump()


def test_write_spec_cleans_like_the_writer(monkeypatch: pytest.MonkeyPatch) -> None:
    data = spec_answer(SAMPLE)
    data["scenes"][2]["beats"].append(beat("dragon", "whale"))
    install(monkeypatch, data)
    after = generate.write_spec(parsed(PAINTED[SAMPLE]), source_for(raw()))
    assert got(after) == specs(raw())


@pytest.mark.parametrize("bad", [
    lambda d: d.update(scenes=d["scenes"][:-1]),
    lambda d: d["scenes"][3].update(beats=[beat("dragon", "ship")]),
    lambda d: d.update(scenes="not a list"),
], ids=["scene count", "unusable scene", "bad type"])
def test_write_spec_rejects_after_one_call(bad: Change, monkeypatch: pytest.MonkeyPatch) -> None:
    data = spec_answer(SAMPLE)
    bad(data)
    fake = install(monkeypatch, data)
    with pytest.raises(GenerateError):
        generate.write_spec(parsed(PAINTED[SAMPLE]), source_for(raw()))
    assert len(fake.calls) == 1


def test_write_spec_lets_a_gemini_error_through(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, GeminiError("HTTP 503"))
    with pytest.raises(GeminiError):
        generate.write_spec(parsed(PAINTED[SAMPLE]), source_for(raw()))
