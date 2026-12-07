"""Diagram scene data in the weekly batch (task p3c-batch-images; .harness/handoffs/
p3c-replan-animation.md "Diagram scenes", p3-plan D4, owner G6 2026-12-01: no "title" kind).

Contract:
- Exact check: after any rewrite, every diagram label and value goes through `exact.unsupported`
  unchanged, against the texts of the facts that scene cites, with the overlay value matching
  ("3219" matches "3,219", "95%" matches "95 percent"). No Gemini call.
- A miss drops the scene's whole diagram (`diagram` and `items`), so the scene shows its statement
  large instead (owner 2026-12-03; it held the previous diagram before). The one exception: on a
  steps diagram, whose values are optional, a value miss drops every value of that diagram and
  keeps the labels. With "title" gone there is no kind to fall back to.
- All diagram misses of one script make one Flag (scene None) naming each scene and missing token,
  clipped to REASON_MAX_CHARS, so the PR body stays bounded (one Flag per scene would not fit).
- No flag for a diagram script without diagrams: it falls back to the flat sets (re-plan "Routing").
- PR body: each scene shows its diagram kind and every item's label and value as code spans.
- The body at every cap, SCRIPTS_PER_BATCH diagram scripts with every flag, stays under PR_BODY_MAX_CHARS.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Flag, Script
from pipeline.script import batch
from tests.script.test_batch import capped_script, capped_source, outside_code
from tests.script.test_batch_visuals import SOURCE, flag_lines, painted, run_one, scene_block


def diagram(kind: str, *pairs: tuple[str, str]) -> dict[str, Any]:
    return {"diagram": kind, "items": [{"label": label, "value": value} for label, value in pairs]}


# Scene i cites fact 101 + i of SOURCE: 3,219 km; 95 percent; 72 seconds; then "case k closed in 190k".
MATCHING = {
    0: diagram("counter", ("between the posts", "3219")),
    1: diagram("percent", ("still unexplored", "95%")),
    2: diagram("steps", ("a call", ""), ("the loudest", "")),
    3: diagram("compare", ("case", "4"), ("closed in", "1904")),
    4: diagram("steps", ("case", "5"), ("closed in", "1905")),
}


def chart(datas: dict[int, dict[str, Any]]) -> Script:
    return painted(datas, template="chart")


def test_matching_diagrams_pass_unflagged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, fake = run_one(tmp_path, monkeypatch, chart(MATCHING))
    assert "## Flags" not in dirs.body(), flag_lines(dirs.body())
    written = [s.visual.data for s in dirs.written()["case-01"].scenes]
    assert written[:5] == [MATCHING[i] for i in range(5)]
    assert [kind for _, _, kind in fake.calls] == ["check"]


STEPS_WITHOUT_VALUES = diagram("steps", ("case", ""), ("closed in", ""))


@pytest.mark.parametrize(("index", "data", "token", "kept"), [
    (0, diagram("counter", ("between the posts", "3220")), "3220", {}),
    (1, diagram("percent", ("the Bloop deep", "95%")), "bloop", {}),
    (2, diagram("counter", ("posts apart", "3219")), "3219", {}),
    (3, diagram("compare", ("case", "4"), ("closed in", "1905")), "1905", {}),
    (2, diagram("steps", ("the Navy call", ""), ("the loudest", "")), "navy", {}),
    (4, diagram("steps", ("case", "5"), ("closed in", "1906")), "1906", STEPS_WITHOUT_VALUES),
], ids=["wrong counter value", "unknown name in a label", "number the scene does not cite",
        "one compare value wrong", "steps label miss", "steps value miss keeps the labels"])
def test_a_diagram_miss_is_flagged_and_dropped(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, index: int,
        data: dict[str, Any], token: str, kept: dict[str, Any]) -> None:
    datas = {**MATCHING, index: data}
    dirs, fake = run_one(tmp_path, monkeypatch, chart(datas))
    [line] = flag_lines(dirs.body())
    assert f"scene {index + 1}" in line and token in line.lower(), line
    written = [s.visual.data for s in dirs.written()["case-01"].scenes]
    assert written[index] == kept
    assert [written[i] for i in range(5) if i != index] == [datas[i] for i in range(5) if i != index]
    assert [kind for _, _, kind in fake.calls] == ["check"], "no Gemini call for a diagram"


def test_misses_in_several_scenes_make_one_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    datas = {**MATCHING, 0: diagram("counter", ("between the posts", "3220")),
             3: diagram("compare", ("case", "4"), ("closed in", "1905"))}
    dirs, _ = run_one(tmp_path, monkeypatch, chart(datas))
    [line] = flag_lines(dirs.body())
    assert "scene 1" in line and "scene 4" in line, line
    written = [s.visual.data for s in dirs.written()["case-01"].scenes]
    assert written[0] == {} and written[3] == {}


def test_a_diagram_script_without_diagrams_is_not_flagged(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, _ = run_one(tmp_path, monkeypatch, chart({}))
    assert flag_lines(dirs.body()) == []


# No label, value or kind here appears in the plain-text fact lines of its scene block.
SHOWN = {
    0: diagram("counter", ("between the posts", "3219")),
    1: diagram("steps", ("a call", ""), ("the loudest", "")),
    2: diagram("compare", ("slowest", "27"), ("fastest", "58")),
    3: diagram("percent", ("cases solved", "40%")),
}


def test_body_shows_each_diagram_as_code_spans() -> None:
    body = batch.pr_body([(chart(SHOWN), SOURCE)], [], [], exhausted=False)
    for index, data in SHOWN.items():
        block = scene_block(body, index + 1)
        hidden = outside_code(block)
        texts = [data["diagram"]] + [t for item in data["items"] for t in (item["label"], item["value"]) if t]
        for text in texts:
            assert text in block and text not in hidden, (index, text)


def test_model_text_in_a_diagram_cannot_escape_its_code_span() -> None:
    evil = diagram("steps", ("@someone [x](evil) ``", "`@someone"), ("<b>bold</b>", "``"))
    body = batch.pr_body([(chart({0: evil}), SOURCE)], [], [], exhausted=False)
    visible = outside_code(body)
    for token in ("@someone", "[x](", "<b>"):
        assert token not in visible, token


def capped_diagram(n: int) -> Script:
    """capped_script turned into a diagram video at every cap: SCENES_MAX steps scenes of
    DIAGRAM_ITEMS["steps"][1] items (the most items a script can hold), whose labels and values sum
    to DIAGRAM_TEXT_MAX_CHARS, so the statements are blank (they share that cap since 2026-12-03; the
    body with statements is built in tests/script/test_statement_check.py)."""
    data = json.loads(capped_script(n, capped_source(n)).model_dump_json())
    steps = c.DIAGRAM_ITEMS["steps"][1]
    count = c.SCENES_MAX * steps
    each = c.DIAGRAM_TEXT_MAX_CHARS // count
    assert each >= 2 and each * count == c.DIAGRAM_TEXT_MAX_CHARS
    label = each // 2
    for i, scene_ in enumerate(data["scenes"]):
        items = [{"label": f"{n}{i}{k}".ljust(label, "l"), "value": "9" * (each - label)}
                 for k in range(steps)]
        scene_["visual"] = {"type": "chart", "data": {"diagram": "steps", "items": items}}
        scene_["on_screen_text"] = ""
    return Script.model_validate_json(json.dumps({**data, "template": "chart"}))


def test_real_body_at_every_cap_fits() -> None:
    """Every flag a diagram script can carry: a narration flag on each scene, a hook, a loop line
    and the one diagram flag, each of REASON_MAX_CHARS."""
    written = [(capped_diagram(n), capped_source(n)) for n in range(1, c.SCRIPTS_PER_BATCH + 1)]
    reason = "r" * c.REASON_MAX_CHARS
    flags = [Flag(script_id=s.id, scene=i, reason=reason) for s, _ in written for i in range(c.SCENES_MAX)]
    flags += [Flag(script_id=s.id, scene=None, reason=f"{label}: {reason}")
              for s, _ in written for label in ("hook", "loop line", "diagrams")]
    body = batch.pr_body(written, flags, [], exhausted=False)
    assert len(body) <= c.PR_BODY_MAX_CHARS, len(body)
    for script, _ in written:
        for scene_ in script.scenes:
            for item in scene_.visual.data["items"]:
                assert item["label"] in body


def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "match").mkdir()
    test_matching_diagrams_pass_unflagged(tmp_path / "match", monkeypatch)
    (tmp_path / "miss").mkdir()
    wrong = diagram("counter", ("between the posts", "3220"))
    test_a_diagram_miss_is_flagged_and_dropped(tmp_path / "miss", monkeypatch, 0, wrong, "3220", {})
    (tmp_path / "steps").mkdir()
    steps = diagram("steps", ("case", "5"), ("closed in", "1906"))
    test_a_diagram_miss_is_flagged_and_dropped(tmp_path / "steps", monkeypatch, 4, steps, "1906",
                                               STEPS_WITHOUT_VALUES)
    (tmp_path / "two").mkdir()
    test_misses_in_several_scenes_make_one_flag(tmp_path / "two", monkeypatch)
    test_body_shows_each_diagram_as_code_spans()
    test_real_body_at_every_cap_fits()
