"""Approved scripts without a cast get a toon spec (task p3g-respec, owner T4; plan in
.harness/handoffs/p3g-toon-port-plan.md, wave 4).

Contract of `pipeline.script.respec`:
- `run(sources_dir, queue_dir, out_dir, run_date) -> int`; `main(argv)` takes SOURCES_DIR QUEUE_DIR
  OUT_DIR and calls `run` with today's UTC date, like `pipeline.script.batch` (Workflow A runs
  `python -m pipeline.script.respec sources queue out/batch`).
- On a weekday in `constants.RESPEC_BLOCKED_WEEKDAYS` (`date.weekday()` numbers; the writer runs
  then) it returns non-zero before any Gemini call and changes no file (lessons 2026-12-05).
- Candidates: the scripts in `queue_dir/approved/*.json`, in file name order, with an empty cast,
  except `sample-65s` (published, a locked fixture). At most `SCRIPTS_PER_BATCH` a run, so one run
  stays inside the batch's PR body test and Flux cap (CAST_MAX sprites each); a later dispatch takes
  the rest.
- Each candidate's source is the one in `sources_dir` whose `topic` equals the script's topic. No
  such source: the script is left as it is and listed in the PR body, with no Gemini call.
- One `generate.write_spec(script, source)` call per candidate, through the module. The result is
  kept only when it differs from the file's script in nothing but `cast` (non-empty) and each scene's
  `visual.data`, and `validate.problems` accepts it. Then the batch's spec fact check (p3g-batch)
  runs on it: a counter, grid or locate not in the scene's cited facts is dropped and flagged.
- A refused result, GenerateError or GeminiError leaves the file as it was and lists the script in
  the PR body; the next candidate still runs. GeminiQuotaError stops the run with no further call;
  scripts already respecced are kept.
- Respecced scripts are written back to `queue_dir/approved/<id>.json`; no other file changes. The
  PR body goes to `out_dir/pr_body.md` in the batch's format (`batch.pr_body`, so the same size cap
  and escaping hold): each respecced script with its cast, and each script left as it was.
- Returns 0 when at least one script was respecced. With none (nothing to do, as on a second run
  after a merged first one, or every candidate failed) it returns non-zero and writes no PR body.
`pipeline.script.respec` is imported inside each test, since the module does not exist before the task.
"""

import importlib
import shutil
from datetime import date, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import Script, SourceFile
from pipeline.script import gemini, generate
from pipeline.script.generate import GenerateError
from tests.script.test_generate import install
from tests.script.test_generate_toon import PAINTED, parsed, spec_answer
from tests.script.test_validate_toon import PAINT_DEMO, ROOT, SAMPLE

SOURCES = ROOT / "sources"
MONDAY = date(2026, 12, 7)
TOON = parsed(PAINT_DEMO)


def respec() -> ModuleType:
    return importlib.import_module("pipeline.script.respec")


def queue(tmp_path: Path, *ids: str) -> Path:
    """A queue with the painted sample-65s plus a painted copy of paint-demo per id."""
    approved = tmp_path / "queue" / "approved"
    approved.mkdir(parents=True)
    shutil.copy(PAINTED[SAMPLE], approved / "sample-65s.json")
    for id_ in ids:
        script = parsed(PAINTED[PAINT_DEMO]).model_copy(update={"id": id_})
        (approved / f"{id_}.json").write_text(script.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return tmp_path / "queue"


def snapshot(queue_dir: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted((queue_dir / "approved").glob("*.json"))}


def with_spec(script: Script, toon: Script = TOON) -> Script:
    scenes = [s.model_copy(update={"visual": t.visual})
              for s, t in zip(script.scenes, toon.scenes, strict=True)]
    return script.model_copy(update={"cast": toon.cast, "scenes": scenes})


class FakeSpec:
    """Stands in for generate.write_spec: `outcomes` maps a script id to an exception to raise or a
    function of the script giving the result; any other id gets paint-demo's toon spec."""

    def __init__(self, **outcomes: Any) -> None:
        self.outcomes = outcomes
        self.calls: list[tuple[str, SourceFile]] = []

    def __call__(self, script: Script, source: SourceFile) -> Script:
        self.calls.append((script.id, source))
        outcome = self.outcomes.get(script.id.replace("-", "_"), with_spec)
        if isinstance(outcome, BaseException):
            raise outcome
        result: Script = outcome(script)
        return result


def run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, queue_dir: Path, fake: FakeSpec,
        day: date = MONDAY) -> int:
    monkeypatch.setattr(generate, "write_spec", fake, raising=False)
    code: int = respec().run(SOURCES, queue_dir, tmp_path / "out", day)
    return code


def body(tmp_path: Path) -> str:
    return (tmp_path / "out" / "pr_body.md").read_text(encoding="utf-8")


def on_disk(queue_dir: Path, id_: str) -> Script:
    return parsed(queue_dir / "approved" / f"{id_}.json")


def test_acceptance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The painted paint-demo gets the spike's spec from one writer call; sample-65s and a script
    that already has a cast are left alone."""
    queue_dir = queue(tmp_path, "paint-demo")
    toon = TOON.model_copy(update={"id": "toon-case"})
    (queue_dir / "approved" / "toon-case.json").write_text(toon.model_dump_json(indent=2) + "\n",
                                                           encoding="utf-8")
    before = snapshot(queue_dir)
    fake = install(monkeypatch, spec_answer(PAINT_DEMO))
    assert respec().run(SOURCES, queue_dir, tmp_path / "out", MONDAY) == 0
    assert len(fake.calls) == 1
    assert on_disk(queue_dir, "paint-demo").model_dump() == TOON.model_dump()
    after = snapshot(queue_dir)
    assert {k: v for k, v in after.items() if k != "paint-demo.json"} == {
        k: v for k, v in before.items() if k != "paint-demo.json"}
    text = body(tmp_path)
    assert "paint-demo" in text and all(member.id in text for member in TOON.cast)
    assert len(text) <= c.PR_BODY_MAX_CHARS


@pytest.mark.parametrize("offset", range(7))
def test_blocked_weekdays_make_no_call(offset: int, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    day = MONDAY + timedelta(days=offset)
    queue_dir = queue(tmp_path, "case-a")
    before = snapshot(queue_dir)
    fake = FakeSpec()
    code = run(monkeypatch, tmp_path, queue_dir, fake, day)
    if day.weekday() in c.RESPEC_BLOCKED_WEEKDAYS:
        assert code != 0 and fake.calls == [] and snapshot(queue_dir) == before
        assert not (tmp_path / "out" / "pr_body.md").exists()
    else:
        assert code == 0 and len(fake.calls) == 1


def test_nothing_to_respec_is_a_failed_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Only sample-65s and scripts with a cast, as after a merged first run: no call, no PR."""
    queue_dir = queue(tmp_path)
    (queue_dir / "approved" / "paint-demo.json").write_text(TOON.model_dump_json(indent=2) + "\n",
                                                             encoding="utf-8")
    before = snapshot(queue_dir)
    fake = FakeSpec()
    assert run(monkeypatch, tmp_path, queue_dir, fake) != 0
    assert fake.calls == [] and snapshot(queue_dir) == before
    assert not (tmp_path / "out" / "pr_body.md").exists()


def test_one_call_per_script_in_name_order_up_to_the_cap(monkeypatch: pytest.MonkeyPatch,
                                                         tmp_path: Path) -> None:
    ids = [f"case-{letter}" for letter in "fedcba"]
    queue_dir = queue(tmp_path, *ids)
    before = snapshot(queue_dir)
    fake = FakeSpec()
    assert run(monkeypatch, tmp_path, queue_dir, fake) == 0
    done = sorted(ids)[: c.SCRIPTS_PER_BATCH]
    assert [id_ for id_, _ in fake.calls] == done
    assert all(source.topic == TOON.topic for _, source in fake.calls), "the source is found by topic"
    for id_ in ids:
        if id_ in done:
            painted = parsed(PAINTED[PAINT_DEMO]).model_copy(update={"id": id_})
            assert on_disk(queue_dir, id_) == with_spec(painted)
        else:
            assert snapshot(queue_dir)[f"{id_}.json"] == before[f"{id_}.json"]
    assert all(id_ in body(tmp_path) for id_ in done)


def keep(queue_dir: Path, before: dict[str, bytes], id_: str, tmp_path: Path) -> None:
    """The script's file is unchanged and the PR body names it."""
    assert snapshot(queue_dir)[f"{id_}.json"] == before[f"{id_}.json"]
    assert id_ in body(tmp_path)


def test_a_script_with_no_source_is_left_and_listed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    queue_dir = queue(tmp_path, "case-a", "case-b")
    path = queue_dir / "approved" / "case-a.json"
    lost = on_disk(queue_dir, "case-a").model_copy(update={"topic": "A topic with no source file"})
    path.write_text(lost.model_dump_json(indent=2) + "\n", encoding="utf-8")
    before = snapshot(queue_dir)
    fake = FakeSpec()
    assert run(monkeypatch, tmp_path, queue_dir, fake) == 0
    assert [id_ for id_, _ in fake.calls] == ["case-b"]
    keep(queue_dir, before, "case-a", tmp_path)


def changed_scene(script: Script, **update: Any) -> Script:
    scenes = list(script.scenes)
    scenes[1] = scenes[1].model_copy(update=update)
    return script.model_copy(update={"scenes": scenes})


@pytest.mark.parametrize("change", [
    lambda s: s.model_copy(update={"hook": s.hook + " Again."}),
    lambda s: s.model_copy(update={"title": "Another title"}),
    lambda s: s.model_copy(update={"loop_line": "A new loop line"}),
    lambda s: s.model_copy(update={"publish_after": s.publish_after + timedelta(days=1)}),
    lambda s: s.model_copy(update={"tags": [*s.tags, "extra"]}),
    lambda s: s.model_copy(update={"scenes": s.scenes[:-1]}),
    lambda s: changed_scene(s, narration=s.scenes[1].narration + " Really."),
    lambda s: changed_scene(s, on_screen_text="other words"),
    lambda s: changed_scene(s, source_fact_ids=[101]),
    lambda s: s.model_copy(update={"cast": []}),
], ids=["hook", "title", "loop line", "publish_after", "tags", "scene count", "narration",
        "on_screen_text", "fact ids", "empty cast"])
def test_a_result_that_changes_more_than_the_spec_is_refused(change: Any, monkeypatch: pytest.MonkeyPatch,
                                                             tmp_path: Path) -> None:
    queue_dir = queue(tmp_path, "case-a", "case-b")
    before = snapshot(queue_dir)
    fake = FakeSpec(case_a=lambda s: change(with_spec(s)))
    assert run(monkeypatch, tmp_path, queue_dir, fake) == 0
    keep(queue_dir, before, "case-a", tmp_path)
    assert on_disk(queue_dir, "case-b").cast == TOON.cast


def test_a_result_validate_rejects_is_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def bad_cue(script: Script) -> Script:
        result = with_spec(script)
        data = dict(result.scenes[1].visual.data)
        data["beats"] = [{**data["beats"][0], "cue": "dragon"}]
        return changed_scene(result, visual=result.scenes[1].visual.model_copy(update={"data": data}))

    queue_dir = queue(tmp_path, "case-a", "case-b")
    before = snapshot(queue_dir)
    assert run(monkeypatch, tmp_path, queue_dir, FakeSpec(case_a=bad_cue)) == 0
    keep(queue_dir, before, "case-a", tmp_path)


@pytest.mark.parametrize("error", [GenerateError("scene count"), gemini.GeminiError("HTTP 503")],
                         ids=["GenerateError", "GeminiError"])
def test_an_error_leaves_the_script_and_goes_on(error: Exception, monkeypatch: pytest.MonkeyPatch,
                                                tmp_path: Path) -> None:
    queue_dir = queue(tmp_path, "case-a", "case-b")
    before = snapshot(queue_dir)
    fake = FakeSpec(case_a=error)
    assert run(monkeypatch, tmp_path, queue_dir, fake) == 0
    assert [id_ for id_, _ in fake.calls] == ["case-a", "case-b"]
    keep(queue_dir, before, "case-a", tmp_path)
    assert on_disk(queue_dir, "case-b").cast == TOON.cast


def test_a_quota_error_stops_the_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    queue_dir = queue(tmp_path, "case-a", "case-b", "case-c")
    before = snapshot(queue_dir)
    fake = FakeSpec(case_b=gemini.GeminiQuotaError("daily quota"))
    assert run(monkeypatch, tmp_path, queue_dir, fake) == 0
    assert [id_ for id_, _ in fake.calls] == ["case-a", "case-b"]
    assert on_disk(queue_dir, "case-a").cast == TOON.cast
    for id_ in ("case-b", "case-c"):
        assert snapshot(queue_dir)[f"{id_}.json"] == before[f"{id_}.json"]


def test_every_failure_writes_no_body(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    queue_dir = queue(tmp_path, "case-a")
    before = snapshot(queue_dir)
    assert run(monkeypatch, tmp_path, queue_dir, FakeSpec(case_a=GenerateError("bad"))) != 0
    assert snapshot(queue_dir) == before
    assert not (tmp_path / "out" / "pr_body.md").exists()


def test_a_spec_part_not_in_the_facts_is_dropped_and_flagged(monkeypatch: pytest.MonkeyPatch,
                                                             tmp_path: Path) -> None:
    """paint-demo scene 2 counts "100 m", which its cited fact holds; "999 m" is not in it."""
    def invented(script: Script) -> Script:
        result = with_spec(script)
        data = dict(result.scenes[1].visual.data) | {"counter_value": "999 m"}
        return changed_scene(result, visual=result.scenes[1].visual.model_copy(update={"data": data}))

    queue_dir = queue(tmp_path, "case-a")
    assert run(monkeypatch, tmp_path, queue_dir, FakeSpec(case_a=invented)) == 0
    written = on_disk(queue_dir, "case-a")
    assert written.scenes[1].visual.data["counter_kind"] == "none"
    assert [s.visual.data for i, s in enumerate(written.scenes) if i != 1] == [
        s.visual.data for i, s in enumerate(TOON.scenes) if i != 1]
    assert "999" in body(tmp_path)
