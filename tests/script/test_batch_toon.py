"""Cast scripts in the weekly batch (task p3g-batch; plan in .harness/handoffs/p3g-toon-port-plan.md
section 3, wave 3). The toon spec checks and spec lines went with the respec code (p3i-retire-tests);
what is left holds before and after p3i-retire-painted.

Contract, for a script with a cast:
- No "image prompts" paintings flag (a cast script has no paintings by design).
- Exact check, no Gemini call: the numbers of each scene's on_screen_text (the headline) go through
  `exact.unsupported` against the texts of the facts that scene cites; a miss keeps the text and is
  one Flag for that scene naming the missing tokens.
- A missing sprite is paint's flag (owner T2), not the batch's.
- PR body, per cast script: the cast, each member's id and prompt as code spans (Flux draws the
  prompt, so the owner reads it), and under each scene's narration a "Text: " line with its
  on_screen_text. Every model string stays inside a code span (security review of p2-batch).
- 4 cast scripts with every field at its cap and every flag a script can carry stay under
  PR_BODY_MAX_CHARS.
"""

import copy
import json
import re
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


def slim(script: Script) -> Script:
    """`script` with every scene's visual.data empty, as the writer leaves it since p3h-writer-slim."""
    scenes = [item.model_copy(update={"visual": item.visual.model_copy(update={"data": {}})})
              for item in script.scenes]
    return script.model_copy(update={"scenes": scenes})


def test_a_cast_script_gets_no_paintings_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, _ = run_one(tmp_path, monkeypatch, toon({}))
    assert flag_lines(dirs.body()) == []


def test_a_headline_number_miss_is_flagged_and_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The numbers of each scene's on_screen_text are exact-checked against the facts it cites."""
    dirs, _ = run_one(tmp_path, monkeypatch, slim(toon({}, headline="4,000 km apart")))
    lines = flag_lines(dirs.body())
    assert len(lines) == 7 and all("4000" in line.replace(",", "") for line in lines), lines
    assert all(s.on_screen_text == "4,000 km apart" for s in dirs.written()[slug(1)].scenes)


# --- PR body --------------------------------------------------------------------------------------

def scene_block(body: str, number: int) -> str:
    """From "Scene <number>:" to the next scene or the loop line."""
    start = body.index(f"Scene {number}:")
    end = re.search(r"^(Scene \d+:|Loop line:)", body[start + 1:], re.MULTILINE)
    assert end
    return body[start:start + 1 + end.start()]


def test_body_shows_the_cast_and_a_text_line_per_scene() -> None:
    body = batch.pr_body([(toon({}), SOURCE)], [], [], exhausted=False)
    for member in CAST:
        for text in (member["id"], member["prompt"]):
            assert text in body and text not in outside_code(body), text
    for index in range(7):
        block = scene_block(body, index + 1)
        assert any(line.startswith("Text: ") and "the sound" in line for line in block.splitlines())


def test_model_text_in_a_cast_prompt_cannot_escape_its_code_span() -> None:
    data = json.loads(toon({}).model_dump_json())
    data["cast"][0]["prompt"] = "@someone [x](evil) ``"
    body = batch.pr_body([(Script.model_validate_json(json.dumps(data)), SOURCE)], [], [], exhausted=False)
    visible = outside_code(body)
    assert "@someone" in body and "[x](" in body, "the prompt is shown, inside code"
    for token in ("@someone", "[x]("):
        assert token not in visible, token


def capped_toon(n: int, src: SourceFile) -> Script:
    """capped_script as a cast script with every field at its cap: CAST_MAX members with ids of
    CAST_ID_MAX_CHARS and prompts of CAST_PROMPT_MAX_CHARS, and on_screen_text of
    ON_SCREEN_TEXT_MAX_CHARS. visual.data is empty, as the writer leaves it."""
    data = json.loads(capped_script(n, src).model_dump_json())
    ids = [f"{chr(97 + k)}" * c.CAST_ID_MAX_CHARS for k in range(c.CAST_MAX)]
    data["cast"] = [{"id": i, "prompt": f"{n}" + "p" * (c.CAST_PROMPT_MAX_CHARS - 1), "kind": "character"}
                    for i in ids]
    for k, item in enumerate(data["scenes"]):
        item["on_screen_text"] = f"{k}" + "o" * (c.ON_SCREEN_TEXT_MAX_CHARS - 1)
        item["visual"]["data"] = {}
    return Script.model_validate_json(json.dumps(data))


def test_real_body_at_every_cap_fits() -> None:
    """Every flag a cast script can carry: two flags on each scene, a hook and a loop line exact miss
    and the hook word cap (batch.run), each of REASON_MAX_CHARS."""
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
        assert all(item.on_screen_text in body for item in script.scenes)


def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "plain").mkdir()
    test_a_cast_script_gets_no_paintings_flag(tmp_path / "plain", monkeypatch)
    (tmp_path / "miss").mkdir()
    test_a_headline_number_miss_is_flagged_and_kept(tmp_path / "miss", monkeypatch)
    test_body_shows_the_cast_and_a_text_line_per_scene()
    test_real_body_at_every_cap_fits()
