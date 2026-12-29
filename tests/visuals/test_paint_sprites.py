"""Cast sprites in the paint job (task p3g-paint-sprites; .harness/handoffs/p3g-toon-port-plan.md).

A script with a cast gets one Flux call per cast member, in cast order, sent with
SPRITE_STYLE_PREFIX in place of the painting prefix, and its raw bytes go to
<images_dir>/<script id>/<cast id>.jpg. A script without a cast paints nothing (scene paintings
went with p3i-scene-contracts). Calls, caps, quota and errors share one batch; a sprite flag has
scene None and names the cast id, so the owner can reword that prompt. The report `main` writes is capped at
PAINT_REPORT_MAX_CHARS, since open-pr appends it to a batch body of up to PR_BODY_MAX_CHARS.
"""

import json
from pathlib import Path

import pytest

from pipeline import constants as c
from pipeline.schema import Flag, Script
from pipeline.visuals import flux_cf, paint
from tests.visuals.test_flux_cf import envelope, install, jpeg

ROOT = Path(__file__).resolve().parents[2]
TOON = ROOT / "tests" / "fixtures" / "toon" / "paint-demo.json"
PAINTED = ROOT / "tests" / "fixtures" / "scripts" / "paint-demo.json"
JPEG = b"\xff\xd8\xff fake sprite for "


def toon(script_id: str, cast_ids: list[str] | None = None) -> Script:
    """The toon paint-demo with its id changed and, if given, a cast of these ids (prompts "<id> art")."""
    raw = json.loads(TOON.read_text(encoding="utf-8"))
    raw["id"] = script_id
    if cast_ids is not None:
        raw["cast"] = [{"id": i, "prompt": f"{i} art"} for i in cast_ids]
    return Script.model_validate_json(json.dumps(raw))


def painted(script_id: str) -> Script:
    raw = json.loads(PAINTED.read_text(encoding="utf-8"))
    raw["id"] = script_id
    return Script.model_validate_json(json.dumps(raw))


def painted_prompts(script: Script) -> list[str]:
    return [s.visual.data["image"] for s in script.scenes if isinstance(s.visual.data.get("image"), str)]


class Flux:
    """Records (prompt, style_prefix) per call; raises for a prompt in `fail`, else returns JPEG + prompt."""

    def __init__(self, fail: dict[str, Exception] | None = None) -> None:
        self.calls: list[tuple[str, str]] = []
        self.fail = fail or {}

    def __call__(self, prompt: str, *, style_prefix: str = c.FLUX_STYLE_PREFIX) -> bytes:
        self.calls.append((prompt, style_prefix))
        if prompt in self.fail:
            raise self.fail[prompt]
        return JPEG + prompt.encode()


@pytest.fixture
def flux(monkeypatch: pytest.MonkeyPatch) -> Flux:
    fake = Flux()
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    return fake


def fake_with(monkeypatch: pytest.MonkeyPatch, fail: dict[str, Exception]) -> Flux:
    fake = Flux(fail)
    monkeypatch.setattr(flux_cf, "generate_image", fake)
    return fake


def test_acceptance(flux: Flux, tmp_path: Path) -> None:
    """One sprite call per cast member with the sprite prefix; files named by cast id; no paintings."""
    script = toon("bloop")
    flags = paint.paint_batch([script], tmp_path)
    assert flags == []
    assert flux.calls == [(m.prompt, c.SPRITE_STYLE_PREFIX) for m in script.cast]
    written = sorted(p.name for p in (tmp_path / "bloop").iterdir())
    assert written == sorted(f"{m.id}.jpg" for m in script.cast)
    for member in script.cast:
        assert (tmp_path / "bloop" / f"{member.id}.jpg").read_bytes() == JPEG + member.prompt.encode()


def test_a_script_without_a_cast_paints_nothing(flux: Flux, tmp_path: Path) -> None:
    """Old scene `image` prompts are never sent (p3i-scene-contracts)."""
    old = painted("old")
    assert old.cast == [] and painted_prompts(old)
    assert paint.paint_batch([old], tmp_path) == []
    assert flux.calls == []


def test_a_batch_keeps_script_order(flux: Flux, tmp_path: Path) -> None:
    first, second = toon("new", ["ship", "whale"]), toon("next", ["squid"])
    assert paint.paint_batch([first, painted("old"), second], tmp_path) == []
    assert flux.calls == [(f"{i} art", c.SPRITE_STYLE_PREFIX) for i in ("ship", "whale", "squid")]


def test_at_most_cast_max_calls_for_one_script(flux: Flux, tmp_path: Path) -> None:
    ids = [f"subject{n}" for n in range(c.CAST_MAX + 2)]
    flags = paint.paint_batch([toon("big", ids)], tmp_path)
    assert [prompt for prompt, _ in flux.calls] == [f"{i} art" for i in ids[:c.CAST_MAX]]
    assert len(flags) == 2
    for flag, cast_id in zip(flags, ids[c.CAST_MAX:], strict=True):
        assert (flag.script_id, flag.scene) == ("big", None)
        assert cast_id in flag.reason


def test_the_batch_cap_counts_sprites_across_scripts(flux: Flux, tmp_path: Path) -> None:
    scripts = [toon(f"s{n}", [f"subject{k}" for k in range(c.CAST_MAX)]) for n in range(5)]
    assert 5 * c.CAST_MAX > c.FLUX_MAX_IMAGES_PER_BATCH
    flags = paint.paint_batch(scripts, tmp_path)
    assert len(flux.calls) == c.FLUX_MAX_IMAGES_PER_BATCH
    assert len(flags) == 5 * c.CAST_MAX - c.FLUX_MAX_IMAGES_PER_BATCH
    assert all(flag.scene is None for flag in flags)


def test_a_failed_sprite_is_flagged_and_the_rest_are_painted(monkeypatch: pytest.MonkeyPatch,
                                                            tmp_path: Path) -> None:
    fake = fake_with(monkeypatch, {"whale art": flux_cf.FluxError("bad answer")})
    flags = paint.paint_batch([toon("a", ["ship", "whale", "squid"])], tmp_path)
    assert [prompt for prompt, _ in fake.calls] == ["ship art", "whale art", "squid art"]
    (flag,) = flags
    assert (flag.script_id, flag.scene) == ("a", None) and "whale" in flag.reason
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == ["ship.jpg", "squid.jpg"]


def test_quota_stops_the_batch_and_flags_every_sprite_left(monkeypatch: pytest.MonkeyPatch,
                                                          tmp_path: Path) -> None:
    fake = fake_with(monkeypatch, {"whale art": flux_cf.FluxQuotaError("daily allocation used up")})
    flags = paint.paint_batch([toon("a", ["ship", "whale", "squid"]), toon("b", ["rock"])], tmp_path)
    assert [prompt for prompt, _ in fake.calls] == ["ship art", "whale art"]
    assert [(f.script_id, f.scene) for f in flags] == [("a", None), ("a", None), ("b", None)]
    assert "whale" in flags[0].reason and "squid" in flags[1].reason and "rock" in flags[2].reason


def test_image_bytes_never_reach_flags_or_output(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                                 capsys: pytest.CaptureFixture[str]) -> None:
    fake_with(monkeypatch, {"whale art": flux_cf.FluxError("refused")})
    flags = paint.paint_batch([toon("a", ["ship", "whale"])], tmp_path)
    out = capsys.readouterr()
    assert flags and "fake sprite" not in out.out + out.err + "".join(f.reason for f in flags)


def test_main_paints_a_toon_folder_and_reports_flags(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_with(monkeypatch, {"whale art": flux_cf.FluxError("bad answer")})
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    (scripts_dir / "a.json").write_text(toon("a", ["ship", "whale"]).model_dump_json(), encoding="utf-8")
    report = tmp_path / "out" / "report.md"
    assert paint.main([str(scripts_dir), str(tmp_path / "images"), str(report)]) == 0
    assert (tmp_path / "images" / "a" / "ship.jpg").exists()
    (line,) = report.read_text(encoding="utf-8").splitlines()
    assert line.startswith("- a") and "whale" in line


def test_the_report_stays_under_its_cap_and_prints_every_flag(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                                               capsys: pytest.CaptureFixture[str]) -> None:
    """The report is at most PAINT_REPORT_MAX_CHARS: whole flag lines while they fit, then one line
    saying how many were left out. Every flag line is also printed to stdout (the job log)."""
    reason = "painting failed: " + "x" * c.REASON_MAX_CHARS
    flags = [Flag(script_id=f"case-{n}", scene=None, reason=f"{reason} {n}") for n in range(40)]
    monkeypatch.setattr(paint, "paint_batch", lambda scripts, images_dir: flags)
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    report = tmp_path / "out" / "report.md"
    assert paint.main([str(scripts_dir), str(tmp_path / "images"), str(report)]) == 0
    text = report.read_text(encoding="utf-8")
    assert len(text) <= c.PAINT_REPORT_MAX_CHARS
    lines = text.splitlines()
    shown = [line for line in lines if line.startswith("- case-")]
    assert shown and lines[: len(shown)] == shown, "whole flag lines first, in order"
    left = len(flags) - len(shown)
    assert left > 0 and len(lines) == len(shown) + 1 and str(left) in lines[-1]
    printed = capsys.readouterr().out
    assert all(f"case-{n}:" in printed for n in range(40))


def test_a_short_report_is_unchanged(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    flags = [Flag(script_id="a", scene=None, reason="sprite whale failed")]
    monkeypatch.setattr(paint, "paint_batch", lambda scripts, images_dir: flags)
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    report = tmp_path / "out" / "report.md"
    assert paint.main([str(scripts_dir), str(tmp_path / "images"), str(report)]) == 0
    assert report.read_text(encoding="utf-8").splitlines() == ["- a: ` sprite whale failed `"]


# flux_cf: the sprite prefix -----------------------------------------------------------------------

@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "fake-bearer-value-for-tests")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "0123456789abcdef0123456789abcdef")
    monkeypatch.setattr("time.sleep", lambda _: None)


def test_style_prefix_replaces_the_painting_prefix(env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, envelope())
    assert flux_cf.generate_image("a whale, side view", style_prefix=c.SPRITE_STYLE_PREFIX) == jpeg()
    (request,) = fake.requests
    body = json.loads(request.data)
    assert body == {"prompt": c.SPRITE_STYLE_PREFIX + "a whale, side view", "steps": c.FLUX_STEPS}


def test_the_length_check_counts_the_prefix_actually_sent(env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    room = c.FLUX_PROMPT_MAX_CHARS - len(c.SPRITE_STYLE_PREFIX)
    assert len(c.SPRITE_STYLE_PREFIX) > len(c.FLUX_STYLE_PREFIX), "else this test proves nothing"
    fake = install(monkeypatch)
    with pytest.raises(flux_cf.FluxError):
        flux_cf.generate_image("x" * (room + 1), style_prefix=c.SPRITE_STYLE_PREFIX)
    assert fake.requests == []
    install(monkeypatch, envelope())
    assert flux_cf.generate_image("x" * room, style_prefix=c.SPRITE_STYLE_PREFIX) == jpeg()


def test_the_default_prefix_is_still_the_painting_prefix(env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, envelope())
    flux_cf.generate_image("a lighthouse")
    assert json.loads(fake.requests[0].data)["prompt"] == c.FLUX_STYLE_PREFIX + "a lighthouse"
