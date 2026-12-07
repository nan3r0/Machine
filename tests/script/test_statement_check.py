"""The statement line is capped, fact-checked and shown for approval (task p3c-statement-check;
threat model P3c-1, owner decisions 2026-12-03, plan in .harness/handoffs/p3c-diagram-fixes-plan.md).

A chart or steps script draws each scene's `on_screen_text` on screen (the statement line, or the big
statement of a scene with no diagram), so it gets the controls the diagram items already have.

Contract:
- validate: every scene's on_screen_text, any template, is at most ON_SCREEN_TEXT_MAX_CHARS (the
  message names "scene N on_screen_text" and the cap). In a DIAGRAM_TEMPLATES script every label,
  value and on_screen_text sums to at most DIAGRAM_TEXT_MAX_CHARS (the message holds the cap).
- validate: a compare diagram's two values share one unit: the same "$" prefix (both or neither)
  and the same letters after the number, exact case ("m" is not "M"); a space before the letters
  does not matter ("2 kg" and "5kg" match). "2 km" and "500 m", "$5" and "5", "3 kg" and "3" do
  not. The message names the scene and says "unit". The rule sits in the item rules generate also
  applies, so a writer's mixed compare is dropped in code with no extra call.
- generate: the prompt asks for on_screen_text of at most ON_SCREEN_TEXT_MAX_CHARS characters and
  for one unit across a compare's values. Diagrams past DIAGRAM_TEXT_MAX_CHARS are dropped in scene
  order with the statements counted first; statements are never dropped.
- batch, exact check: in a DIAGRAM_TEMPLATES script, every number of a scene's on_screen_text
  (normalise.numbers) must be a number of a fact that scene cites. A miss keeps the text and is named
  ("scene N" and the number) in the script's one diagram flag (scene None), with any diagram misses:
  one flag line per script at most. No rewrite and no Gemini call. Words are not checked, so a
  title-case statement passes; the owner reads it in the body. Painted scripts do not draw it and
  are not checked.
- PR body: in a DIAGRAM_TEMPLATES script, each scene with a non-blank on_screen_text has a line
  starting "Text: " in its scene block, the text in a code span that model text cannot escape.
  No such line for a blank statement or in a painted script.
- The body at every cap (SCRIPTS_PER_BATCH diagram scripts, labels, values and statements summing to
  DIAGRAM_TEXT_MAX_CHARS, every flag) stays under PR_BODY_MAX_CHARS.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Flag, Script
from pipeline.script import batch, validate
from tests.script.test_batch import capped_script, capped_source, outside_code
from tests.script.test_batch_diagram import MATCHING as DIAGRAMS
from tests.script.test_batch_diagram import chart, diagram
from tests.script.test_batch_visuals import MATCHING as PAINTINGS
from tests.script.test_batch_visuals import SOURCE, flag_lines, painted, run_one, scene_block
from tests.script.test_generate_diagram import STEPS, as_data, fields
from tests.script.test_generate_visuals import datas, painted_answer, rules, write
from tests.script.test_validate_diagram import DEMO, problems_for, with_data

CAP = c.ON_SCREEN_TEXT_MAX_CHARS


def with_texts(script: Script, texts: dict[int, str]) -> Script:
    """`script` with scene i's on_screen_text set to texts[i]."""
    scenes = [s.model_copy(update={"on_screen_text": texts[i]}) if i in texts else s
              for i, s in enumerate(script.scenes)]
    return script.model_copy(update={"scenes": scenes})


def sentence(n: int) -> str:
    """Words of lowercase letters, exactly n characters."""
    return ("still a mystery " * 10)[:n - 1] + "x"


# --- validate --------------------------------------------------------------------------------------

@pytest.mark.parametrize("template", ["chart", "story"])
def test_on_screen_text_is_capped_per_scene(template: str) -> None:
    script = with_texts(with_data({}, template), {2: sentence(CAP + 1)})
    found = problems_for(script, 3, "on_screen_text")
    assert any(str(CAP) in p for p in found), validate.problems(script)
    assert validate.problems(with_texts(with_data({}, template), {2: sentence(CAP)})) == []


def steps_filling(total: int) -> dict[int, dict[str, Any]]:
    """Steps diagrams on scenes 1, 2, ... whose labels sum to exactly `total` characters."""
    out: dict[int, dict[str, Any]] = {}
    scene_ = 1
    while total > 0:
        size = min(total, 4 * c.VISUAL_LABEL_MAX_CHARS)
        sizes = [size // 4 + (1 if k < size % 4 else 0) for k in range(4)]
        assert min(sizes) >= 1, "the tail needs a character per label"
        out[scene_] = diagram("steps", *[("s" * n, "") for n in sizes])
        total -= sum(sizes)
        scene_ += 1
    return out


def test_statements_share_the_diagram_text_cap() -> None:
    statements = sum(len(s["on_screen_text"]) for s in DEMO["scenes"])
    exact = with_data(steps_filling(c.DIAGRAM_TEXT_MAX_CHARS - statements))
    assert validate.problems(exact) == [], "labels and statements exactly at the cap"
    over = with_texts(exact, {0: exact.scenes[0].on_screen_text + "s"})
    found = validate.problems(over)
    assert any(str(c.DIAGRAM_TEXT_MAX_CHARS) in p for p in found), found


@pytest.mark.parametrize(("a", "b"), [("2 km", "500 m"), ("$5", "5"), ("3 kg", "3"), ("2 m", "5 M"),
                                      ("$2 m", "5 m")])
def test_compare_values_with_mixed_units_are_rejected(a: str, b: str) -> None:
    script = with_data({5: diagram("compare", ("Slowest", a), ("Fastest", b))})
    assert problems_for(script, 6, "unit"), validate.problems(script)


@pytest.mark.parametrize(("a", "b"), [("2 kg", "5kg"), ("2", "5"), ("$3.5", "$7"), ("1,200 kg", "3,000 kg")])
def test_compare_values_with_one_unit_pass(a: str, b: str) -> None:
    assert validate.problems(with_data({5: diagram("compare", ("Slowest", a), ("Fastest", b))})) == []


# --- generate --------------------------------------------------------------------------------------

def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.:;])\s+", text)


def test_prompt_caps_the_statement_and_asks_for_one_unit(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch)
    assert any("on_screen_text" in s and str(CAP) in s for s in sentences(text)), "statement cap"
    assert any("compare" in s and "unit" in s for s in sentences(text)), "one unit per compare"


def test_writer_mixed_compare_is_dropped_without_a_call(monkeypatch: pytest.MonkeyPatch) -> None:
    mixed = fields("compare", ("first case", "2 km"), ("last case", "500 m"))
    script = write(monkeypatch, painted_answer([mixed, STEPS], template="chart"))
    assert datas(script)[:2] == [{}, as_data(STEPS)]


def test_statements_count_first_when_diagrams_are_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ten 20-character statements leave room for one 96-character steps diagram."""
    full = [{**fields("steps", *[(f"{i}{k}" + "s" * (c.VISUAL_LABEL_MAX_CHARS - 2), "") for k in range(4)]),
             "on_screen_text": sentence(20)} for i in range(c.SCENES_MAX)]
    per_scene = 4 * c.VISUAL_LABEL_MAX_CHARS
    fit = (c.DIAGRAM_TEXT_MAX_CHARS - 20 * c.SCENES_MAX) // per_scene
    assert 0 < fit < c.DIAGRAM_TEXT_MAX_CHARS // per_scene
    script = write(monkeypatch, painted_answer(full, template="steps", scenes=c.SCENES_MAX))
    assert datas(script) == [as_data(f) for f in full[:fit]] + [{}] * (c.SCENES_MAX - fit)
    assert all(s.on_screen_text == sentence(20) for s in script.scenes), "statements are kept"


# --- batch: exact check ----------------------------------------------------------------------------

# Scene i cites fact 101 + i: 3,219 km; 95 percent; 72 seconds; then "case k closed in 190k".
SUPPORTED = {0: "3,219 km between posts", 1: "95% unexplored", 2: "A 72 second call"}


def test_supported_statements_pass_unflagged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, fake = run_one(tmp_path, monkeypatch, with_texts(chart(DIAGRAMS), SUPPORTED))
    assert flag_lines(dirs.body()) == []
    written = dirs.written()["case-01"].scenes
    assert {i: written[i].on_screen_text for i in SUPPORTED} == SUPPORTED


def test_words_are_not_checked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = with_texts(chart(DIAGRAMS), {0: "Scientists Still Cannot Explain The Bloop"})
    dirs, _ = run_one(tmp_path, monkeypatch, script)
    assert flag_lines(dirs.body()) == []


def test_a_statement_number_miss_is_flagged_and_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    text = "3,220 km between posts"
    dirs, fake = run_one(tmp_path, monkeypatch, with_texts(chart(DIAGRAMS), {0: text}))
    [line] = flag_lines(dirs.body())
    assert "scene 1" in line and "3220" in line.replace(",", ""), line
    written = dirs.written()["case-01"].scenes
    assert written[0].on_screen_text == text, "the text is kept for the owner to judge"
    assert [s.visual.data for s in written[:5]] == [DIAGRAMS[i] for i in range(5)], "diagrams untouched"
    assert [kind for _, _, kind in fake.calls] == ["check"], "no rewrite and no Gemini call"


def test_statement_and_diagram_misses_make_one_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    datas_ = {**DIAGRAMS, 3: diagram("compare", ("case", "4"), ("closed in", "1905"))}
    script = with_texts(chart(datas_), {2: "A 73 second call"})
    dirs, _ = run_one(tmp_path, monkeypatch, script)
    [line] = flag_lines(dirs.body())
    assert "scene 3" in line and "73" in line and "scene 4" in line and "1905" in line, line


def test_painted_statements_are_not_checked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dirs, _ = run_one(tmp_path, monkeypatch, with_texts(painted(PAINTINGS), {0: "999 posts"}))
    assert flag_lines(dirs.body()) == []


# --- PR body ---------------------------------------------------------------------------------------

def text_lines(block: str) -> list[str]:
    return [line for line in block.splitlines() if line.startswith("Text: ")]


def test_body_shows_each_statement_in_its_scene() -> None:
    texts = {0: "Racetrack Playa", 1: "Over 300 kg", 3: "Wind? Magnets? Pranks?"}
    body = batch.pr_body([(with_texts(chart(DIAGRAMS), {**texts, 2: "  "}), SOURCE)], [], [], exhausted=False)
    for index, text in texts.items():
        block = scene_block(body, index + 1)
        [line] = text_lines(block)
        assert text in line and text not in outside_code(line), line
    assert text_lines(scene_block(body, 3)) == [], "no line for a blank statement"


def test_painted_body_has_no_statement_line() -> None:
    body = batch.pr_body([(with_texts(painted(PAINTINGS), {0: "Racetrack Playa"}), SOURCE)], [], [],
                         exhausted=False)
    assert text_lines(body) == []


def test_model_text_in_a_statement_cannot_escape_its_code_span() -> None:
    evil = {0: "@someone [x](evil) ``", 1: "`<b>bold</b>", 2: "<!-- c --> ``` @x"}
    body = batch.pr_body([(with_texts(chart(DIAGRAMS), evil), SOURCE)], [], [], exhausted=False)
    assert all(text_lines(scene_block(body, i + 1)) for i in evil)
    visible = outside_code(body)
    for token in ("@someone", "@x", "[x](", "<b>", "<!--"):
        assert token not in visible, token


def capped_diagram_with_statements(n: int) -> Script:
    """SCENES_MAX steps scenes of DIAGRAM_ITEMS["steps"][1] one-character labels and values, and
    statements filling the rest of DIAGRAM_TEXT_MAX_CHARS."""
    data = json.loads(capped_script(n, capped_source(n)).model_dump_json())
    steps = c.DIAGRAM_ITEMS["steps"][1]
    per_scene = c.DIAGRAM_TEXT_MAX_CHARS // c.SCENES_MAX
    assert per_scene * c.SCENES_MAX == c.DIAGRAM_TEXT_MAX_CHARS
    statement = per_scene - 2 * steps
    assert 0 < statement <= CAP
    for i, scene_ in enumerate(data["scenes"]):
        scene_["visual"] = {"type": "chart", "data": {"diagram": "steps",
                                                      "items": [{"label": "l", "value": "9"}] * steps}}
        scene_["on_screen_text"] = f"{n}{i}".ljust(statement, "t")
    return Script.model_validate_json(json.dumps({**data, "template": "chart"}))


def test_real_body_at_every_cap_fits() -> None:
    written = [(capped_diagram_with_statements(n), capped_source(n))
               for n in range(1, c.SCRIPTS_PER_BATCH + 1)]
    reason = "r" * c.REASON_MAX_CHARS
    flags = [Flag(script_id=s.id, scene=i, reason=reason) for s, _ in written for i in range(c.SCENES_MAX)]
    flags += [Flag(script_id=s.id, scene=None, reason=f"{label}: {reason}")
              for s, _ in written for label in ("hook", "loop line", "diagrams")]
    body = batch.pr_body(written, flags, [], exhausted=False)
    assert len(body) <= c.PR_BODY_MAX_CHARS, len(body)
    for script, _ in written:
        for scene_ in script.scenes:
            assert scene_.on_screen_text in body


def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """P3c-1 closed in code: the statement is capped, number-checked against its scene's facts, and
    shown in the approval body; a compare keeps one unit."""
    test_on_screen_text_is_capped_per_scene("chart")
    test_statements_share_the_diagram_text_cap()
    test_compare_values_with_mixed_units_are_rejected("2 km", "500 m")
    test_body_shows_each_statement_in_its_scene()
    test_real_body_at_every_cap_fits()
    test_a_statement_number_miss_is_flagged_and_kept(tmp_path, monkeypatch)
