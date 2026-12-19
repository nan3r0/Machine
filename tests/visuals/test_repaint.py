"""Locked tests of the repaint dispatch (task p3h-repaint): preflight.failing_sprites names the sprites to
paint again, paint.repaint paints only those with the stricter SPRITE_STYLE_PREFIX, and weekly_scripts.yml
has a repaint mode whose decoding job holds no secret.
"""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from pipeline import constants as c
from pipeline.schema import CastMember, Script
from pipeline.visuals import flux_cf, paint
from pipeline.visuals.toon import preflight, sprites
from pipeline.visuals.toon.types import ToonError
from tests.visuals.shots.kit import script

ROOT = Path(__file__).resolve().parents[2]


def two() -> list[Script]:
    a = script().model_copy(update={"id": "a-one", "shots": None,
                                    "cast": [CastMember(id="ship", prompt="a ship"),
                                             CastMember(id="whale", prompt="a whale")]})
    b = a.model_copy(update={"id": "b-two", "cast": [CastMember(id="rock", prompt="a rock")]})
    return [a, b]


def test_failing_sprites_names_missing_and_unkeyable_ones(tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    for sid, cid in (("a-one", "ship"), ("a-one", "whale"), ("b-two", "rock")):
        (tmp_path / sid).mkdir(exist_ok=True)
        if cid != "whale":
            (tmp_path / sid / f"{cid}.jpg").write_bytes(b"jpeg")

    def decode(path: Path) -> Any:
        if path.name == "rock.jpg":
            raise ToonError("bad jpeg")
        return "ok"

    monkeypatch.setattr(sprites, "decode", decode)
    good = type("Report", (), {"ok": True, "failures": []})()
    monkeypatch.setattr(sprites, "key", lambda img: (None, None, good))
    assert preflight.failing_sprites(two(), tmp_path) == [("a-one", "whale"), ("b-two", "rock")]


class Flux:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def __call__(self, prompt: str, style_prefix: str = c.FLUX_STYLE_PREFIX) -> bytes:
        self.calls.append((prompt, style_prefix))
        return b"\xff\xd8\xff new"


def test_repaint_paints_only_the_targets_with_the_sprite_prefix(tmp_path: Path,
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    flux = Flux()
    monkeypatch.setattr(flux_cf, "generate_image", flux)
    (tmp_path / "a-one").mkdir()
    (tmp_path / "a-one" / "ship.jpg").write_bytes(b"old ship")
    (tmp_path / "a-one" / "whale.jpg").write_bytes(b"old whale")
    flags = paint.repaint(two(), tmp_path, [("a-one", "whale")])
    assert flags == [] and flux.calls == [("a whale", c.SPRITE_STYLE_PREFIX)]
    assert (tmp_path / "a-one" / "whale.jpg").read_bytes() == b"\xff\xd8\xff new"
    assert (tmp_path / "a-one" / "ship.jpg").read_bytes() == b"old ship"


def test_an_unknown_target_is_flagged_without_a_call(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    flux = Flux()
    monkeypatch.setattr(flux_cf, "generate_image", flux)
    flags = paint.repaint(two(), tmp_path, [("a-one", "kraken"), ("z-zed", "ship")])
    assert len(flags) == 2 and flux.calls == []


def test_a_failed_repaint_keeps_the_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(prompt: str, style_prefix: str = "") -> bytes:
        raise flux_cf.FluxError("HTTP 500")

    monkeypatch.setattr(flux_cf, "generate_image", broken)
    (tmp_path / "b-two").mkdir()
    (tmp_path / "b-two" / "rock.jpg").write_bytes(b"old rock")
    flags = paint.repaint(two(), tmp_path, [("b-two", "rock")])
    assert len(flags) == 1 and "rock" in flags[0].reason
    assert (tmp_path / "b-two" / "rock.jpg").read_bytes() == b"old rock"


@pytest.mark.parametrize("line", ["a-one/../../etc", "A-ONE/ship", "a-one/ship;rm", "a-one"])
def test_main_refuses_bad_target_lines(line: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    flux = Flux()
    monkeypatch.setattr(flux_cf, "generate_image", flux)
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    for sc in two():
        (scripts_dir / f"{sc.id}.json").write_text(sc.model_dump_json(), encoding="utf-8")
    targets = tmp_path / "targets.txt"
    targets.write_text(f"a-one/ship\n{line}\n", encoding="utf-8")
    args = ["--only", str(targets), str(scripts_dir), str(tmp_path / "img"), str(tmp_path / "r.md")]
    code = paint.main(args)
    assert code == 2 and flux.calls == []


def test_the_workflow_has_a_repaint_mode_and_its_list_job_holds_no_secret() -> None:
    data = yaml.safe_load((ROOT / ".github" / "workflows" / "weekly_scripts.yml").read_text(encoding="utf-8"))
    on = data.get("on", data.get(True))
    assert on["workflow_dispatch"]["inputs"]["repaint"]["type"] == "boolean"
    job = data["jobs"]["repaint-list"]
    assert "secrets." not in json.dumps(job)
    assert "preflight" in json.dumps(job) and "--list" in json.dumps(job)


def test_main_paints_the_listed_targets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    flux = Flux()
    monkeypatch.setattr(flux_cf, "generate_image", flux)
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    for sc in two():
        (scripts_dir / f"{sc.id}.json").write_text(sc.model_dump_json(), encoding="utf-8")
    targets = tmp_path / "targets.txt"
    targets.write_text("a-one/ship\n", encoding="utf-8")
    args = ["--only", str(targets), str(scripts_dir), str(tmp_path / "img"), str(tmp_path / "r.md")]
    assert paint.main(args) == 0
    assert flux.calls == [("a ship", c.SPRITE_STYLE_PREFIX)]
    assert (tmp_path / "img" / "a-one" / "ship.jpg").is_file()
