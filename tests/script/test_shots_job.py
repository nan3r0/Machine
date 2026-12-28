"""Locked tests of pipeline/script/shots_job.py (task p3h-shots-job; board plans since p3i-director, by
p3i-scene-contracts). director, critic and the frames are faked; scripts are the antikythera board fixture
without its plan. Its workflow jobs: tests/test_weekly_shots.py.
"""

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.schema import BeatVerdict, BoardPlan, Script
from pipeline.script import director, gemini, shots_job
from pipeline.visuals import critic
from tests.visuals.board import plans

ROOT = Path(__file__).resolve().parents[2]
JPEG = b"\xff\xd8\xff" + b"\x00" * 8


def script() -> Script:
    return plans.antikythera()


def plan() -> BoardPlan:
    board = script().board
    assert board is not None
    return board


def batch(tmp_path: Path, ids: list[str], planned: bool = False) -> Path:
    folder = tmp_path / "scripts"
    folder.mkdir()
    for i in ids:
        sc = script().model_copy(update={"id": i, "board": plan() if planned else None})
        (folder / f"{i}.json").write_text(sc.model_dump_json(), encoding="utf-8")
    return folder


def frames(tmp_path: Path, ids: list[str]) -> Path:
    folder = tmp_path / "frames"
    n = len(plan().beats)
    for i in ids:
        (folder / i).mkdir(parents=True)
        for b in range(n):
            (folder / i / f"{b}.jpg").write_bytes(JPEG)
    return folder


def load(folder: Path, i: str) -> Script:
    return Script.model_validate_json((folder / f"{i}.json").read_text(encoding="utf-8"))


def test_direct_writes_plans_and_leaves_out_failures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = batch(tmp_path, ["a-one", "b-two", "c-three"])

    def fake(sc: Script) -> Any:
        if sc.id == "b-two":
            raise director.DirectorError("beat 3: kind repeats")
        return plan()

    monkeypatch.setattr(director, "direct", fake)
    state = tmp_path / "state.json"
    assert shots_job.direct(folder, state) == 2
    assert load(folder, "a-one").board == plan() and not (folder / "b-two.json").exists()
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
    n = len(plan().beats)
    judged: list[int] = []

    def judge(beats: list[str], data: list[bytes]) -> list[BeatVerdict]:
        judged.append(len(beats))
        return verdicts(n, {3} if len(judged) == 2 else set())

    monkeypatch.setattr(critic, "judge", judge)
    monkeypatch.setattr(director, "redo", lambda sc, v: sc.board)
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


@pytest.mark.parametrize("kind", ["too big", "folder", "link"])
def test_an_odd_frame_counts_as_missing(kind: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids = ["a-one", "b-two"]
    folder, pics = batch(tmp_path, ids, planned=True), frames(tmp_path, ids)
    odd = pics / "a-one" / "1.jpg"
    odd.unlink()
    if kind == "too big":
        odd.write_bytes(JPEG.ljust(c.CRITIC_FRAME_MAX_BYTES + 1, b"x"))
    elif kind == "folder":
        odd.mkdir()
    else:
        try:
            odd.symlink_to(pics / "b-two" / "1.jpg")
        except OSError:
            pytest.skip("this account may not make links (Windows)")
    read = Path.read_bytes

    def small(self: Path) -> bytes:
        assert self.stat().st_size <= c.CRITIC_FRAME_MAX_BYTES, "read before its size was checked"
        return read(self)

    judged: list[int] = []

    def judge(beats: list[str], data: list[bytes]) -> list[BeatVerdict]:
        judged.append(len(data))
        return verdicts(len(beats), set())

    monkeypatch.setattr(Path, "read_bytes", small)
    monkeypatch.setattr(critic, "judge", judge)
    state = tmp_path / "state.json"
    assert shots_job.critic(folder, pics, state, final=False) == 1
    assert len(judged) == 1 and [p.stem for p in folder.glob("*.json")] == ["b-two"]
    assert "a-one" in shots_job.report(state)


def test_the_report_is_capped_and_code_quotes_model_text(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    flags = [{"script_id": f"s-{i}", "scene": None, "reason": "`x` " + "y" * 200} for i in range(80)]
    state.write_text(json.dumps({"flags": flags, "kept": {}, "redo": []}), encoding="utf-8")
    text = shots_job.report(state)
    assert len(text) <= c.SHOTS_REPORT_MAX_CHARS and "s-0" in text


def test_a_quota_stop_keeps_what_was_directed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = batch(tmp_path, ["a-one", "b-two", "c-three"])
    calls: list[str] = []

    def fake(sc: Script) -> Any:
        calls.append(sc.id)
        if sc.id == "b-two":
            raise gemini.GeminiQuotaError("per day")
        return plan()

    monkeypatch.setattr(director, "direct", fake)
    state = tmp_path / "state.json"
    assert shots_job.direct(folder, state) == 1
    assert calls == ["a-one", "b-two"] and [p.stem for p in folder.glob("*.json")] == ["a-one"]
    assert all(name in shots_job.report(state) for name in ("b-two", "c-three"))


@pytest.mark.parametrize("where", ["judge", "redo"])
def test_a_quota_stop_keeps_what_was_judged(where: str, tmp_path: Path,
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    ids = ["a-one", "b-two", "c-three"]
    folder, pics = batch(tmp_path, ids, planned=True), frames(tmp_path, ids)
    calls: list[int] = []

    def judge(beats: list[str], data: list[bytes]) -> list[BeatVerdict]:
        calls.append(1)
        if len(calls) == 2 and where == "judge":
            raise gemini.GeminiQuotaError("per day")
        return verdicts(len(beats), {1} if len(calls) == 2 else set())

    def redo(sc: Script, failed: list[BeatVerdict]) -> Any:
        raise gemini.GeminiQuotaError("per day")

    monkeypatch.setattr(critic, "judge", judge)
    monkeypatch.setattr(director, "redo", redo)
    state = tmp_path / "state.json"
    assert shots_job.critic(folder, pics, state, final=False) == 1
    assert len(calls) == 2 and [p.stem for p in folder.glob("*.json")] == ["a-one"]
    assert all(name in shots_job.report(state) for name in ids)


def test_one_bad_answer_loses_one_script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids = ["a-one", "b-two", "c-three"]
    folder, pics = batch(tmp_path, ids, planned=True), frames(tmp_path, ids)
    calls: list[int] = []

    def judge(beats: list[str], data: list[bytes]) -> list[BeatVerdict]:
        calls.append(1)
        if len(calls) == 1:
            raise critic.CriticError("beat 2 missing")
        return verdicts(len(beats), {1} if len(calls) == 2 else set())

    def redo(sc: Script, failed: list[BeatVerdict]) -> Any:
        raise director.DirectorError("beat 3: kind repeats")

    monkeypatch.setattr(critic, "judge", judge)
    monkeypatch.setattr(director, "redo", redo)
    state = tmp_path / "state.json"
    assert shots_job.critic(folder, pics, state, final=False) == 1
    assert [p.stem for p in folder.glob("*.json")] == ["c-three"]
    text = shots_job.report(state)
    assert "beat 2 missing" in text and "kind repeats" in text and "c-three" in text


def test_a_script_rejected_twice_is_named_with_its_beat(tmp_path: Path,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    folder, pics = batch(tmp_path, ["a-one"], planned=True), frames(tmp_path, ["a-one"])
    monkeypatch.setattr(critic, "judge", lambda beats, data: verdicts(len(beats), {5}))
    monkeypatch.setattr(director, "redo", lambda sc, v: sc.board)
    state = tmp_path / "state.json"
    for final in (False, True):
        shots_job.critic(folder, pics, state, final=final)
    [line] = [x for x in shots_job.report(state).splitlines() if "a-one" in x]
    assert "cut off" in line and "5" in line and not list(folder.glob("*.json"))


def test_calls_are_capped_and_a_script_without_a_board_is_left_out(tmp_path: Path,
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    ids = [f"s-{i}" for i in range(c.CRITIC_MAX_CALLS_PER_BATCH + 2)]
    folder, pics = batch(tmp_path, ids), frames(tmp_path, ids)
    monkeypatch.setattr(director, "direct", lambda sc: plan())
    monkeypatch.setattr(critic, "judge", lambda beats, data: verdicts(len(beats), set()))
    state = tmp_path / "state.json"
    most = c.DIRECTOR_MAX_CALLS_PER_BATCH // c.DIRECTOR_ATTEMPTS
    assert shots_job.direct(folder, state) == most and len(list(folder.glob("*.json"))) == most
    for path in folder.glob("*.json"):
        path.unlink()
    for i in ids:
        sc = script().model_copy(update={"id": i, "board": None if i == "s-0" else plan()})
        (folder / f"{i}.json").write_text(sc.model_dump_json(), encoding="utf-8")
    assert shots_job.critic(folder, pics, state, final=False) == c.CRITIC_MAX_CALLS_PER_BATCH
    assert not (folder / "s-0.json").exists()


def test_only_board_changes_in_a_script_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """open-pr compares the rest with what validate checked; a default written out is a change."""
    raw = {k: v for k, v in json.loads(plans.ANTIKYTHERA.read_text(encoding="utf-8")).items() if k != "board"}
    raw.pop("schema_version", None)
    folder = tmp_path / "scripts"
    folder.mkdir()
    path = folder / f"{raw['id']}.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(director, "direct", lambda sc: plan())
    state = tmp_path / "state.json"
    shots_job.direct(folder, state)
    first = plan()
    other = first.model_copy(update={"beats": [first.beats[0].model_copy(update={"scenery": "land"}),
                                               *first.beats[1:]]})
    for n, expected in enumerate((first, other)):
        found = json.loads(path.read_text(encoding="utf-8"))
        assert found.pop("board") == expected.model_dump(mode="json") and found == raw
        monkeypatch.setattr(critic, "judge", lambda beats, data: verdicts(len(beats), {0}))
        monkeypatch.setattr(director, "redo", lambda sc, v: other)
        shots_job.critic(folder, frames(tmp_path / str(n), [raw["id"]]), state, final=False)


HOSTILE = ["`x` <img src=x> @someone", "a\n## Approved\n- b", "```\n</details>", "[x](http://e.example)",
           "a\r::error::b", "\u202eevil\u2028# c", "<!-- ", "``", "`", " ", "\x1b[2J", "caf\u00e9 | x",
           "a ##[add-mask]1", "a ##[set-output name=redo]true", "###[error]x", "####[add-mask]1"]


def test_hostile_text_stays_in_inline_code(tmp_path: Path) -> None:
    """Each entry is one line; outside inline code there are only plain words."""
    state = tmp_path / "state.json"
    flags = [{"script_id": f"s-{i}", "scene": None, "reason": text} for i, text in enumerate(HOSTILE)]
    flags += [{"script_id": text, "scene": None, "reason": "ok"} for text in [*HOSTILE[:4], *HOSTILE[-4:]]]
    state.write_text(json.dumps({"flags": flags, "kept": {"a-one": 12}, "redo": []}), encoding="utf-8")
    text = shots_job.report(state)
    lines = text.splitlines()
    assert len(lines) == len(flags) + 1 and re.fullmatch(r"[\n -~]*", text)
    assert "##[" not in text, "the runner would run it"
    for line in lines:
        outside = re.sub(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", "", line)
        assert re.fullmatch(r"- [\w ,.:;()-]*", outside), line
    assert any("a-one" in line and "12" in line for line in lines)


def test_a_cut_report_counts_the_rest(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    flags = [{"script_id": f"s-{i}", "scene": None, "reason": "y" * 100} for i in range(80)]
    state.write_text(json.dumps({"flags": flags, "kept": {}, "redo": []}), encoding="utf-8")
    *shown, last = shots_job.report(state).strip().splitlines()
    assert shown and str(80 - len(shown)) in last


def test_the_command_line(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """All three modes; --final reaches the critic; every script left out is still exit 0."""
    folder, pics = batch(tmp_path, ["a-one"]), frames(tmp_path, ["a-one"])
    state, target = tmp_path / "new" / "state.json", tmp_path / "other" / "report.md"
    monkeypatch.setattr(director, "direct", lambda sc: plan())
    monkeypatch.setattr(director, "redo", lambda sc, v: sc.board)
    monkeypatch.setattr(critic, "judge", lambda beats, data: verdicts(len(beats), {5}))
    assert shots_job.main(["direct", str(folder), str(state)]) == 0
    assert load(folder, "a-one").board is not None
    assert shots_job.main(["critic", str(folder), str(pics), str(state)]) == 0
    assert (folder / "a-one.json").exists(), "without --final a rejected script gets a new plan"
    assert shots_job.main(["critic", str(folder), str(pics), str(state), "--final"]) == 0
    assert not (folder / "a-one.json").exists()
    assert shots_job.main(["report", str(state), str(target)]) == 0
    assert target.read_text(encoding="utf-8").strip() == shots_job.report(state).strip()


@pytest.mark.parametrize("case", ["no scripts folder", "no frames folder", "bad script"])
def test_the_command_line_refuses_bad_input(case: str, tmp_path: Path,
                                            capsys: pytest.CaptureFixture[str]) -> None:
    folder, pics = batch(tmp_path, ["a-one"], planned=True), frames(tmp_path, ["a-one"])
    if case == "bad script":
        raw = json.loads((folder / "a-one.json").read_text(encoding="utf-8"))
        raw["x ####[add-mask]1\n::error::planted"] = 1
        (folder / "a-one.json").write_text(json.dumps(raw), encoding="utf-8")
    scripts_dir = tmp_path / "none" if case == "no scripts folder" else folder
    frames_dir = tmp_path / "none" if case == "no frames folder" else pics
    state = str(tmp_path / "state.json")
    assert shots_job.main(["critic", str(scripts_dir), str(frames_dir), state]) == 2
    if case != "no frames folder":
        capsys.readouterr()
        assert shots_job.main(["direct", str(scripts_dir), state]) == 2
    error = capsys.readouterr().err.strip()
    assert len(error.splitlines()) == 1 and "##[" not in error


def test_the_module_runs(tmp_path: Path) -> None:
    """The workflow calls it with python -m; without a main guard that exits 0 and does nothing."""
    state, target = tmp_path / "state.json", tmp_path / "report.md"
    state.write_text(json.dumps({"flags": [], "kept": {"a-one": 12}, "redo": []}), encoding="utf-8")
    args = [sys.executable, "-m", "pipeline.script.shots_job", "report", str(state), str(target)]
    assert subprocess.run(args, cwd=ROOT, timeout=60).returncode == 0
    assert "a-one" in target.read_text(encoding="utf-8")
