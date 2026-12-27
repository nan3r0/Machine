"""Fixtures and a clone builder the Workflow A shell tests share (moved from tests/test_weekly_respec.py when
p3i-weekly-text-tests removed the respec mode's tests)."""

import json
import shutil
from pathlib import Path

import pytest

from tests.test_weekly_hardening import ROOT, git, write

APPROVED = "queue/approved"
SAMPLE = ROOT / APPROVED / "sample-65s.json"
PAINTED = ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json"
TOON = ROOT / "tests" / "fixtures" / "toon" / "paint-demo.json"
# paint-demo under two names; the copy step only compares JSON and the sprite paths key on the file name.
DEMOS = ("paint-demo", "paint-demo-two")
needs_jq = pytest.mark.skipif(not shutil.which("jq"), reason="the copy step compares JSON with jq")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def approved(name: str) -> str:
    return f"{APPROVED}/{name}.json"


def sprites(name: str) -> list[str]:
    return [f"{name}/{member['id']}.jpg" for member in json.loads(text(TOON))["cast"]]


def checkout(tmp_path: Path, main: dict[str, str],
             artifact: dict[str, str] | None) -> tuple[Path, Path, str]:
    """A clone whose main holds `main` (path -> text) and the downloaded artifact holding
    `artifact` plus pr_body.md, or no artifact when it is None. Returns the work tree, the
    bare remote and the base commit."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    shutil.copy(ROOT / ".gitignore", repo / ".gitignore")
    for name, body in main.items():
        write(repo / name, body)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "remote", "add", "origin", str(remote))
    runner = tmp_path / "runner" / "artifact"
    if artifact is not None:
        for name, body in {**artifact, "out/batch/pr_body.md": "respec body\n"}.items():
            write(runner / name, body)
    return repo, remote, git(repo, "rev-parse", "HEAD").strip()
