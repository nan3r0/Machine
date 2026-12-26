"""Toon scripts in the weekly batch (task p3g-batch; plan in .harness/handoffs/p3g-toon-port-plan.md
section 3, wave 3).

From Phase 3h new scripts have a cast and empty visual.data (p3h-writer-slim), so only the respec
dispatch still brings specs here: it uses the same check and the same body until p3h-retire.

Contract, for a script with a cast and toon specs (a toon script, whatever its template):
- Exact check, no Gemini call: after any rewrite, each scene's counter label and value, its grid
  fill (as a number) and its locate place go through `exact.unsupported` unchanged against the texts
  of the facts that scene cites, with the same matching as overlays ("95" matches "95 percent").
  The locate place is matched as a name: both sides lower-cased, every run of characters that is
  not a letter or digit read as one space, the place must appear as whole words in one cited fact
  ("Chile" does not match "Chilean"; exact.unsupported skips a capitalised first word). A
  counter miss drops the counter (counter_kind "none", the other counter fields empty), a grid miss
  drops the grid, a locate miss drops the locate; members and beats always stay. The numbers of the
  scene's on_screen_text (the headline every toon scene draws) are checked too: a miss keeps the
  text. All misses of one scene are one Flag for that scene naming the missing tokens.
- No "image prompts" paintings flag (a toon script has no paintings by design). A script without a
  cast keeps today's rules (tests/script/test_batch_visuals.py) until p3g-retire.
- A missing sprite is paint's flag (owner T2), not the batch's.
- PR body, per toon script: the cast, each member's id and prompt as code spans (Flux draws the
  prompt, so the owner reads it); under each scene's narration a "Text: " line with its
  on_screen_text, and one compact spec line holding, as code spans, the ground, each member id, each
  beat cue, the counter (kind, value, label), the locate place and the grid (rows, cols, fill) when
  set. Every model string stays inside a code span (security review of p2-batch).
- 4 toon scripts with every field at its cap and every flag a toon script can carry stay under
  PR_BODY_MAX_CHARS. Room is tight: the reference build ("Cast:" then "- `id` `prompt`" lines, and
  "Spec: `water` `buoy/ship` `signal vessels` `percent 95% label` `place` `10x10 95`", one compact
  code span per part) measured 59,148 of 60,000, so camera, motion, member places and counts stay
  out of the body (they are in the queue JSON in the same PR).
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from pipeline import constants as c
from pipeline.schema import Flag, Script, SourceFile, ToonScene
from pipeline.script import batch, gemini, generate
from tests.script.scripts import FILLER, make_script
from tests.script.test_batch import (
    RUN_DATE,
    Dirs,
    FakeGemini,
    capped_script,
    capped_source,
    outside_code,
    slug,
)
from tests.script.test_batch_visuals import scene_block

FACTS = [
    "The two listening posts in the South Pacific Ocean stood 3,219 kilometres apart.",
    "About 95 percent of the deep ocean is still unexplored.",
    "The sound was later traced to Antarctica, not to Chilean waters.",
    *[f"Records kept by Harbor Office show case {k} closed in {1900 + k}." for k in range(4, 8)],
]
SOURCE = SourceFile.model_validate({"topic": "Mystery number 1", "facts": [
    {"id": 101 + i, "text": text, "url": f"https://example.org/{i}"} for i, text in enumerate(FACTS)]})
CAST = [{"id": "buoy", "prompt": "a yellow ocean buoy, side view", "kind": "object"},
        {"id": "ship", "prompt": "a small research ship, side view", "kind": "object"}]
BASE: dict[str, Any] = {
    "ground": "water", "particles": "ripples",
    "members": [{"id": "buoy", "place": "on_water", "count": 1, "accent": False},
                {"id": "ship", "place": "on_water", "count": 1, "accent": True}],
    "beats": [{"cue": "signal", "camera": "wide", "subject": "buoy", "motion": "bob", "frame": "fact"},
              {"cue": "vessels", "camera": "detail", "subject": "ship", "motion": "drift", "frame": "fact"}],
    "counter_kind": "none",
}
MATCHING = {
    0: {**BASE, "counter_kind": "counter", "counter_value": "3219", "counter_label": "between the posts",
        "counter_cue": "signal", "locate": {"place": "south pacific ocean", "cue": "ocean"}},
    1: {**BASE, "counter_kind": "percent", "counter_value": "95%", "counter_label": "still unexplored",
        "counter_cue": "signal", "grid_rows": 10, "grid_cols": 10, "grid_fill": 95},
    2: {**BASE, "locate": {"place": "Antarctica", "cue": "ocean"}},
}


def toon(datas: dict[int, dict[str, Any]], script_id: str = "case-01", headline: str = "the sound") -> Script:
    """7 FILLER scenes, scene i citing fact 101 + i, each with BASE or `datas[i]` as its data."""
    scenes = [{"narration": FILLER, "on_screen_text": headline, "source_fact_ids": [101 + i],
               "visual": {"type": "story", "data": copy.deepcopy(datas.get(i, BASE))}} for i in range(7)]
    script = make_script(id=script_id, topic=SOURCE.topic, template="story", scenes=scenes, cast=CAST)
    for item in script.scenes:
        ToonScene.model_validate(item.visual.data)
    return script


def run_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: Script) -> tuple[Dirs, FakeGemini]:
    """One source; the writer is replaced so the batch gets `script` as written."""
    dirs = Dirs(tmp_path)
    (dirs.sources / f"{slug(1)}.yaml").write_text(yaml.safe_dump(SOURCE.model_dump()), encoding="utf-8")
    fake = FakeGemini({slug(1): SOURCE})
    monkeypatch.setattr(gemini, "generate_json", fake)
    monkeypatch.setattr(generate, "write_script", lambda source, script_id, publish_after: script)
    assert batch.run(dirs.sources, dirs.queue, dirs.out, RUN_DATE) == 0
    return dirs, fake


def flag_lines(body: str) -> list[str]:
    return [line for line in body.splitlines() if line.startswith(f"- {slug(1)}")]


def specs(script: Script) -> list[dict[str, Any]]:
    return [ToonScene.model_validate(item.visual.data).model_dump() for item in script.scenes]


def expected(datas: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    return [ToonScene.model_validate(datas.get(i, BASE)).model_dump() for i in range(7)]


def no_counter(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if not k.startswith("counter_")} | {"counter_kind": "none"}


def no_grid(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if not k.startswith("grid_")}


def no_locate(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if k != "locate"}


# --- exact check ----------------------------------------------------------------------------------

def test_matching_specs_pass_unflagged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Separators, "%" against "percent", a bare grid fill and a place name all match."""
    dirs, fake = run_one(tmp_path, monkeypatch, toon(MATCHING))
    assert "## Flags" not in dirs.body(), flag_lines(dirs.body())
    written = dirs.written()[slug(1)]
    assert specs(written) == expected(MATCHING)
    assert [m.model_dump() for m in written.cast] == CAST
    assert [kind for _, _, kind in fake.calls] == ["check"]


MISSES: dict[str, tuple[int, dict[str, Any], str, Any]] = {
    "counter value": (1, {"counter_value": "96%"}, "96", no_counter),
    "counter label name": (1, {"counter_label": "the Bloop deep"}, "bloop", no_counter),
    "counter fact not cited": (2, {**MATCHING[0], "locate": None}, "3219", no_counter),
    "grid fill": (1, {"grid_fill": 96}, "96", no_grid),
    "locate place": (2, {"locate": {"place": "Chile", "cue": "ocean"}}, "chile", no_locate),
}


@pytest.mark.parametrize("case", list(MISSES))
def test_a_spec_miss_is_flagged_and_dropped(case: str, tmp_path: Path,
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    index, change, token, drop = MISSES[case]
    data = {k: v for k, v in {**MATCHING.get(index, BASE), **change}.items() if v is not None}
    datas = {**MATCHING, index: data}
    dirs, fake = run_one(tmp_path, monkeypatch, toon(datas))
    [line] = flag_lines(dirs.body())
    assert f"scene {index + 1}" in line and token in line.lower(), line
    want = expected(datas)
    want[index] = ToonScene.model_validate(drop(data)).model_dump()
    assert specs(dirs.written()[slug(1)]) == want, "only the missing part goes; members and beats stay"
    assert [kind for _, _, kind in fake.calls] == ["check"], "no Gemini call for a spec"


def test_one_flag_per_scene_names_every_miss(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = {**MATCHING[1], "counter_value": "96%", "grid_fill": 97}
    dirs, _ = run_one(tmp_path, monkeypatch, toon({**MATCHING, 1: data}))
    [line] = flag_lines(dirs.body())
    assert "scene 2" in line and "96" in line and "97" in line, line
    written = specs(dirs.written()[slug(1)])[1]
    assert written["counter_kind"] == "none" and written["grid_fill"] is None


def test_a_headline_number_miss_is_flagged_and_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, _ = run_one(tmp_path, monkeypatch, toon(MATCHING, headline="4,000 km apart"))
    lines = flag_lines(dirs.body())
    assert len(lines) == 7 and all("4000" in line.replace(",", "") for line in lines), lines
    assert all(s.on_screen_text == "4,000 km apart" for s in dirs.written()[slug(1)].scenes)
    assert specs(dirs.written()[slug(1)]) == expected(MATCHING)


def test_a_toon_script_gets_no_paintings_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, _ = run_one(tmp_path, monkeypatch, toon({}))
    assert flag_lines(dirs.body()) == []


# --- PR body --------------------------------------------------------------------------------------

def spec_line(block: str, data: dict[str, Any]) -> str:
    """The one line of a scene block, narration aside, that holds every beat cue as a code span."""
    found = [line for line in block.splitlines() if not line.startswith("Scene ")
             and all(b["cue"] in line and b["cue"] not in outside_code(line) for b in data["beats"])]
    assert len(found) == 1, block
    return found[0]


def test_body_shows_the_cast_and_one_spec_line_per_scene() -> None:
    body = batch.pr_body([(toon(MATCHING), SOURCE)], [], [], exhausted=False)
    for member in CAST:
        for text in (member["id"], member["prompt"]):
            assert text in body and text not in outside_code(body), text
    for index, data in MATCHING.items():
        block = scene_block(body, index + 1)
        assert any(line.startswith("Text: ") and "the sound" in line for line in block.splitlines())
        line = spec_line(block, data)
        texts = [data["ground"], *(m["id"] for m in data["members"])]
        if data["counter_kind"] != "none":
            texts += [data["counter_kind"], data["counter_value"], data["counter_label"]]
        if data.get("locate"):
            texts.append(data["locate"]["place"])
        if data.get("grid_rows"):
            texts += [str(data["grid_rows"]), str(data["grid_cols"]), str(data["grid_fill"])]
        for text in texts:
            assert text in line and text not in outside_code(line), (index, text)


def test_model_text_in_a_spec_cannot_escape_its_code_span() -> None:
    data = json.loads(toon(MATCHING).model_dump_json())
    data["cast"][0]["prompt"] = "@someone [x](evil) ``"
    first = data["scenes"][0]["visual"]["data"]
    first["beats"][0]["cue"] = "`@someone"
    first["counter_label"] = "[x](evil) @someone"
    first["locate"]["place"] = "@someone`"
    body = batch.pr_body([(Script.model_validate_json(json.dumps(data)), SOURCE)], [], [], exhausted=False)
    visible = outside_code(body)
    assert "@someone" in body and "[x](" in body, "the spec text is shown, inside code"
    for token in ("@someone", "[x]("):
        assert token not in visible, token


def capped_toon(n: int, src: SourceFile) -> Script:
    """capped_script as a toon script with every spec field at its cap: CAST_MAX members with ids of
    CAST_ID_MAX_CHARS and prompts of CAST_PROMPT_MAX_CHARS, on_screen_text of ON_SCREEN_TEXT_MAX_CHARS,
    and per scene TOON_MEMBERS_MAX members, TOON_BEATS_MAX beats with cues of TOON_CUE_MAX_CHARS, a
    counter at the value and label caps, a locate place of TOON_PLACE_MAX_CHARS and a full grid."""
    data = json.loads(capped_script(n, src).model_dump_json())
    ids = [f"{chr(97 + k)}" * c.CAST_ID_MAX_CHARS for k in range(c.CAST_MAX)]
    data["cast"] = [{"id": i, "prompt": f"{n}" + "p" * (c.CAST_PROMPT_MAX_CHARS - 1), "kind": "character"}
                    for i in ids]
    longest = {key: max(values, key=len) for key, values in (
        ("ground", c.TOON_GROUNDS), ("particles", c.TOON_PARTICLES), ("place", c.TOON_PLACES),
        ("camera", c.TOON_CAMERAS), ("motion", c.TOON_MOTIONS), ("frame", c.TOON_FRAMES))}
    members = ids[:c.TOON_MEMBERS_MAX]
    for k, item in enumerate(data["scenes"]):
        item["on_screen_text"] = f"{k}" + "o" * (c.ON_SCREEN_TEXT_MAX_CHARS - 1)
        item["visual"]["data"] = {
            "ground": longest["ground"], "particles": longest["particles"],
            "members": [{"id": i, "place": longest["place"], "count": c.TOON_COUNT[1], "accent": False}
                        for i in members],
            "beats": [{"cue": f"{b}" + "c" * (c.TOON_CUE_MAX_CHARS - 1), "camera": longest["camera"],
                       "subject": members[b % len(members)], "motion": longest["motion"],
                       "frame": longest["frame"]} for b in range(c.TOON_BEATS_MAX)],
            "counter_kind": "percent", "counter_value": "9" * c.VISUAL_VALUE_MAX_CHARS,
            "counter_label": f"{k}" + "l" * (c.VISUAL_LABEL_MAX_CHARS - 1),
            "counter_cue": "c" * c.TOON_CUE_MAX_CHARS,
            "locate": {"place": "x" * c.TOON_PLACE_MAX_CHARS, "cue": "c" * c.TOON_CUE_MAX_CHARS},
            "grid_rows": 10, "grid_cols": 10, "grid_fill": c.TOON_GRID_CELLS_MAX,
        }
    return Script.model_validate_json(json.dumps(data))


def test_real_body_at_every_cap_fits() -> None:
    """Every flag a toon script can carry: a narration flag and a spec flag on each scene, a hook and
    a loop line exact miss and the hook word cap (batch.run), each of REASON_MAX_CHARS."""
    written = [(capped_toon(n, src), src) for n in range(1, c.SCRIPTS_PER_BATCH + 1)
               for src in [capped_source(n)]]
    reason = "r" * c.REASON_MAX_CHARS
    flags = [Flag(script_id=s.id, scene=i, reason=reason)
             for s, _ in written for _ in range(2) for i in range(c.SCENES_MAX)]
    flags += [Flag(script_id=s.id, scene=None, reason=f"{label}: {reason}")
              for s, _ in written for label in ("hook", "loop line", "hook cap")]
    body = batch.pr_body(written, flags, [], exhausted=False)
    assert len(body) <= c.PR_BODY_MAX_CHARS, len(body)
    for script, _ in written:
        assert all(member.prompt in body for member in script.cast)
        for item in script.scenes:
            data = item.visual.data
            assert data["counter_label"] in body and item.on_screen_text in body
            assert all(b["cue"] in body for b in data["beats"])


def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "match").mkdir()
    test_matching_specs_pass_unflagged(tmp_path / "match", monkeypatch)
    (tmp_path / "miss").mkdir()
    test_a_spec_miss_is_flagged_and_dropped("counter value", tmp_path / "miss", monkeypatch)
    (tmp_path / "few").mkdir()
    test_a_toon_script_gets_no_paintings_flag(tmp_path / "few", monkeypatch)
    test_body_shows_the_cast_and_one_spec_line_per_scene()
    test_real_body_at_every_cap_fits()
