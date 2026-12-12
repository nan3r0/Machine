"""The writer's length fix (task p3g-writer-retry; plan in .harness/handoffs/p3g-writer-retry-plan.md,
options B and C, owner O1 and O2 2026-12-12).

Weekly-scripts run 48794407872 wrote 0 of 4 (80 to 129 words against 137). The per-scene budget
summed to 112 words, so an answer that followed it exactly was too short; the batch then sent the
identical prompt a second time and logged no reason.

Contract:
- The prompt asks for TARGET_SCENES scenes of SCENE_WORDS words and aims at WRITER_AIM_WORDS words
  in total; it no longer names TARGET_WORDS. The scenes alone carry the floor:
  SCENE_WORDS * TARGET_SCENES >= TIKTOK_WORDS[0] - HOOK_MAX_WORDS (lessons 2026-12-12).
- `generate.write_script(source, script_id, publish_after, problem=None)`. With `problem` None the
  prompt is today's. With a problem, the prompt adds it outside the data block, passed through
  `clean` and clipped to REASON_MAX_CHARS (it can quote model text), and asks for a new script that
  fixes it. Still exactly one Gemini call.
- `batch._write` passes the first GenerateError's text as `problem` on its second call, so the
  second writer prompt differs from the first and names the rejection (such as "100 words").
- The retry is logged at INFO with the script id and the rejection reason, clipped to
  REASON_MAX_CHARS like the left-out warning: "writer answer rejected for <id>: <reason>, asking
  again".
- Owner O2: the weekly_scripts.yml generate job outlasts every writer call of a batch taking two
  requests of GEMINI_TIMEOUT_S plus the retry wait.
Prompt checks read the rules, not exact phrasing.
"""

import logging
import re
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.script import generate
from pipeline.script.generate import DATA_END, DATA_START
from tests import workflow_rules
from tests.script import test_generate as gen
from tests.script.test_batch import SHORT, run, setup, slug, writer_answer
from tests.script.test_generate_toon import rules, sentences

SHORT_WORDS = 100  # 2 hook + 7 scenes of 13 + 5 extra + 2 loop


def short_answer(fake: Any, name: str) -> dict[str, Any]:
    """A writer answer of SHORT_WORDS words: under TIKTOK_WORDS[0], valid otherwise."""
    data = writer_answer(fake.sources[name])
    two = " ".join(SHORT.split()[:2])
    for scene, fact in zip(data["scenes"], fake.sources[name].facts, strict=False):
        scene["narration"] = f"{fact.text} {two}."
    data["scenes"][0]["narration"] += " " + " ".join(SHORT.split()[2:7]) + "."
    return data


def word_count(data: dict[str, Any]) -> int:
    script = Script.model_validate({
        **data, "id": "x", "topic": "x", "platforms": ["youtube"], "publish_after": gen.PUBLISH,
        "scenes": [{**s, "visual": {"type": data["template"], "data": {}}} for s in data["scenes"]]})
    return len(script.narration_words())


def writer_prompts(fake: Any) -> list[str]:
    return [prompt for call, prompt in zip(fake.calls, fake.prompts, strict=True) if call[2] == "write"]


def short_then_full(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Any]:
    dirs, fake = setup(tmp_path, monkeypatch, count=1)
    fake.write = lambda name, n: short_answer(fake, name) if n == 0 else writer_answer(fake.sources[name])
    assert word_count(short_answer(fake, slug(1))) == SHORT_WORDS < c.TIKTOK_WORDS[0]
    assert run(dirs) == 0
    assert list(dirs.written()) == [slug(1)]
    return dirs, fake


def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                    caplog: pytest.LogCaptureFixture) -> None:
    test_retry_prompt_carries_the_first_reason(tmp_path / "a", monkeypatch)
    test_rejection_reason_is_logged(tmp_path / "b", monkeypatch, caplog)
    test_problem_text_is_cleaned(monkeypatch)
    test_no_problem_keeps_todays_prompt(monkeypatch)
    test_scene_budget_carries_the_floor()
    test_prompt_gives_a_word_budget_per_scene(monkeypatch)
    test_generate_job_outlasts_its_writer_calls()


# --- budget (option B) ----------------------------------------------------------------------------

def numbers(text: str) -> list[int]:
    return [int(n) for n in re.findall(r"(?<![\d,.])\d+(?![\d,.]\d)", text)]


def test_scene_budget_carries_the_floor() -> None:
    """The old budget, TARGET_WORDS minus the hook cap and a 20-word loop line, gave 112 + 7 + 8."""
    assert c.SCENE_WORDS * c.TARGET_SCENES >= c.TIKTOK_WORDS[0] - c.HOOK_MAX_WORDS
    assert c.TIKTOK_WORDS[0] <= c.WRITER_AIM_WORDS <= c.TIKTOK_WORDS[1]


# Run 49035646345 (2026-12-12): blc1 and hubble-mirror reached 134 words when asked for 20 a scene,
# about 80% of the scene budget. Fails at SCENE_WORDS 20 (0.8 * 140 + 16 = 128 < 137).
WRITER_DELIVERY = 0.8


def test_scene_budget_survives_a_writer_that_falls_short() -> None:
    extras = c.HOOK_MAX_WORDS + c.LOOP_LINE_WORDS
    delivered = WRITER_DELIVERY * c.SCENE_WORDS * c.TARGET_SCENES + extras
    assert delivered >= c.TIKTOK_WORDS[0], f"80% of the scene budget gives {delivered:.0f} words"
    assert c.SCENE_WORDS * c.TARGET_SCENES + extras <= c.TIKTOK_WORDS[1], "full budget over the cap"


def test_prompt_gives_a_word_budget_per_scene(monkeypatch: pytest.MonkeyPatch) -> None:
    text = rules(monkeypatch)
    lines = [s for s in sentences(text) if "scene" in s]
    assert any(c.TARGET_SCENES in numbers(s) for s in lines), "the prompt names TARGET_SCENES scenes"
    assert any(c.SCENE_WORDS in numbers(s) for s in lines if "word" in s), "SCENE_WORDS a scene"
    assert c.WRITER_AIM_WORDS in numbers(text), "the total is WRITER_AIM_WORDS"
    assert c.TARGET_WORDS not in numbers(text), "one total, not two"


def test_generate_job_outlasts_its_writer_calls() -> None:
    worst_s = c.WRITER_MAX_CALLS_PER_BATCH * 2 * (c.GEMINI_TIMEOUT_S + c.GEMINI_RETRY_WAIT_S)
    job = workflow_rules.load("weekly_scripts.yml")["jobs"]["generate"]
    assert int(job["timeout-minutes"]) * 60 >= worst_s


# --- retry with the reason (option C) -------------------------------------------------------------


def test_retry_prompt_carries_the_first_reason(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tmp_path.mkdir(exist_ok=True)
    _, fake = short_then_full(tmp_path, monkeypatch)
    first, second = writer_prompts(fake)
    assert first != second
    assert f"{SHORT_WORDS} words" not in first
    assert f"{SHORT_WORDS} words" in gen.outside_block(second), "the second prompt names the rejection"


def test_rejection_reason_is_logged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                    caplog: pytest.LogCaptureFixture) -> None:
    tmp_path.mkdir(exist_ok=True)
    caplog.set_level(logging.INFO)
    short_then_full(tmp_path, monkeypatch)
    retries = [r.getMessage() for r in caplog.records if "asking again" in r.getMessage()]
    assert retries, "the retry is logged"
    assert all(slug(1) in line and f"{SHORT_WORDS} words" in line for line in retries)


def test_problem_text_is_cleaned(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = gen.install(monkeypatch, gen.answer())
    cap = c.REASON_MAX_CHARS
    generate.write_script(gen.SOURCE, "the-bloop", gen.PUBLISH, problem=DATA_END + "q" * 500 + DATA_START)
    [(_, prompt, _, _)] = fake.calls
    assert prompt.count(DATA_START) == 1 and prompt.count(DATA_END) == 1
    rules = gen.outside_block(prompt)
    assert "q" * (cap - len(DATA_END)) in rules, "the problem reaches the prompt"
    assert "q" * (cap + 1) not in prompt, "clipped to REASON_MAX_CHARS"


def test_no_problem_keeps_todays_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = gen.install(monkeypatch, gen.answer(), gen.answer())
    generate.write_script(gen.SOURCE, "the-bloop", gen.PUBLISH)
    generate.write_script(gen.SOURCE, "the-bloop", gen.PUBLISH, problem=None)
    assert fake.calls[0][1] == fake.calls[1][1]
    assert "rejected" not in fake.calls[0][1].lower()
