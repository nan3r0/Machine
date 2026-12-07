"""Painted scene data in the weekly batch (task p3c-batch-images; .harness/handoffs/p3c-plan.md
"Script writer", p3-plan D4, p3c-contracts-script handoff "PR body").

Contract:
- Overlay exact check: after any rewrite, each overlay's label and value go through
  `exact.unsupported` unchanged, against the texts of the facts that scene cites. That is the value
  matching rule: "3219" matches a fact's "3,219", "95%" matches "95 percent", "72" matches
  "72 seconds". A miss is one Flag for that scene naming the missing token, and the overlay is
  dropped from the written script; the scene keeps its image, camera and motion. No Gemini call.
- A PAINTED_TEMPLATES script with fewer than IMAGES_PER_VIDEO[0] image prompts (none included)
  gets one Flag with scene None that names IMAGES_PER_VIDEO[0]. A "chart" or "steps" script never does.
- PR body: each scene shows its camera, its motion layer and its overlay (kind, label, value) as
  same-line code spans. Image prompt text is not in the body: 8 prompts of IMAGE_PROMPT_MAX_CHARS
  for 7 scripts cannot fit PR_BODY_MAX_CHARS, and the prompts are in the committed queue JSON next
  to the paintings in the same PR (owner item in the p3c-contracts-script handoff).
- The body at every cap, visuals and the new flags included, stays under PR_BODY_MAX_CHARS.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from pipeline import constants as c
from pipeline.schema import Flag, Script, SourceFile
from pipeline.script import batch, gemini, generate
from tests.script.scripts import FILLER, make_script, scene
from tests.script.test_batch import (
    RUN_DATE,
    Dirs,
    FakeGemini,
    capped_script,
    capped_source,
    outside_code,
    slug,
)

PROMPT = "Deep below the same dark swell, a thin cable descending into blue darkness, empty dark water"
FACTS = [
    "The two listening posts stood 3,219 kilometres apart.",
    "About 95 percent of the deep ocean is still unexplored.",
    "The loudest call lasted 72 seconds.",
    *[f"Records kept by Harbor Office show case {k} closed in {1900 + k}." for k in range(4, 8)],
]
SOURCE = SourceFile.model_validate({"topic": "Mystery number 1", "facts": [
    {"id": 101 + i, "text": text, "url": f"https://example.org/{i}"} for i, text in enumerate(FACTS)]})
MATCHING = {
    0: {"image": PROMPT, "camera": "pan_left", "motion": "bubbles",
        "overlay": {"kind": "counter", "label": "between the posts", "value": "3219"}},
    1: {"image": PROMPT, "overlay": {"kind": "percent", "label": "still unexplored", "value": "95%"}},
    2: {"image": PROMPT, "overlay": {"kind": "timer", "label": "the loudest call", "value": "72"}},
    3: {"image": PROMPT, "camera": "still"},
}


def painted(datas: dict[int, dict[str, Any]], template: str = "story", script_id: str = "case-01") -> Script:
    """7 FILLER scenes, scene i citing fact 101 + i, with `datas[i]` as scene i's data."""
    scenes = [scene(FILLER, [101 + i], template) for i in range(7)]
    for i, data in datas.items():
        scenes[i] = {**scenes[i], "visual": {"type": template, "data": data}}
    return make_script(id=script_id, topic=SOURCE.topic, template=template, scenes=scenes)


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


def scene_block(body: str, number: int) -> str:
    """From "Scene <number>:" to the next scene or the loop line."""
    start = body.index(f"Scene {number}:")
    end = re.search(r"^(Scene \d+:|Loop line:)", body[start + 1:], re.MULTILINE)
    assert end
    return body[start:start + 1 + end.start()]


def test_matching_overlays_pass_unflagged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The value-matching rule: separators, "%" against "percent" and bare seconds all match."""
    dirs, fake = run_one(tmp_path, monkeypatch, painted(MATCHING))
    assert "## Flags" not in dirs.body(), flag_lines(dirs.body())
    written = dirs.written()[slug(1)]
    assert [s.visual.data for s in written.scenes[:4]] == [MATCHING[i] for i in range(4)]
    assert [kind for _, _, kind in fake.calls] == ["check"]


@pytest.mark.parametrize(("index", "overlay", "token"), [
    (1, {"kind": "percent", "label": "still unexplored", "value": "96%"}, "96"),
    (0, {"kind": "timer", "label": "the loudest call", "value": "72"}, "72"),
    (1, {"kind": "percent", "label": "the Bloop deep", "value": "95%"}, "bloop"),
    (2, {"kind": "counter", "label": "posts apart", "value": "3219 km"}, "3219"),
], ids=["wrong value", "fact not cited by the scene", "unknown name in the label", "uncited number"])
def test_an_overlay_miss_is_flagged_and_dropped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                index: int, overlay: dict[str, str], token: str) -> None:
    datas = {**MATCHING, index: {**MATCHING[index], "overlay": overlay}}
    dirs, fake = run_one(tmp_path, monkeypatch, painted(datas))
    [line] = flag_lines(dirs.body())
    assert f"scene {index + 1}" in line and token in line.lower(), line
    written = [s.visual.data for s in dirs.written()[slug(1)].scenes]
    expected = {k: v for k, v in datas[index].items() if k != "overlay"}
    assert written[index] == expected, "the overlay goes; image, camera and motion stay"
    assert [written[i] for i in range(4) if i != index] == [datas[i] for i in range(4) if i != index]
    assert [kind for _, _, kind in fake.calls] == ["check"], "no Gemini call for an overlay"


@pytest.mark.parametrize(("template", "images", "flagged"), [
    ("story", c.IMAGES_PER_VIDEO[0] - 1, True),
    ("story", 0, True),
    ("map", 1, True),
    ("story", c.IMAGES_PER_VIDEO[0], False),
    ("map", 7, False),
    ("steps", 0, False),
    ("chart", 0, False),
])
def test_fewer_paintings_are_flagged_for_painted_scripts_only(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, template: str, images: int, flagged: bool) -> None:
    script = painted({i: {"image": PROMPT} for i in range(images)}, template)
    dirs, _ = run_one(tmp_path, monkeypatch, script)
    lines = flag_lines(dirs.body())
    if not flagged:
        assert lines == []
        return
    [line] = lines
    assert "scene" not in line.split("`")[0] and str(c.IMAGES_PER_VIDEO[0]) in line, line


def test_body_shows_camera_motion_and_overlay_but_not_the_prompt() -> None:
    script = painted(MATCHING)
    body = batch.pr_body([(script, SOURCE)], [], [], exhausted=False)
    assert PROMPT not in body, "prompts are in the queue JSON, not the body"
    first = scene_block(body, 1)
    for text in ("pan_left", "bubbles", "counter", "between the posts", "3219"):
        assert text in first and text not in outside_code(first), text
    assert "still" in scene_block(body, 4) and "still" not in outside_code(scene_block(body, 4))
    for number, data in MATCHING.items():
        if "overlay" in data:
            overlay = data["overlay"]
            [line] = [ln for ln in scene_block(body, number + 1).splitlines()
                      if overlay["label"] in ln and overlay["label"] not in outside_code(ln)]
            assert overlay["kind"] in line and overlay["value"] in line, "one overlay on one line"


def test_model_text_in_an_overlay_cannot_escape_its_code_span() -> None:
    evil = {"image": PROMPT,
            "overlay": {"kind": "counter", "label": "@someone [x](evil) ``", "value": "`@someone"}}
    body = batch.pr_body([(painted({0: evil}), SOURCE)], [], [], exhausted=False)
    visible = outside_code(body)
    for token in ("@someone", "[x]("):
        assert token not in visible, token


def capped_painted(n: int, src: SourceFile) -> Script:
    """capped_script with every visual field at its cap: SCENES_MAX scenes with the longest camera
    and motion names, IMAGES_PER_VIDEO[1] prompts of IMAGE_PROMPT_MAX_CHARS and
    VISUAL_DATA_SCENES_MAX overlays with the longest kind, label and value."""
    data = json.loads(capped_script(n, src).model_dump_json())
    camera = max(c.CAMERA_MOVES, key=len)
    motion = max(c.MOTION_LAYERS, key=len)
    kind = max(c.OVERLAY_KINDS, key=len)
    for i, scene_ in enumerate(data["scenes"]):
        visual: dict[str, Any] = {"camera": camera, "motion": motion}
        if i < c.IMAGES_PER_VIDEO[1]:
            visual["image"] = f"{i}" + "p" * (c.IMAGE_PROMPT_MAX_CHARS - 1)
        if i < c.VISUAL_DATA_SCENES_MAX:
            visual["overlay"] = {"kind": kind, "label": f"{n}{i}" + "l" * (c.VISUAL_LABEL_MAX_CHARS - 2),
                                 "value": f"{n}{i}" + "9" * (c.VISUAL_VALUE_MAX_CHARS - 2)}
        scene_["visual"] = {"type": "story", "data": visual}
    return Script.model_validate_json(json.dumps(data))


def test_real_body_at_every_cap_fits() -> None:
    """Every flag a script can now carry: a narration flag on each scene, one per overlay, a hook,
    a loop line and a fewer-paintings flag, each of REASON_MAX_CHARS."""
    written = [(capped_painted(n, src), src) for n in range(1, c.SCRIPTS_PER_BATCH + 1)
               for src in [capped_source(n)]]
    reason = "r" * c.REASON_MAX_CHARS
    flags = [Flag(script_id=s.id, scene=i, reason=reason) for s, _ in written for i in range(c.SCENES_MAX)]
    flags += [Flag(script_id=s.id, scene=i, reason=reason)
              for s, _ in written for i in range(c.VISUAL_DATA_SCENES_MAX)]
    flags += [Flag(script_id=s.id, scene=None, reason=f"{label}: {reason}")
              for s, _ in written for label in ("hook", "loop line", "paintings")]
    body = batch.pr_body(written, flags, [], exhausted=False)
    assert len(body) <= c.PR_BODY_MAX_CHARS, len(body)
    for script, _ in written:
        for scene_ in script.scenes[:c.VISUAL_DATA_SCENES_MAX]:
            assert scene_.visual.data["overlay"]["label"] in body
            assert scene_.visual.data["overlay"]["value"] in body


def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "match").mkdir()
    test_matching_overlays_pass_unflagged(tmp_path / "match", monkeypatch)
    (tmp_path / "miss").mkdir()
    wrong = {"kind": "percent", "label": "still unexplored", "value": "96%"}
    test_an_overlay_miss_is_flagged_and_dropped(tmp_path / "miss", monkeypatch, 1, wrong, "96")
    (tmp_path / "few").mkdir()
    test_fewer_paintings_are_flagged_for_painted_scripts_only(tmp_path / "few", monkeypatch, "story", 3, True)
    test_body_shows_camera_motion_and_overlay_but_not_the_prompt()
    test_real_body_at_every_cap_fits()
