"""Locked tests of the toon entry points in pipeline/visuals/toon/__init__.py and the dry build in
toon/preflight.py (task p3g-wire). Steps are faked through their modules, except in the acceptance
case, which dry-builds and checks both toon fixtures with blob sprites.
"""

import inspect
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.render import captions_ass, compose
from pipeline.schema import Flag, Script
from pipeline.visuals import toon
from pipeline.visuals.toon import checks, layer, preflight, scene, sprites
from pipeline.visuals.toon.types import ToonError
from tests.visuals.toon.toon_kit import blob, dry, script
from tests.wavs import write_wav

NAMES = ["sample-65s", "paint-demo"]


def no_cast() -> Script:
    return script("sample-65s").model_copy(update={"cast": []})


@pytest.mark.parametrize("name", NAMES)
def test_dry_timings_and_windows_match_the_kit(name: str) -> None:
    sc = script(name)
    timings, voice_s = toon.dry_timings(sc)
    assert (timings, toon.windows(sc, timings, voice_s)) == dry(sc)


def test_the_last_window_ends_at_the_voice_length() -> None:
    sc = script("sample-65s")
    timings, _ = toon.dry_timings(sc)
    wins = toon.windows(sc, timings, 99.0)
    assert wins[0][0] == 0.0 and wins[-1][1] == 99.0
    assert all(a[1] == b[0] for a, b in zip(wins, wins[1:], strict=False))


def test_load_sprites_loads_every_cast_member_in_order(monkeypatch: pytest.MonkeyPatch,
                                                       tmp_path: Path) -> None:
    asked: list[tuple[Path, str]] = []

    def load(jpeg: Path, cast_id: str) -> tuple[str, None]:
        asked.append((jpeg, cast_id))
        return f"sprite {cast_id}", None

    monkeypatch.setattr(sprites, "load", load)
    sc = script("sample-65s")
    got = toon.load_sprites(sc, tmp_path)
    ids = [m.id for m in sc.cast]
    assert asked == [(tmp_path / f"{i}.jpg", i) for i in ids]
    assert list(got) == ids and got[ids[0]] == f"sprite {ids[0]}"


def test_a_bad_sprite_stops_load_sprites(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def load(jpeg: Path, cast_id: str) -> None:
        raise ToonError(f"sprite {cast_id}: key check failed (border)")

    monkeypatch.setattr(sprites, "load", load)
    with pytest.raises(ToonError, match="key check failed"):
        toon.load_sprites(script("sample-65s"), tmp_path)


class Steps:
    """Fakes of every render step, recording their order and arguments."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, check_error: Exception | None = None) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.build = SimpleNamespace(scenes=["scene"], under="UNDER", over="OVER")
        self.check_error = check_error
        fakes = [(toon, "load_sprites", "sprites", {"rock": "sprite"}), (scene, "build", "build", self.build),
                 (captions_ass, "build_toon_ass", "captions", "CAPTIONS"), (checks, "check", "check", None),
                 (layer, "frames", "frames", iter([b"frame"])), (layer, "knock_times", "knocks", [1.5]),
                 (compose, "compose_toon", "compose", None)]
        for module, attr, name, result in fakes:
            monkeypatch.setattr(module, attr, self.record(name, getattr(module, attr), result))

    def record(self, name: str, real: Any, result: Any) -> Any:
        """A fake with `real`'s signature: its arguments are recorded in `real`'s order, defaults
        filled, however they were passed."""
        sig = inspect.signature(real)

        def step(*args: Any, **kw: Any) -> Any:
            bound = sig.bind(*args, **kw)
            bound.apply_defaults()
            self.calls.append((name, tuple(bound.arguments.values())))
            if name == "check" and self.check_error:
                raise self.check_error
            if name == "compose":
                bound.arguments["out"].write_bytes(b"mp4")
                return bound.arguments["out"]
            return result

        return step

    def steps(self) -> list[str]:
        return [name for name, _ in self.calls]

    def args(self, step: str) -> tuple[Any, ...]:
        return next(args for name, args in self.calls if name == step)


def render(tmp_path: Path, voice_s: float = 99.0) -> tuple[Script, Any, Path]:
    sc = script("sample-65s")
    timings, _ = toon.dry_timings(sc)
    voice = write_wav(tmp_path / "voice.wav", voice_s, c.VOICE_SAMPLE_RATE)
    out = tmp_path / "out"
    out.mkdir()
    return sc, timings, toon.render(sc, timings, voice, tmp_path / "images", out, tmp_path / "fonts")


def test_render_runs_the_steps_in_order(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    steps = Steps(monkeypatch)
    sc, timings, final = render(tmp_path)
    out = tmp_path / "out"
    assert final == out / "final.mp4"
    assert [s for s in steps.steps() if s != "frames"] == ["sprites", "build", "captions", "check", "knocks",
                                                           "compose"]
    assert steps.args("sprites") == (sc, tmp_path / "images")
    b_script, b_timings, wins, b_sprites = steps.args("build")
    assert (b_script, b_timings, b_sprites) == (sc, timings, {"rock": "sprite"})
    assert wins == toon.windows(sc, timings, 99.0) and wins[-1][1] == 99.0  # the wav, past the last start
    assert steps.args("captions") == (timings, c.CAPTION_MAX_WORDS_PER_LINE)
    assert steps.args("check") == (steps.build, "CAPTIONS")
    assert steps.args("knocks") == (["scene"],)


def test_render_writes_the_documents_and_composes_them(monkeypatch: pytest.MonkeyPatch,
                                                       tmp_path: Path) -> None:
    steps = Steps(monkeypatch)
    render(tmp_path)
    out = tmp_path / "out"
    for name, text in (("under.ass", "UNDER"), ("over.ass", "OVER"), ("captions.ass", "CAPTIONS")):
        assert (out / name).read_text(encoding="utf-8") == text
    voice, under, over, cap, frames, final, fonts, log, knocks, *timeout = steps.args("compose")
    assert timeout in ([], [c.COMPOSE_TIMEOUT_S]), "a toon render keeps compose_toon's default budget"
    assert (voice, under, over, cap) == (tmp_path / "voice.wav", out / "under.ass", out / "over.ass",
                                         out / "captions.ass")
    assert (final, fonts, log) == (out / "final.mp4", tmp_path / "fonts", out / "logs" / "compose.log")
    assert list(knocks) == [1.5]
    assert list(frames(7)) == [b"frame"]
    assert steps.args("frames") == (["scene"], 7)


def test_a_failed_check_stops_before_any_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    steps = Steps(monkeypatch, ToonError("scene 2: a line crosses the headline"))
    with pytest.raises(ToonError, match="scene 2"):
        render(tmp_path)
    assert "compose" not in steps.steps()
    assert list((tmp_path / "out").iterdir()) == []


# ---------- the dry build (preflight.dry_flags) ----------


@pytest.fixture
def blobs(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """load_sprites gives blob sprites and records the script ids it was asked for."""
    asked: list[str] = []

    def load_sprites(sc: Script, images: Path) -> dict[str, sprites.Sprite]:
        asked.append(f"{sc.id} {images.name}")
        return {m.id: blob(m.id) for m in sc.cast}

    monkeypatch.setattr(toon, "load_sprites", load_sprites)
    return asked


def test_acceptance(blobs: list[str], tmp_path: Path) -> None:
    """Both toon fixtures dry-build and pass every check, so the parity scripts raise no flag."""
    scripts = [script(n) for n in NAMES]
    assert preflight.dry_flags(scripts, tmp_path) == []
    assert blobs == [f"{s.id} {s.id}" for s in scripts]


def test_a_failed_check_flags_its_script(blobs: list[str], monkeypatch: pytest.MonkeyPatch,
                                         tmp_path: Path) -> None:
    def check(build: Any, captions: str) -> None:
        raise ToonError("scene 3: subject hidden by the headline")

    monkeypatch.setattr(checks, "check", check)
    flags = preflight.dry_flags([script("sample-65s"), script("paint-demo")], tmp_path)
    assert [(f.script_id, f.scene, f.reason) for f in flags] == [
        (s.id, None, "rejected, dry build: scene 3: subject hidden by the headline")
        for s in (script("sample-65s"), script("paint-demo"))
    ]


def test_a_long_dry_build_error_is_clipped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def load_sprites(sc: Script, images: Path) -> None:
        raise ToonError("y" * 500)

    monkeypatch.setattr(toon, "load_sprites", load_sprites)
    [flag] = preflight.dry_flags([script("sample-65s")], tmp_path)
    assert flag.reason.startswith("rejected, dry build: y") and len(flag.reason) == c.REASON_MAX_CHARS


def test_a_script_without_a_cast_is_not_dry_built(blobs: list[str], tmp_path: Path) -> None:
    assert preflight.dry_flags([no_cast()], tmp_path) == []
    assert blobs == []


def test_main_dry_builds_only_the_scripts_with_no_key_flag(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                                           capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "scripts"
    folder.mkdir()
    good, bad = (script("sample-65s").model_copy(update={"id": i}) for i in ("good-one", "bad-one"))
    for s in (bad, good):
        (folder / f"{s.id}.json").write_text(s.model_dump_json(), encoding="utf-8")
    dried: list[str] = []

    def key_flags(scripts: list[Script], images: Path) -> list[Flag]:
        return [Flag(script_id="bad-one", scene=None, reason="rejected, sprite ship: not painted")]

    def dry_flags(scripts: list[Script], images: Path) -> list[Flag]:
        dried.extend(s.id for s in scripts)
        return [Flag(script_id=s.id, scene=None, reason="rejected, dry build: scene 1: z") for s in scripts]

    monkeypatch.setattr(preflight, "key_flags", key_flags)
    monkeypatch.setattr(preflight, "dry_flags", dry_flags)
    (tmp_path / "images").mkdir()
    out = tmp_path / "report.md"
    assert preflight.main([str(folder), str(tmp_path / "images"), str(out)]) == 0
    assert dried == ["good-one"]
    expected = "- bad-one: rejected, sprite ship: not painted\n- good-one: rejected, dry build: scene 1: z\n"
    assert out.read_text(encoding="utf-8") == expected
    assert expected in capsys.readouterr().out
