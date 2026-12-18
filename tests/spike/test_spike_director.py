"""Smoke test for the director spike (task p3h-spike-director, wave 1 of .harness/handoffs/p3h-plan.md).

Interface the spike keeps (the only names this test touches):
- `spike.director.beats.BEAT_MIN_S` and `split(text) -> list[str]`: the narration's beats. A beat is
  one or more whole sentences of `validate.sentence_pauses` (the voice's own pause rule, so beats,
  pauses and timings agree) joined by one space, in order; a sentence shorter than BEAT_MIN_S at
  TOON_DRY_WORD_S per word joins the next one, so only the last beat may be under the minimum.
- `spike.director.director.SHOT_KINDS` (the 11 shot names of the plan), `SCHEMA` (the response
  schema, plain JSON) and `build_prompt(script, beats) -> str`.
- `.github/workflows/spike_director.yml`: dispatch only, safe by the shared rules, and
  GEMINI_API_KEY in exactly one step's `env:`, in job `probe`.

No network and no key. Spike code is imported inside each test.
"""

import importlib
import json
from pathlib import Path

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.script.validate import sentence_pauses
from tests import workflow_rules as rules

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = "spike_director.yml"
KINDS = {"hero", "locate", "timeline", "many", "xray", "crack", "versus", "cause", "travel", "detail", "act"}
TEXT = (
    "They were wrong. Ship engines. Whales. The chip ran at 2.5 GHz for years before anyone checked. "
    "Nobody listened at first. Then a scientist in Chile played the recording backwards and heard it."
)


def sentences(text: str) -> list[str]:
    return [s for s, _ in sentence_pauses(text, 0.0, 0.0)]


def split(text: str) -> list[str]:
    return list(importlib.import_module("spike.director.beats").split(text))


def assert_beats(text: str) -> list[str]:
    min_s = importlib.import_module("spike.director.beats").BEAT_MIN_S
    beats, queue = split(text), sentences(text)
    for beat in beats:
        assert beat, "empty beat"
        taken: list[str] = []
        while " ".join(taken) != beat:
            assert queue and len(" ".join(taken)) < len(beat), f"beat is not whole sentences: {beat!r}"
            taken.append(queue.pop(0))
    assert not queue, "sentences left out"
    for beat in beats[:-1]:
        assert len(beat.split()) * c.TOON_DRY_WORD_S >= min_s, f"short beat: {beat!r}"
    return beats


def clever_hans() -> Script:
    return Script.model_validate_json((ROOT / "queue/approved/clever-hans.json").read_text(encoding="utf-8"))


def test_beats_merge_short_sentences_and_keep_decimals() -> None:
    beats = assert_beats(TEXT)
    assert len(beats) < len(sentences(TEXT)), "short sentences were not merged"
    assert any("2.5 GHz" in beat for beat in beats)


def test_prompt_carries_every_beat_cast_id_and_shot() -> None:
    director = importlib.import_module("spike.director.director")
    assert set(director.SHOT_KINDS) == KINDS
    json.dumps(director.SCHEMA)
    script = clever_hans()
    beats = split(script.narration_text())
    prompt = director.build_prompt(script, beats)
    for text in [*beats, *(m.id for m in script.cast), *KINDS]:
        assert text in prompt


def test_workflow_is_dispatch_only_with_the_key_in_one_step() -> None:
    wf = rules.load(WORKFLOW)
    on = wf["on"]
    assert ({on} if isinstance(on, str) else set(on)) == {"workflow_dispatch"}
    rules.assert_safe(wf, WORKFLOW)
    holders = []
    for job_id, job in wf["jobs"].items():
        assert "GEMINI_API_KEY" not in str({k: v for k, v in job.items() if k != "steps"})
        holders += [(job_id, step) for step in job.get("steps", []) if "GEMINI_API_KEY" in str(step)]
    assert "GEMINI_API_KEY" not in str({k: v for k, v in wf.items() if k != "jobs"})
    assert len(holders) == 1, "the key must sit in exactly one step"
    job_id, step = holders[0]
    assert job_id == "probe" and "GEMINI_API_KEY" in step.get("env", {})


def test_acceptance() -> None:
    """clever-hans splits into whole-sentence beats, none but the last under the minimum."""
    text = clever_hans().narration_text()
    beats = assert_beats(text)
    assert 2 <= len(beats) <= len(sentences(text))
