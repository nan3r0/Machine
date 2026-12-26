"""The `python` of tests/weekly_chain.py: stands in for the commands the shot jobs run, to the docstrings of
pipeline/script/shots_job.py and pipeline/visuals/shots/__init__.py, and logs each call with what is wrong
about how it was made. Standard library only; run with -I.

The plan (JSON): `batch` the ids this run may direct, `direct`, `frames`, `critic`, `final` and
`final_frames` the ids that fail at that step, `redo` the ids the critic sends back, `invalid` whether the
queue check fails.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

PLAN = json.loads(Path(os.environ["FAKE_PLAN"]).read_text(encoding="utf-8"))
JOB = os.environ["FAKE_JOB"]
MARKER = "planted-marker"
problems: list[str] = []


def scripts(folder: str) -> dict[Path, dict[str, Any]]:
    return {p: json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(folder).glob("*.json"))}


def save(path: Path, script: dict[str, Any]) -> None:
    path.write_text(json.dumps(script, indent=2) + "\n", encoding="utf-8")


def load_state(path: Path) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]
    if JOB != "direct":
        problems.append("the state of the job before is missing")
    return {"flags": [], "kept": {}, "redo": []}


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state), encoding="utf-8")


def drop(path: Path, state: dict[str, Any], reason: str) -> None:
    path.unlink()
    state["flags"].append({"script_id": path.stem, "scene": None, "reason": reason})


def picture(script: dict[str, Any]) -> bytes:
    return b"\xff\xd8\xff" + json.dumps(script["shots"], sort_keys=True).encode()


def direct(folder: str, state_file: str) -> int:
    state = load_state(Path(state_file))
    for path, script in scripts(folder).items():
        if path.stem not in PLAN["batch"]:
            problems.append(f"directs {path.stem}, which is not of this run")
        if path.stem in PLAN.get("direct", []):
            drop(path, state, "direct said no")
        elif not script.get("shots"):
            save(path, {**script, "shots": {"version": 1}})
    save_state(Path(state_file), state)
    return 0


def critic(folder: str, frames: str, state_file: str, *flags: str) -> int:
    if not Path(frames).is_dir() or not Path(folder).is_dir():
        print("folder not found", file=sys.stderr)
        return 2
    state, final = load_state(Path(state_file)), flags == ("--final",)
    for path, script in scripts(folder).items():
        if path.stem not in PLAN["batch"]:
            problems.append(f"judges {path.stem}, which is not of this run")
        if final and path.stem not in state["redo"]:
            continue
        frame = Path(frames, path.stem, "0.jpg")
        if not frame.exists():
            drop(path, state, "no frames")
        elif frame.read_bytes() != picture(script):
            problems.append(f"judges {path.stem} on frames of another plan")
        elif path.stem in PLAN.get("final" if final else "critic", []):
            drop(path, state, "critic said no")
        elif not final and path.stem in PLAN.get("redo", []):
            save(path, {**script, "shots": {"version": 2}})
            state["redo"].append(path.stem)
        else:
            state["kept"][path.stem] = 12
    save_state(Path(state_file), state)
    return 0


def report(state_file: str, target: str) -> int:
    state = load_state(Path(state_file))
    lines = [f"- {i}: kept, {n} beats passed" for i, n in state["kept"].items()]
    lines += [f"- {f['script_id']}: left out, {f['reason']}" for f in state["flags"]]
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    Path(target).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


def frames(folder: str, images: str, out: str) -> int:
    if not Path(os.environ["FFMPEG_MARK"]).exists():
        problems.append("FFmpeg is not installed")
    if not list(Path("assets/fonts").glob("*")):
        problems.append("not run from the repo root: no assets/fonts")
    if Path(out).exists() and any(Path(out).iterdir()):
        problems.append("the output folder is not empty")
    if not Path(folder).is_dir() or not Path(images).is_dir():
        print("folder not found", file=sys.stderr)
        return 2
    seen_file = Path(os.environ["FFMPEG_MARK"]).with_name("checked.json")
    checked = json.loads(seen_file.read_text(encoding="utf-8")) if seen_file.exists() else {}
    failing = PLAN.get("frames" if JOB == "frames" else "final_frames", [])
    for path, script in scripts(folder).items():
        if not script.get("shots"):
            continue
        if checked.get(path.stem) != script:
            problems.append(f"renders {path.stem}, which the queue check did not see")
        missing = [m["id"] for m in script["cast"] if not Path(images, path.stem, f"{m['id']}.jpg").is_file()]
        if missing or path.stem in failing:
            print(f"{path.stem}: cannot draw {missing}", file=sys.stderr)
            continue
        Path(out, path.stem).mkdir(parents=True, exist_ok=True)
        Path(out, path.stem, "0.jpg").write_bytes(picture(script))
    return 0


def queue_check() -> int:
    seen = {p.stem: s for p, s in scripts("queue/approved").items()}
    Path(os.environ["FFMPEG_MARK"]).with_name("checked.json").write_text(json.dumps(seen), encoding="utf-8")
    return 1 if PLAN.get("invalid") else 0


def planted_here() -> list[str]:
    names = ["conftest.py", "pytest.py", "pyproject.toml", "pipeline/x.py", "pipeline/constants.py",
             "tests/test_queue_scripts.py", ".git/config", ".git/hooks/pre-commit"]
    return [n for n in names if Path(n).is_file() and MARKER in Path(n).read_text(encoding="utf-8")]


def main(args: list[str]) -> int:
    commands = {"direct": direct, "critic": critic, "report": report}
    if args[:2] == ["-m", "pip"]:
        return 0
    if planted := planted_here():
        problems.append(f"code from an artifact is importable: {planted}")
    if "PYTHONPATH" in os.environ and str(Path(os.environ["RUNNER_TEMP"])) in os.environ["PYTHONPATH"]:
        problems.append("PYTHONPATH points at downloads")
    if args[:2] == ["-m", "pytest"]:
        return queue_check()
    if args[:2] == ["-m", "pipeline.visuals.shots"]:
        return frames(*args[2:])
    if args[:2] == ["-m", "pipeline.script.shots_job"] and args[2] in commands:
        return commands[args[2]](*args[3:])
    problems.append(f"unknown command {args}")
    return 3


if __name__ == "__main__":
    code = main(sys.argv[1:])
    with Path(os.environ["FAKE_LOG"]).open("a", encoding="utf-8") as log:
        log.write(json.dumps({"job": JOB, "args": sys.argv[1:], "code": code, "problems": problems}) + "\n")
    sys.exit(code)
