"""Locked tests of pipeline/visuals/shots/__init__.py and the render_one routing (task p3h-render), plus
the Phase 3h acceptance: the fixture script with a ShotPlan renders keyless, with dry timings and blob
sprites, to frames whose every beat shows its own shot.
"""

import inspect
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml

from pipeline import constants as c
from pipeline.render import compose
from pipeline.schema import Shot
from pipeline.script import validate
from pipeline.visuals import shots, toon
from pipeline.visuals.shots import look
from pipeline.visuals.shots.types import Ctx, Picture
from pipeline.visuals.toon.types import ToonError
from tests.visuals.shots.kit import blob, script

KINDS = ("hero", "locate", "timeline", "many", "xray", "crack", "versus", "cause", "travel", "detail", "act")
ROOT = Path(__file__).resolve().parents[3]


def dry() -> tuple[Any, list[Any], float, dict[str, Any]]:
    sc = script()
    timings, voice_s = toon.dry_timings(sc)
    return sc, timings, voice_s, {m.id: blob(m.id) for m in sc.cast}


def test_every_kind_has_a_drawer_and_the_text_kinds_a_texter() -> None:
    assert set(shots.DRAWERS) == set(KINDS)
    assert set(shots.TEXTERS) == {"many", "timeline"}


def test_windows_cover_the_voice_with_the_loop_on_the_hooks_shot() -> None:
    sc, timings, voice_s, _ = dry()
    wins = shots.windows(sc, timings, voice_s)
    beats = validate.beats(sc)
    assert sc.shots is not None and len(wins) == len(beats) + 1
    assert wins[0][0] == 0.0 and wins[-1][1] == voice_s
    assert all(a[1] == b[0] for a, b in zip(wins, wins[1:], strict=False))
    assert [w[2] for w in wins[:-1]] == list(sc.shots.beats)
    assert wins[-1][2] == sc.shots.beats[0]
    for (start, _, _), beat in zip(wins[1:-1], beats[1:], strict=True):
        assert start == timings[beat.lo].start
    assert wins[-1][0] == timings[beats[-1].hi].start


def test_windows_refuse_a_plan_that_does_not_match_the_beats() -> None:
    sc, timings, voice_s, _ = dry()
    with pytest.raises(ToonError):
        shots.windows(sc.model_copy(update={"shots": None}), timings, voice_s)
    assert sc.shots is not None
    short = sc.shots.model_copy(update={"beats": sc.shots.beats[:-1]})
    with pytest.raises(ToonError):
        shots.windows(sc.model_copy(update={"shots": short}), timings, voice_s)


def test_critic_times_are_one_per_director_beat_inside_it() -> None:
    sc, timings, voice_s, _ = dry()
    wins = shots.windows(sc, timings, voice_s)
    times = shots.critic_times(wins)
    assert len(times) == len(wins) - 1
    for t, (start, end, _) in zip(times, wins, strict=False):
        assert t == pytest.approx(start + c.CRITIC_FRAME_AT * (end - start))


def test_frame_at_composes_its_windows_drawer(monkeypatch: pytest.MonkeyPatch) -> None:
    sc, timings, voice_s, sprites = dry()
    wins = shots.windows(sc, timings, voice_s)
    seen: list[tuple[str, float, Ctx]] = []

    def fake(shot: Shot, t: float, ctx: Ctx) -> Any:
        seen.append((shot.kind, t, ctx))
        return Picture(look.new_layer())

    monkeypatch.setitem(shots.DRAWERS, "locate", fake)
    start, end, _ = wins[1]
    frame = shots.frame_at(sc, wins, timings, sprites, start + 0.5)
    assert frame.shape == (c.HEIGHT, c.WIDTH, 3) and frame.dtype == np.uint8
    kind, t, ctx = seen[0]
    assert kind == "locate" and t == pytest.approx(0.5) and ctx.length == pytest.approx(end - start)
    assert sc.shots is not None and dict(ctx.tints) == sc.shots.tints
    assert all(0 <= w.start and w.end <= end - start + 1e-9 for w in ctx.words)


def test_over_ass_carries_the_timeline_year() -> None:
    sc, timings, voice_s, _ = dry()
    ass = shots.over_ass(shots.windows(sc, timings, voice_s))
    assert "[Events]" in ass and "1911" in ass


def test_render_passes_the_budget_and_no_knocks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    sc, timings, voice_s, sprites = dry()
    got: dict[str, Any] = {}
    monkeypatch.setattr(toon, "load_sprites", lambda script, images: sprites)
    monkeypatch.setattr(compose, "_wav_seconds", lambda path: voice_s)

    def fake_compose(*args: Any, **kwargs: Any) -> Path:
        got.update(kwargs, args=args)
        return tmp_path / "final.mp4"

    monkeypatch.setattr(compose, "compose_toon", fake_compose)
    shots.render(sc, timings, tmp_path / "voice.wav", tmp_path, tmp_path, tmp_path)
    assert got["timeout_s"] == c.SHOTS_RENDER_TIMEOUT_S
    assert not got.get("knocks") and (len(got["args"]) < 9 or not got["args"][8])
    assert "1911" in (tmp_path / "over.ass").read_text(encoding="utf-8")
    assert (tmp_path / "under.ass").is_file() and (tmp_path / "captions.ass").is_file()


def test_compose_toon_takes_a_timeout() -> None:
    params = inspect.signature(compose.compose_toon).parameters
    assert params["timeout_s"].default == c.COMPOSE_TIMEOUT_S


@pytest.mark.parametrize("workflow", ["render.yml", "daily_publish.yml"])
def test_render_jobs_have_the_shot_budget(workflow: str) -> None:
    jobs = yaml.safe_load((ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8"))["jobs"]
    assert jobs["render"]["timeout-minutes"] >= c.RENDER_JOB_TIMEOUT_MIN


@pytest.mark.heavy
def test_jpeg_is_a_small_critic_frame() -> None:
    frame = np.full((c.HEIGHT, c.WIDTH, 3), 90, np.uint8)
    data = shots.jpeg(frame)
    assert data.startswith(b"\xff\xd8\xff") and len(data) <= c.CRITIC_FRAME_MAX_BYTES


def test_jpeg_runs_ffmpeg_with_an_argument_list(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []

    def fake_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, b"\xff\xd8\xff" + b"\x00" * 10, b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert shots.jpeg(np.zeros((c.HEIGHT, c.WIDTH, 3), np.uint8)).startswith(b"\xff\xd8\xff")
    args, kwargs = calls[0]
    assert isinstance(args, list) and not kwargs.get("shell")
    assert "-hide_banner" in args and str(c.CRITIC_FRAME_JPEG_QUALITY) in args
    assert any(str(c.CRITIC_FRAME_W) in a for a in args) and kwargs.get("timeout")


def test_acceptance() -> None:
    """Every director beat's critic frame is its own shot composed in the look (not the background, not
    the beat before), and the loop line shows the hook's shot."""
    sc, timings, voice_s, sprites = dry()
    assert sc.shots is not None
    wins = shots.windows(sc, timings, voice_s)
    fronts = []
    for t, (start, end, shot) in zip(shots.critic_times(wins), wins, strict=False):
        frame = shots.frame_at(sc, wins, timings, sprites, t)
        words = [w.model_copy(update={"start": w.start - start, "end": w.end - start})
                 for w in timings if start <= w.start < end]
        ctx = Ctx(sprites, sc.shots.tints, end - start, words)
        dust = bool(getattr(shot, "dust", False))
        picture = shots.DRAWERS[shot.kind](shot, t - start, ctx)
        assert np.array_equal(frame, look.compose(picture, t, sc.shots.setting, dust)), shot.kind
        blank = look.compose(Picture(look.new_layer()), t, sc.shots.setting)
        assert np.abs(frame.astype(np.int16) - blank).mean() > 2, f"{shot.kind} draws something"
        fronts.append(picture.front)
    assert all(not np.array_equal(a, b) for a, b in zip(fronts, fronts[1:], strict=False))
    loop_start, loop_end, loop_shot = wins[-1]
    assert loop_shot.kind == sc.shots.beats[0].kind == "hero"
    late = shots.frame_at(sc, wins, timings, sprites, loop_start + 0.6)
    blank = look.compose(Picture(look.new_layer()), loop_start + 0.6, sc.shots.setting)
    assert np.abs(late.astype(np.int16) - blank).mean() > 2
