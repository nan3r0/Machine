"""Workflow A's key check (p3g-key-check): every cast sprite of the batch is keyed, and a failed one
rejects its script with a flag for the PR body (owner T2). Keying itself is p3g-sprites' contract, so
`sprites.decode` and `sprites.key` are replaced here. Locked.
"""

import json
from pathlib import Path

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.visuals.toon import preflight, sprites
from pipeline.visuals.toon.types import ToonError

TOON = Path(__file__).resolve().parents[2] / "fixtures" / "toon" / "sample-65s.json"
CHECKS_FAILED = {"ship": ("border",), "whale": ("residue", "rim_ink")}


def toon(script_id: str, cast_ids: list[str] | None) -> Script:
    """The toon sample-65s with its id changed and a cast of these ids, or no cast for None."""
    raw = json.loads(TOON.read_text(encoding="utf-8"))
    raw["id"] = script_id
    raw["cast"] = [{"id": i, "prompt": f"{i} art"} for i in cast_ids or []]
    return Script.model_validate_json(json.dumps(raw))


def report(failures: tuple[str, ...]) -> sprites.KeyReport:
    return sprites.KeyReport("00FF00", 0, 0.3, 0.0, 0.5, failures)


@pytest.fixture
def keyed(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Fake decode and key: a decoded image's value is its index in the returned list of decoded file
    names; the cast ids in CHECKS_FAILED fail those checks."""
    decoded: list[str] = []

    def decode(jpeg: Path) -> np.ndarray:
        if jpeg.read_bytes() == b"broken":
            raise ToonError(f"ffmpeg could not decode {jpeg.name}")
        decoded.append(f"{jpeg.parent.name}/{jpeg.name}")
        return np.full((4, 4, 3), len(decoded) - 1, np.float32)

    def key(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, sprites.KeyReport]:
        cast_id = Path(decoded[int(img[0, 0, 0])]).stem
        return np.ones((4, 4), np.float32), np.zeros((4, 4), bool), report(CHECKS_FAILED.get(cast_id, ()))

    monkeypatch.setattr(sprites, "decode", decode)
    monkeypatch.setattr(sprites, "key", key)
    # dry_flags goes with p3i-retire-flat; until then main still calls it
    monkeypatch.setattr(preflight, "dry_flags", lambda scripts, images: [], raising=False)
    return decoded


def paint(images: Path, script_id: str, *cast_ids: str, data: bytes = b"jpeg") -> None:
    for cast_id in cast_ids:
        path = images / script_id / f"{cast_id}.jpg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def test_acceptance(keyed: list[str], tmp_path: Path) -> None:
    """A clean cast gives no flag; a failed key check rejects the script and names the checks."""
    paint(tmp_path, "good-one", "rock", "squid")
    paint(tmp_path, "bad-one", "ship", "rock")
    scripts = [toon("good-one", ["rock", "squid"]), toon("bad-one", ["ship", "rock"])]
    flags = preflight.key_flags(scripts, tmp_path)
    assert [(f.script_id, f.scene, f.reason) for f in flags] == [
        ("bad-one", None, "rejected, sprite ship: key check failed (border)")
    ]
    assert keyed == ["good-one/rock.jpg", "good-one/squid.jpg", "bad-one/ship.jpg", "bad-one/rock.jpg"]


def test_every_failed_check_is_named_in_check_order(keyed: list[str], tmp_path: Path) -> None:
    paint(tmp_path, "a-case", "whale")
    [flag] = preflight.key_flags([toon("a-case", ["whale"])], tmp_path)
    assert flag.reason == "rejected, sprite whale: key check failed (residue, rim_ink)"


def test_a_missing_sprite_rejects_its_script(keyed: list[str], tmp_path: Path) -> None:
    paint(tmp_path, "a-case", "rock")
    flags = preflight.key_flags([toon("a-case", ["squid", "rock"])], tmp_path)
    assert [f.reason for f in flags] == ["rejected, sprite squid: not painted"]


def test_a_sprite_that_does_not_decode_rejects_its_script(keyed: list[str], tmp_path: Path) -> None:
    paint(tmp_path, "a-case", "rock", data=b"broken")
    [flag] = preflight.key_flags([toon("a-case", ["rock"])], tmp_path)
    assert flag.reason == "rejected, sprite rock: ffmpeg could not decode rock.jpg"


def test_a_long_decode_error_is_clipped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def decode(jpeg: Path) -> np.ndarray:
        raise ToonError("x" * 500)

    monkeypatch.setattr(sprites, "decode", decode)
    paint(tmp_path, "a-case", "rock")
    [flag] = preflight.key_flags([toon("a-case", ["rock"])], tmp_path)
    assert flag.reason.startswith("rejected, sprite rock: x") and len(flag.reason) == c.REASON_MAX_CHARS


def test_a_script_without_a_cast_is_not_keyed(keyed: list[str], tmp_path: Path) -> None:
    paint(tmp_path, "old-look", "rock")
    assert preflight.key_flags([toon("old-look", None)], tmp_path) == []
    assert keyed == []


def write_scripts(folder: Path, *scripts: Script) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for script in scripts:
        (folder / f"{script.id}.json").write_text(script.model_dump_json(), encoding="utf-8")


def test_main_writes_one_line_per_flag(
    keyed: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_scripts(tmp_path / "scripts", toon("bad-one", ["ship", "squid"]), toon("good-one", ["rock"]))
    paint(tmp_path / "images", "bad-one", "ship")
    paint(tmp_path / "images", "good-one", "rock")
    out = tmp_path / "out" / "keys" / "report.md"
    assert preflight.main([str(tmp_path / "scripts"), str(tmp_path / "images"), str(out)]) == 0
    expected = (
        "- bad-one: rejected, sprite ship: key check failed (border)\n"
        "- bad-one: rejected, sprite squid: not painted\n"
    )
    assert out.read_text(encoding="utf-8") == expected
    assert expected in capsys.readouterr().out


def test_main_writes_an_empty_report_when_every_sprite_keys(keyed: list[str], tmp_path: Path) -> None:
    write_scripts(tmp_path / "scripts", toon("good-one", ["rock"]))
    paint(tmp_path / "images", "good-one", "rock")
    out = tmp_path / "report.md"
    assert preflight.main([str(tmp_path / "scripts"), str(tmp_path / "images"), str(out)]) == 0
    assert out.read_text(encoding="utf-8") == ""


@pytest.mark.parametrize("case", ["args", "folder", "json"])
def test_main_refuses_bad_input(keyed: list[str], tmp_path: Path, case: str) -> None:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    if case == "json":
        (scripts / "bad.json").write_text("{not json", encoding="utf-8")
    argv = [str(scripts if case != "folder" else tmp_path / "nope"), str(tmp_path), str(tmp_path / "r.md")]
    assert preflight.main(argv[:2] if case == "args" else argv) == 2
