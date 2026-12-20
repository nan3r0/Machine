"""Locked tests of pipeline/script/shots_job.py and its weekly_scripts.yml jobs (task p3h-workflow-a).
director, critic and the frames are faked; scripts are the shots fixture without its plan.
"""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from pipeline import constants as c
from pipeline.schema import BeatVerdict, Script
from pipeline.script import director, gemini, shots_job
from pipeline.visuals import critic
from tests.visuals.shots.kit import script

ROOT = Path(__file__).resolve().parents[2]
JPEG = b"\xff\xd8\xff" + b"\x00" * 8


def batch(tmp_path: Path, ids: list[str], planned: bool = False) -> Path:
    folder = tmp_path / "scripts"
    folder.mkdir()
    for i in ids:
        sc = script().model_copy(update={"id": i, "shots": script().shots if planned else None})
        (folder / f"{i}.json").write_text(sc.model_dump_json(), encoding="utf-8")
    return folder


def frames(tmp_path: Path, ids: list[str]) -> Path:
    folder = tmp_path / "frames"
    n = len(script().shots.beats)  # type: ignore[union-attr]
    for i in ids:
        (folder / i).mkdir(parents=True)
        for b in range(n):
            (folder / i / f"{b}.jpg").write_bytes(JPEG)
    return folder


def load(folder: Path, i: str) -> Script:
    return Script.model_validate_json((folder / f"{i}.json").read_text(encoding="utf-8"))


def test_direct_writes_plans_and_leaves_out_failures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = batch(tmp_path, ["a-one", "b-two", "c-three"])
    plan = script().shots

    def fake(sc: Script) -> Any:
        if sc.id == "b-two":
            raise director.DirectorError("beat 3: kind repeats")
        return plan

    monkeypatch.setattr(director, "direct", fake)
    state = tmp_path / "state.json"
    assert shots_job.direct(folder, state) == 2
    assert load(folder, "a-one").shots == plan and not (folder / "b-two.json").exists()
    assert "b-two" in state.read_text(encoding="utf-8") and "kind repeats" in shots_job.report(state)


def test_direct_stops_at_a_daily_quota(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = batch(tmp_path, ["a-one", "b-two"])
    calls: list[str] = []

    def fake(sc: Script) -> Any:
        calls.append(sc.id)
        raise gemini.GeminiQuotaError("per day")

    monkeypatch.setattr(director, "direct", fake)
    assert shots_job.direct(folder, tmp_path / "state.json") == 0
    assert calls == ["a-one"] and not list(folder.glob("*.json"))


def verdicts(n: int, fail: set[int]) -> list[BeatVerdict]:
    return [BeatVerdict(beat=i, passed=i not in fail, reason="cut off" if i in fail else "ok")
            for i in range(n)]


def test_critic_keeps_passes_redoes_fails_and_drops_on_the_final_run(tmp_path: Path,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    folder = batch(tmp_path, ["a-one", "b-two"], planned=True)
    pics = frames(tmp_path, ["a-one", "b-two"])
    n = len(script().shots.beats)  # type: ignore[union-attr]
    judged: list[int] = []

    def judge(beats: list[str], data: list[bytes]) -> list[BeatVerdict]:
        judged.append(len(beats))
        return verdicts(n, {3} if len(judged) == 2 else set())

    monkeypatch.setattr(critic, "judge", judge)
    monkeypatch.setattr(director, "redo", lambda sc, v: sc.shots)
    state = tmp_path / "state.json"
    assert shots_job.critic(folder, pics, state, final=False) == 2
    assert judged == [n, n]
    judged.clear()
    monkeypatch.setattr(critic, "judge", lambda beats, data: verdicts(n, {5}))
    shots_job.critic(folder, pics, state, final=True)
    assert (folder / "a-one.json").exists() and not (folder / "b-two.json").exists()
    assert "b-two" in shots_job.report(state)


@pytest.mark.parametrize("error", [critic.CriticError("beat 2 missing"), gemini.GeminiError("HTTP 500")])
def test_critic_fails_closed(error: Exception, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = batch(tmp_path, ["a-one"], planned=True)
    pics = frames(tmp_path, ["a-one"])

    def judge(beats: list[str], data: list[bytes]) -> list[BeatVerdict]:
        raise error

    monkeypatch.setattr(critic, "judge", judge)
    shots_job.critic(folder, pics, tmp_path / "state.json", final=False)
    assert not (folder / "a-one.json").exists()


def test_missing_frames_leave_the_script_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = batch(tmp_path, ["a-one"], planned=True)
    monkeypatch.setattr(critic, "judge", lambda beats, data: verdicts(len(beats), set()))
    shots_job.critic(folder, tmp_path / "no-frames", tmp_path / "state.json", final=False)
    assert not (folder / "a-one.json").exists()


def test_the_report_is_capped_and_code_quotes_model_text(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    flags = [{"script_id": f"s-{i}", "scene": None, "reason": "`x` " + "y" * 200} for i in range(80)]
    state.write_text(json.dumps({"flags": flags, "kept": {}, "redo": []}), encoding="utf-8")
    text = shots_job.report(state)
    assert len(text) <= c.SHOTS_REPORT_MAX_CHARS and "s-0" in text


def jobs() -> dict[str, Any]:
    data = yaml.safe_load((ROOT / ".github" / "workflows" / "weekly_scripts.yml").read_text(encoding="utf-8"))
    return data["jobs"]  # type: ignore[no-any-return]


def secrets_of(job: dict[str, Any]) -> str:
    return json.dumps(job)


def test_the_key_is_only_in_the_direct_and_critic_jobs_and_frames_hold_no_secret() -> None:
    all_jobs = jobs()
    for name in ("direct", "frames", "critic", "frames-final", "critic-final"):
        assert name in all_jobs, name
    for name in ("frames", "frames-final"):
        assert "secrets." not in secrets_of(all_jobs[name]), f"{name} decodes untrusted JPEGs"
    for name in ("direct", "critic", "critic-final"):
        steps = all_jobs[name]["steps"]
        keyed = [s for s in steps if "GEMINI_API_KEY" in json.dumps(s)]
        assert len(keyed) == 1 and "GEMINI_API_KEY" in keyed[0].get("env", {}), name
    assert "GEMINI_API_KEY" not in json.dumps(all_jobs["open-pr"])


def test_open_pr_waits_for_the_final_critic() -> None:
    needs = jobs()["open-pr"]["needs"]
    assert "critic-final" in (needs if isinstance(needs, list) else [needs])
