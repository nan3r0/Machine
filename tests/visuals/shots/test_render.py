"""Locked tests of pipeline/visuals/shots/__init__.py and the render_one routing (task p3h-render), plus
the Phase 3h acceptance: the fixture script with a ShotPlan renders keyless, with dry timings and blob
sprites, to frames whose every beat shows its own shot.
"""

import inspect
import json
import os
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import connection
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml

from pipeline import constants as c
from pipeline.render import compose
from pipeline.schema import ActShot, Shot
from pipeline.script import validate
from pipeline.visuals import shots, toon
from pipeline.visuals.shots import look
from pipeline.visuals.shots.types import Ctx, Picture
from pipeline.visuals.toon.types import ToonError
from tests.visuals.shots.kit import blob, ctx, script

KINDS = ("hero", "locate", "timeline", "many", "xray", "crack", "versus", "cause", "travel", "detail", "act")
ROOT = Path(__file__).resolve().parents[3]
JPEG = b"\xff\xd8\xff"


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


def gray(data: bytes) -> np.ndarray:
    """A critic JPEG's pixels as (height, CRITIC_FRAME_W) uint8."""
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "mjpeg", "-i", "pipe:0",
            "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
    run = subprocess.run(args, input=data, capture_output=True, check=True, timeout=60)
    return np.frombuffer(run.stdout, np.uint8).reshape(-1, c.CRITIC_FRAME_W)


@pytest.mark.heavy
def test_jpeg_burns_the_text_of_its_time_into_the_frame(tmp_path: Path) -> None:
    """On a grey frame the only ink, light or dark, is the timeline's year, and only at its beat's time."""
    sc, timings, voice_s, _ = dry()
    wins = shots.windows(sc, timings, voice_s)
    over = tmp_path / "over.ass"
    over.write_text(shots.over_ass(wins), encoding="utf-8")
    grey = np.full((c.HEIGHT, c.WIDTH, 3), 128, np.uint8)
    ink = {}
    for t, (_, _, shot) in zip(shots.critic_times(wins), wins, strict=False):
        if shot.kind in ("hero", "timeline"):
            ink[shot.kind] = int((abs(gray(shots.jpeg(grey, over, t)).astype(int) - 128) > 60).sum())
    assert ink["hero"] == 0 and ink["timeline"] > 500


@pytest.mark.heavy
def test_jpeg_fits_a_busy_grainy_frame(tmp_path: Path) -> None:
    sc, timings, voice_s, sprites = dry()
    wins = shots.windows(sc, timings, voice_s)
    over = tmp_path / "over.ass"
    over.write_text(shots.over_ass(wins), encoding="utf-8")
    t = next(t for t, w in zip(shots.critic_times(wins), wins, strict=False) if w[2].kind == "act")
    data = shots.jpeg(shots.frame_at(sc, wins, timings, sprites, t), over, t)
    assert data.startswith(JPEG) and len(data) <= c.CRITIC_FRAME_MAX_BYTES
    assert gray(data).shape == (c.HEIGHT * c.CRITIC_FRAME_W // c.WIDTH, c.CRITIC_FRAME_W)


def fake_ffmpeg(monkeypatch: pytest.MonkeyPatch, *sizes: int,
                code: int = 0) -> list[tuple[Any, dict[str, Any]]]:
    """subprocess.run gives a JPEG of each size in turn (the last one for good); returns the calls."""
    calls: list[tuple[Any, dict[str, Any]]] = []

    def fake_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        size = sizes[min(len(calls), len(sizes) - 1)]
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, code, JPEG + b"\x00" * (size - len(JPEG)), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


def quality(args: list[str]) -> int:
    return int(args[args.index("-q:v") + 1])


BLACK = np.zeros((c.HEIGHT, c.WIDTH, 3), np.uint8)


def test_jpeg_runs_ffmpeg_with_an_argument_list(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls = fake_ffmpeg(monkeypatch, 20)
    assert shots.jpeg(BLACK, tmp_path / "over.ass", 7.5).startswith(JPEG)
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert isinstance(args, list) and not kwargs.get("shell")
    assert "-hide_banner" in args and quality(args) == c.CRITIC_FRAME_JPEG_QUALITIES[0]
    assert any(str(c.CRITIC_FRAME_W) in a for a in args) and kwargs.get("timeout")
    graph = next(a for a in args if "over.ass" in a)
    assert "subtitles=" in graph and "fontsdir=" in graph and "7.5" in graph
    assert graph.index("subtitles=") < graph.index("scale="), "text is burned at full size, then scaled"


def test_an_oversized_jpeg_is_made_again_at_a_lower_quality(monkeypatch: pytest.MonkeyPatch,
                                                            tmp_path: Path) -> None:
    calls = fake_ffmpeg(monkeypatch, c.CRITIC_FRAME_MAX_BYTES + 1, c.CRITIC_FRAME_MAX_BYTES)
    assert len(shots.jpeg(BLACK, tmp_path / "over.ass", 0.0)) == c.CRITIC_FRAME_MAX_BYTES
    assert [quality(args) for args, _ in calls] == list(c.CRITIC_FRAME_JPEG_QUALITIES[:2])


def test_jpeg_fails_when_no_quality_fits_and_never_retries_a_failed_ffmpeg(monkeypatch: pytest.MonkeyPatch,
                                                                           tmp_path: Path) -> None:
    calls = fake_ffmpeg(monkeypatch, c.CRITIC_FRAME_MAX_BYTES + 1)
    with pytest.raises(compose.ComposeError):
        shots.jpeg(BLACK, tmp_path / "over.ass", 0.0)
    assert [quality(args) for args, _ in calls] == list(c.CRITIC_FRAME_JPEG_QUALITIES)
    calls = fake_ffmpeg(monkeypatch, 20, code=1)
    with pytest.raises(compose.ComposeError):
        shots.jpeg(BLACK, tmp_path / "over.ass", 0.0)
    assert len(calls) == 1


def test_critic_frames_carry_the_shot_texts_at_their_times(monkeypatch: pytest.MonkeyPatch,
                                                           tmp_path: Path) -> None:
    sc, timings, voice_s, sprites = dry()
    seen: list[tuple[str, float]] = []

    def fake_jpeg(frame: np.ndarray, over: Path, t: float) -> bytes:
        seen.append((over.read_text(encoding="utf-8"), t))
        return JPEG

    monkeypatch.setattr(toon, "load_sprites", lambda script, images: sprites)
    monkeypatch.setattr(shots, "frame_at", lambda *args: BLACK)
    monkeypatch.setattr(shots, "jpeg", fake_jpeg)
    wins = shots.windows(sc, timings, voice_s)
    assert shots.critic_frames(sc, tmp_path) == [JPEG] * (len(wins) - 1)
    assert [t for _, t in seen] == shots.critic_times(wins)
    assert {text for text, _ in seen} == {shots.over_ass(wins)}


# the frames CLI


def scripts_dir(tmp_path: Path, **files: str) -> list[str]:
    """SCRIPTS_DIR with these files, IMAGES_DIR and OUT_DIR, as CLI arguments."""
    for name in ("scripts", "images"):
        (tmp_path / name).mkdir()
    for name, text in files.items():
        (tmp_path / "scripts" / f"{name}.json").write_text(text, encoding="utf-8")
    return [str(tmp_path / name) for name in ("scripts", "images", "frames")]


def test_the_cli_starts_as_a_module(tmp_path: Path) -> None:
    missing = tmp_path / "no-such-folder"
    args = [sys.executable, "-m", "pipeline.visuals.shots", str(missing), str(tmp_path), str(tmp_path)]
    run = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert run.returncode == 2 and missing.name in run.stderr


def test_the_cli_writes_each_beat_and_leaves_out_a_script_that_fails(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good, bad = (script().model_copy(update={"id": i}).model_dump_json() for i in ("b-good", "a-bad"))

    def fake(sc: Any, images: Path) -> list[bytes]:
        if sc.id == "a-bad":
            raise ToonError("sprite x:\nnot painted")
        assert images == tmp_path / "images" / sc.id
        return [JPEG + b"0", JPEG + b"1"]

    monkeypatch.setattr(shots, "critic_frames", fake)
    assert shots.main(scripts_dir(tmp_path, a=bad, b=good)) == 0
    assert [p.name for p in (tmp_path / "frames").iterdir()] == ["b-good"]
    assert (tmp_path / "frames" / "b-good" / "1.jpg").read_bytes() == JPEG + b"1"
    err = capsys.readouterr().err.splitlines()
    assert len(err) == 1 and "a-bad" in err[0]


def test_a_script_that_does_not_parse_is_reported_on_one_line(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A field name is untrusted text: on a line of its own "::..." is a workflow command."""
    hostile = script().model_dump(mode="json") | {"x\n::error::pwned": 1}
    assert shots.main(scripts_dir(tmp_path, a=json.dumps(hostile))) == 2
    err = capsys.readouterr().err
    assert "pwned" in err and len(err.splitlines()) == 1 and not err.startswith("::")


# the worker processes, through render with a compose that only reads the frames


class Dies:
    """A sprite that ends the worker process that draws it, as an out-of-memory kill would."""

    def __init__(self) -> None:
        self.parent = os.getpid()

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") or name == "parent" or os.getpid() == self.parent:
            raise AttributeError(name)
        os._exit(9)


def pooled(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, n: int,
           **sprites: Any) -> tuple[Any, list[bytes]]:
    """What frame_at needs, and the first `n` frames render gives compose, from 2 workers. Beats are cut
    to a fraction of a second: beat 0 is the hook's hero, beat 1 a hero on the cast id "second"."""
    sc, timings, voice_s, blobs = dry()
    assert sc.shots is not None
    first = sc.shots.beats[0]
    second = first.model_copy(update={"subject": "second"})
    tints = {**sc.shots.tints, "second": "gold"}
    plan = sc.shots.model_copy(update={"beats": [first, second, *sc.shots.beats[2:]], "tints": tints})
    sc = sc.model_copy(update={"shots": plan})
    squeeze = 0.02
    timings = [w.model_copy(update={"start": w.start * squeeze, "end": w.end * squeeze}) for w in timings]
    voice_s *= squeeze
    cast = {k: v for k, v in blobs.items() if k == first.subject} | sprites
    got: list[bytes] = []

    def read_frames(*args: Any, **kwargs: Any) -> Path:
        frames = args[4] if len(args) > 4 else kwargs["frames"]
        got.extend(frames(n))
        return tmp_path / "final.mp4"

    monkeypatch.setattr(c, "SHOTS_WORKERS", 2)
    monkeypatch.setattr(toon, "load_sprites", lambda script, images: cast)
    monkeypatch.setattr(compose, "_wav_seconds", lambda path: voice_s)
    monkeypatch.setattr(compose, "compose_toon", read_frames)
    in_time(lambda: shots.render(sc, timings, tmp_path / "voice.wav", tmp_path, tmp_path, tmp_path))
    return (sc, shots.windows(sc, timings, voice_s), timings, cast), got


def in_time(work: Callable[[], object]) -> None:
    """Run `work` in a daemon thread, so a pool that never stops fails the test and does not hang the run."""
    raised: list[BaseException] = []

    def run() -> None:
        try:
            work()
        except BaseException as error:
            raised.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(90)
    assert not thread.is_alive(), "the worker pool hangs"
    if raised:
        raise raised[0]


def test_pooled_frames_equal_frame_at_and_stay_off_the_result_pipe(monkeypatch: pytest.MonkeyPatch,
                                                                   tmp_path: Path) -> None:
    """A worker killed while it sends a message longer than PIPE_BUF leaves the pool's reader waiting for
    the rest for ever, and with it shutdown. Messages of at most PIPE_BUF bytes are written whole or not at
    all, so frames must travel another way (reproduced on Linux 2026-12-26: 10 hangs in 15)."""
    sizes: list[int] = []

    pipe = getattr(connection, "PipeConnection", None) or connection.Connection  # Windows, POSIX
    read = pipe._recv_bytes

    def measured(self: Any, maxsize: int | None = None) -> Any:
        message = read(self, maxsize)
        sizes.append(message.getbuffer().nbytes)
        return message

    monkeypatch.setattr(pipe, "_recv_bytes", measured)
    before = set(tmp_path.iterdir())
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    n = 5
    scene, got = pooled(monkeypatch, tmp_path, n, second=blob("second"))
    sc, wins, timings, sprites = scene
    assert wins[1][0] < (n - 1) / c.FPS, "the frames cross a cut"
    assert len(got) == n
    for i, data in enumerate(got):
        rgba = np.frombuffer(data, np.uint8).reshape(c.HEIGHT, c.WIDTH, 4)
        assert (rgba[..., 3] == 255).all()
        assert np.array_equal(rgba[..., :3], shots.frame_at(sc, wins, timings, sprites, i / c.FPS)), i
    assert sizes and max(sizes) <= 4096, "PIPE_BUF on Linux"
    assert {p.suffix for p in set(tmp_path.iterdir()) - before} == {".ass"}, "no frame files left behind"


def test_a_failed_drawer_names_its_beat_and_leaves_nothing(monkeypatch: pytest.MonkeyPatch,
                                                           tmp_path: Path) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    with pytest.raises(ToonError, match=r"beat 1\b"):
        pooled(monkeypatch, tmp_path, 12)
    assert {p.suffix for p in tmp_path.iterdir()} == {".ass"}, "no frame files left behind"


def test_a_dead_worker_is_a_toon_error_that_names_a_beat(monkeypatch: pytest.MonkeyPatch,
                                                         tmp_path: Path) -> None:
    with pytest.raises(ToonError, match=r"beat \d"):
        pooled(monkeypatch, tmp_path, 12, second=Dies())


def test_a_pool_that_breaks_before_a_submit_is_a_toon_error(monkeypatch: pytest.MonkeyPatch,
                                                            tmp_path: Path) -> None:
    def broken(self: Any, *args: Any, **kwargs: Any) -> Any:
        raise BrokenProcessPool("a child process terminated abruptly")

    monkeypatch.setattr(ProcessPoolExecutor, "submit", broken)
    with pytest.raises(ToonError, match=r"beat 0\b"):
        pooled(monkeypatch, tmp_path, 3)


# the act stage in a finished frame


def act_back(stage: str) -> np.ndarray:
    shot = ActShot(kind="act", outfit="doctor", stage=stage, pose="walk", expression="calm")
    back = shots.DRAWERS["act"](shot, 1.0, ctx([])).back
    assert back is not None
    return back


def test_the_street_sky_is_the_plans_setting() -> None:
    picture = Picture(look.new_layer(), act_back("street"))
    for setting in ("sea", "land"):
        sky = look.compose(Picture(look.new_layer()), 1.0, setting)
        frame = look.compose(picture, 1.0, setting)
        assert np.array_equal(frame[: c.SAFE_TOP_PX], sky[: c.SAFE_TOP_PX]), setting
        assert not np.array_equal(frame[c.ACT_GROUND:], sky[c.ACT_GROUND:])


@pytest.mark.parametrize("stage", ["street", "lab"])
def test_the_stage_is_plain_behind_the_captions(stage: str) -> None:
    """No road marking scrolls behind the words: from under the kerb down each row is one colour."""
    band = act_back(stage)[c.ACT_GROUND + 90 : c.SAFE_BOTTOM_PX]
    assert np.array_equal(band, np.broadcast_to(band[:, :1], band.shape))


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
