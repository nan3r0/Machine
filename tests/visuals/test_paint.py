"""Painting a batch for Workflow A (task p3c-paint). flux_cf.generate_image is always a fake."""

import json
from pathlib import Path

import pytest

from pipeline import constants as c
from pipeline.schema import Script
from pipeline.visuals import flux_cf, paint

ROOT = Path(__file__).resolve().parents[2]
PAINT_DEMO = ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json"
JPEG = b"\xff\xd8\xff fake jpeg for "


def script(script_id: str, prompts: dict[int, str]) -> Script:
    """paint-demo with its id changed and `image` only on the given 0-based scenes."""
    raw = json.loads(PAINT_DEMO.read_text(encoding="utf-8"))
    raw["id"] = script_id
    for i, scene in enumerate(raw["scenes"]):
        scene["visual"]["data"].pop("image", None)
        if i in prompts:
            scene["visual"]["data"]["image"] = prompts[i]
    return Script.model_validate_json(json.dumps(raw))


class Flux:
    """Records prompts; answers from `script` (a prompt -> exception or None) or with JPEG bytes."""

    def __init__(self, fail: dict[str, Exception] | None = None) -> None:
        self.prompts: list[str] = []
        self.fail = fail or {}

    def __call__(self, prompt: str) -> bytes:
        self.prompts.append(prompt)
        if prompt in self.fail:
            raise self.fail[prompt]
        return JPEG + prompt.encode()


@pytest.fixture
def flux(monkeypatch: pytest.MonkeyPatch) -> Flux:
    fake = Flux()
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    return fake


def test_one_call_per_prompt_written_by_scene_number(flux: Flux, tmp_path: Path) -> None:
    flags = paint.paint_batch([script("a", {0: "ridge", 3: "pond"}), script("b", {1: "deep"})], tmp_path)
    assert flags == []
    assert flux.prompts == ["ridge", "pond", "deep"], "in order, as written (flux_cf adds the prefix)"
    assert (tmp_path / "a" / "1.jpg").read_bytes() == JPEG + b"ridge"
    assert (tmp_path / "a" / "4.jpg").read_bytes() == JPEG + b"pond"
    assert (tmp_path / "b" / "2.jpg").read_bytes() == JPEG + b"deep"
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == ["1.jpg", "4.jpg"]


def test_a_failed_image_is_skipped_and_flagged(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = Flux({"pond": flux_cf.FluxError("HTTP 500")})
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    flags = paint.paint_batch([script("a", {0: "ridge", 3: "pond", 4: "ice"})], tmp_path)
    assert fake.prompts == ["ridge", "pond", "ice"], "one failure does not stop the batch"
    assert [(f.script_id, f.scene) for f in flags] == [("a", 3)]
    assert not (tmp_path / "a" / "4.jpg").exists()
    assert (tmp_path / "a" / "5.jpg").exists()


def test_quota_stops_the_batch_at_once_and_flags_every_prompt_left(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    fake = Flux({"pond": flux_cf.FluxQuotaError("daily free allocation")})
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    flags = paint.paint_batch([script("a", {0: "ridge", 3: "pond", 4: "ice"}), script("b", {0: "deep"})],
                              tmp_path)
    assert fake.prompts == ["ridge", "pond"]
    assert [(f.script_id, f.scene) for f in flags] == [("a", 3), ("a", 4), ("b", 0)]
    assert not (tmp_path / "b").exists() or not any((tmp_path / "b").iterdir())


def test_never_more_calls_than_the_batch_cap(flux: Flux, tmp_path: Path) -> None:
    per_script = {i: f"p{i}" for i in range(6)}
    scripts = [script(f"s{n}", per_script) for n in range(c.FLUX_MAX_IMAGES_PER_BATCH // 6 + 2)]
    total = 6 * len(scripts)
    flags = paint.paint_batch(scripts, tmp_path)
    assert len(flux.prompts) == c.FLUX_MAX_IMAGES_PER_BATCH
    assert len(flags) == total - c.FLUX_MAX_IMAGES_PER_BATCH


def test_script_without_prompts_makes_no_call(flux: Flux, tmp_path: Path) -> None:
    assert paint.paint_batch([script("a", {})], tmp_path) == []
    assert flux.prompts == []


def test_image_bytes_never_reach_flags_or_output(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    fake = Flux({"pond": flux_cf.FluxError("refused")})
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    flags = paint.paint_batch([script("a", {0: "ridge", 3: "pond"})], tmp_path)
    out = capsys.readouterr()
    assert "fake jpeg" not in out.out + out.err + "".join(f.reason for f in flags)


def write_scripts(folder: Path, *scripts: Script) -> Path:
    folder.mkdir()
    for s in scripts:
        (folder / f"{s.id}.json").write_text(s.model_dump_json(), encoding="utf-8")
    return folder


def test_main_paints_a_folder_and_writes_the_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    fake = Flux({"pond": flux_cf.FluxError("HTTP 500")})
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    scripts = write_scripts(tmp_path / "queue", script("a", {0: "ridge", 3: "pond"}))
    report = tmp_path / "paint.md"
    assert paint.main([str(scripts), str(tmp_path / "images"), str(report)]) == 0
    assert (tmp_path / "images" / "a" / "1.jpg").exists()
    lines = [line for line in report.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 1 and lines[0].startswith("- ") and "a" in lines[0]


def test_main_refuses_a_missing_folder_or_a_bad_script(
    flux: Flux, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    report = tmp_path / "paint.md"
    assert paint.main([str(tmp_path / "nope"), str(tmp_path / "images"), str(report)]) == 2
    bad = tmp_path / "queue"
    bad.mkdir()
    (bad / "x.json").write_text("{not json", encoding="utf-8")
    assert paint.main([str(bad), str(tmp_path / "images"), str(report)]) == 2
    assert capsys.readouterr().err
    assert flux.prompts == []


def test_acceptance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """paint-demo's six prompts become six files; a quota stop part way flags the rest."""
    demo = Script.model_validate_json(PAINT_DEMO.read_text(encoding="utf-8"))
    prompts = [s.visual.data["image"] for s in demo.scenes]
    fake = Flux({prompts[4]: flux_cf.FluxQuotaError("daily free allocation")})
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    flags = paint.paint_batch([demo], tmp_path)
    assert fake.prompts == prompts[:5]
    assert sorted(p.name for p in (tmp_path / demo.id).iterdir()) == ["1.jpg", "2.jpg", "3.jpg", "4.jpg"]
    assert [f.scene for f in flags] == [4, 5]
