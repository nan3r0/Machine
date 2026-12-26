"""The shot library renderer (Phase 3h, task p3h-render): a script with `shots` renders as one shot per
beat in the channel look. Drawers are looked up in DRAWERS and called through their modules, so tests
can replace them. Contract: signatures and docstrings are the Architect's; DRAWERS and TEXTERS are
filled by p3h-render.

Usage (Workflow A frames job, keyless, no secret): python -m pipeline.visuals.shots SCRIPTS_DIR
IMAGES_DIR OUT_DIR writes OUT_DIR/<script id>/<beat>.jpg, the critic frames of every script with shots.
"""

import argparse
import multiprocessing
import subprocess
import sys
import time
from collections import deque
from collections.abc import Generator, Iterator, Mapping, Sequence
from concurrent.futures import Future, ProcessPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from pipeline import constants as c
from pipeline.render import captions_ass, compose
from pipeline.render.compose import ComposeError
from pipeline.schema import Script, Shot, WordTiming
from pipeline.script import validate
from pipeline.visuals import ass_kit, toon
from pipeline.visuals.shots import act, look, moving, posed
from pipeline.visuals.shots.types import Ctx, Drawer, Texter
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import ToonError

Window = tuple[float, float, Shot]
Scene = tuple[Script, Sequence[Window], Sequence[WordTiming], Mapping[str, Sprite]]

DRAWERS: dict[str, Drawer] = {
    "hero": posed.hero,
    "many": posed.many,
    "versus": posed.versus,
    "cause": posed.cause,
    "detail": posed.detail,
    "locate": moving.locate,
    "timeline": moving.timeline,
    "xray": moving.xray,
    "crack": moving.crack,
    "travel": moving.travel,
    "act": act.act,
}
"""Every shot kind (the schema's Shot union) to its drawer in posed, moving or act."""
TEXTERS: dict[str, Texter] = {"many": posed.many_texts, "timeline": moving.timeline_texts}
"""The kinds that show text: many (posed.many_texts) and timeline (moving.timeline_texts)."""


def windows(script: Script, timings: Sequence[WordTiming], voice_s: float) -> list[Window]:
    """(start, end, shot) for every beat of validate.beats(script), in order, then the loop line with
    `shots.beats[0]` (the hook's shot, so the last frame flows into the first). Beat 0 starts at 0;
    every later window starts at its first word's timing; each ends where the next starts and the
    last at `voice_s`. Raises ToonError when the script has no shots or the plan's beat count is not
    the beat split's."""
    if script.shots is None:
        raise ToonError(f"{script.id}: no shots to render")
    plan, beats = script.shots.beats, validate.beats(script)
    if len(plan) != len(beats):
        raise ToonError(f"{script.id}: {len(plan)} shots for {len(beats)} beats")
    starts = [0.0, *(timings[beat.lo].start for beat in beats[1:]), timings[beats[-1].hi].start]
    return list(zip(starts, [*starts[1:], voice_s], [*plan, plan[0]], strict=True))


def critic_times(wins: Sequence[Window]) -> list[float]:
    """One time per director beat (the loop window left out): start + CRITIC_FRAME_AT x length."""
    return [start + c.CRITIC_FRAME_AT * (end - start) for start, end, _ in wins[:-1]]


def _window_at(wins: Sequence[Window], t: float) -> int:
    return next((i for i, (_, end, _) in enumerate(wins) if t < end), len(wins) - 1)


def frame_at(script: Script, wins: Sequence[Window], timings: Sequence[WordTiming],
             sprites: Mapping[str, Sprite], t: float) -> np.ndarray:
    """The (HEIGHT, WIDTH, 3) uint8 frame at video time `t`: the window holding `t` (the last one past
    its end), its drawer with t - start and a Ctx of the sprites, the plan's tints, the window length
    and the window's words timed from its start; then look.compose with the plan's setting and the
    shot's `dust` (False for kinds without one)."""
    if script.shots is None:
        raise ToonError(f"{script.id}: no shots to render")
    start, end, shot = wins[_window_at(wins, t)]
    words = [
        w.model_copy(update={"start": w.start - start, "end": w.end - start})
        for w in timings
        if start <= w.start < end
    ]
    picture = DRAWERS[shot.kind](shot, t - start, Ctx(sprites, script.shots.tints, end - start, words))
    return look.compose(picture, t, script.shots.setting, bool(getattr(shot, "dust", False)))


def over_ass(wins: Sequence[Window]) -> str:
    """An ASS document (render.captions_ass header conventions, WIDTH x HEIGHT) whose events are the
    TEXTERS events of every window, each given its window's start and end."""
    events = [
        event
        for start, end, shot in wins
        if shot.kind in TEXTERS
        for event in TEXTERS[shot.kind](shot, start, end)
    ]
    return ass_kit.header() + "".join(f"{event}\n" for event in events)


def jpeg(frame: np.ndarray, over: Path, t: float) -> bytes:
    """`frame` (the picture at video time `t`) with the events of the ASS file `over` that show at `t`
    burned in, as a JPEG CRITIC_FRAME_W wide (height to scale): the critic sees dates and numbers as a
    viewer does. subprocess.run of FFmpeg with rgb24 on stdin and the JPEG on stdout (argument list,
    -hide_banner -loglevel error, timeout=COMPOSE_TIMEOUT_S); the filter gives the frame the time `t`,
    burns `over` with the subtitles filter (path and FONTS_DIR escaped as compose does) and then scales.
    Made at the first -q:v of CRITIC_FRAME_JPEG_QUALITIES whose JPEG is at most CRITIC_FRAME_MAX_BYTES;
    only a JPEG that is too big is made again. Raises ComposeError on a non-zero exit, a timeout, output
    that does not start with the JPEG magic bytes, or when no quality fits."""
    fontsdir = compose._quote_filter_arg(Path(c.FONTS_DIR))
    # settb: raw video counts time in 1/25 s, too coarse for `t`.
    graph = (f"settb=AVTB,setpts={t:.3f}/TB,"
             f"subtitles=filename={compose.subtitles_filter_value(over)}:fontsdir={fontsdir},"
             f"setpts=0,scale={c.CRITIC_FRAME_W}:-2")
    for quality in c.CRITIC_FRAME_JPEG_QUALITIES:
        data = _encode(frame, graph, quality)
        if len(data) <= c.CRITIC_FRAME_MAX_BYTES:
            return data
    raise ComposeError(f"critic frame at {t:.2f} s: {len(data)} bytes at the lowest quality, too big")


def _encode(frame: np.ndarray, graph: str, quality: int) -> bytes:
    """`frame` through the filters of `graph` as a JPEG at `quality`; raises as `jpeg` does."""
    args = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{c.WIDTH}x{c.HEIGHT}", "-i", "pipe:0",
        "-vf", graph, "-frames:v", "1",
        "-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-q:v", str(quality),
        "-f", "image2pipe", "pipe:1",
    ]
    try:
        result = subprocess.run(args, input=frame.tobytes(), capture_output=True, timeout=c.COMPOSE_TIMEOUT_S)
    except subprocess.TimeoutExpired as exc:
        raise ComposeError(f"ffmpeg timed out after {c.COMPOSE_TIMEOUT_S} s on a critic frame") from exc
    except OSError as exc:
        raise ComposeError(f"could not run ffmpeg: {exc}") from exc
    if result.returncode != 0:
        tail = compose._tail(result.stderr.decode("utf-8", errors="replace"))
        raise ComposeError(f"ffmpeg exited {result.returncode} on a critic frame:\n{tail}")
    if not result.stdout.startswith(b"\xff\xd8\xff"):
        raise ComposeError(f"bad critic frame: {len(result.stdout)} bytes, not a JPEG")
    return result.stdout


def critic_frames(script: Script, images: Path) -> list[bytes]:
    """The critic's frames: toon.load_sprites, toon.dry_timings, windows, over_ass written once to a
    temporary file, then jpeg(frame_at(...), that file, t) at each critic_times entry `t`. Needs no voice
    and no key. Captions are not burned in."""
    sprites = toon.load_sprites(script, images)
    timings, voice_s = toon.dry_timings(script)
    wins = windows(script, timings, voice_s)
    with TemporaryDirectory() as folder:
        over = Path(folder, "over.ass")
        over.write_text(over_ass(wins), encoding="utf-8")
        return [jpeg(frame_at(script, wins, timings, sprites, t), over, t) for t in critic_times(wins)]


_scene: Scene | None = None  # what a worker draws, sent once so look's sprite cache holds across frames


def _init_worker(scene: Scene) -> None:
    global _scene
    _scene = scene


def _write_frame(i: int, folder: str) -> str:
    """Draw frame `i` in a worker, write its opaque RGBA bytes to a file in `folder` and return its name.
    An error is cut short, with no cause attached: the result pipe carries it twice, as the error and in
    its traceback."""
    if _scene is None:
        raise RuntimeError("worker started without a scene")
    script, wins, timings, sprites = _scene
    name = f"{i}.rgba"
    try:
        frame = frame_at(script, wins, timings, sprites, i / c.FPS)
        Path(folder, name).write_bytes(np.dstack([frame, np.full(frame.shape[:2], 255, np.uint8)]).tobytes())
    except Exception as exc:
        raise ToonError(f"{type(exc).__name__}: {exc}"[:c.SHOTS_ERROR_CHARS]) from None
    return name


def _frames(scene: Scene, n: int) -> Generator[bytes, None, None]:
    """Frames 0 to n - 1 in order from SHOTS_WORKERS processes, through files as `render` says. A frame
    that fails, or a worker that dies, raises ToonError naming the shot; one that is not done
    SHOTS_RENDER_TIMEOUT_S after the start raises ComposeError. The workers are stopped on any error and
    when the generator is closed.

    Workers are spawned on every OS: a fork would copy the voice models' threads and hold FFmpeg's
    stdin open. Only a few frames are drawn ahead, so a slow FFmpeg cannot fill the disk."""
    deadline = time.monotonic() + c.SHOTS_RENDER_TIMEOUT_S
    others = set(multiprocessing.active_children())
    ahead: deque[Future[str]] = deque()
    with TemporaryDirectory(prefix="frames-") as folder:  # outermost: removed after the workers stop
        spawn = multiprocessing.get_context("spawn")
        pool = ProcessPoolExecutor(c.SHOTS_WORKERS, spawn, _init_worker, (scene,))
        try:
            for i in range(n):
                with _naming_beat(scene[1], i / c.FPS):
                    while len(ahead) < min(2 * c.SHOTS_WORKERS, n - i):
                        ahead.append(pool.submit(_write_frame, i + len(ahead), folder))
                    name = ahead.popleft().result(timeout=max(0.0, deadline - time.monotonic()))
                    path = Path(folder, name)
                    data = path.read_bytes()
                    path.unlink()
                yield data
        except BaseException:
            for child in set(multiprocessing.active_children()) - others:
                child.kill()
            raise
        finally:
            pool.shutdown(cancel_futures=True)


@contextmanager
def _naming_beat(wins: Sequence[Window], t: float) -> Iterator[None]:
    """Errors of the frame at `t` as `_frames` raises them, with the beat it belongs to."""
    beat = _window_at(wins, t)
    where = f"beat {beat} ({wins[beat][2].kind}) at {t:.2f} s"
    try:
        yield
    except TimeoutError as exc:
        raise ComposeError(f"{where}: frames timed out after {c.SHOTS_RENDER_TIMEOUT_S} s") from exc
    except Exception as exc:
        raise ToonError(f"{where}: {type(exc).__name__}: {exc}") from exc


def render(script: Script, timings: Sequence[WordTiming], voice: Path, images: Path, out_dir: Path,
           fonts_dir: Path) -> Path:
    """Render out_dir/final.mp4 and return it: toon.load_sprites; windows (voice length from the wav);
    over.ass from over_ass, an under.ass with no events, captions.ass from
    captions_ass.build_toon_ass(timings), all UTF-8 in out_dir; then compose.compose_toon with frames
    from SHOTS_WORKERS processes, each frame_at as opaque RGBA bytes in order, no knocks, and
    timeout_s=SHOTS_RENDER_TIMEOUT_S. ToonError and ComposeError propagate.

    The processes are a concurrent.futures.ProcessPoolExecutor. A worker writes its frame to a file in a
    TemporaryDirectory and returns only the name; the file is deleted once read, the folder on every way
    out. Frame bytes never go through the pool's result pipe: killing a worker in the middle of a long
    message hangs the pool's shutdown on Linux. Any error of a frame, a dead worker or a pool that breaks
    before a submit is a ToonError naming the beat ("beat <i>", as critic_times counts) of the first frame
    not delivered, and frames still missing at SHOTS_RENDER_TIMEOUT_S are a ComposeError. A worker's error
    is cut to SHOTS_ERROR_CHARS before it is sent."""
    sprites = toon.load_sprites(script, images)
    wins = windows(script, timings, compose._wav_seconds(voice))
    under, over, captions = out_dir / "under.ass", out_dir / "over.ass", out_dir / "captions.ass"
    texts = (ass_kit.header(), over_ass(wins), captions_ass.build_toon_ass(list(timings)))
    for path, text in zip((under, over, captions), texts, strict=True):
        path.write_text(text, encoding="utf-8")
    with ExitStack() as cleanup:  # compose stops reading the frames on an error, so close them here

        def frames(n: int) -> Iterator[bytes]:
            return cleanup.enter_context(closing(_frames((script, wins, timings, sprites), n)))

        return compose.compose_toon(
            voice,
            under,
            over,
            captions,
            frames,
            out_dir / "final.mp4",
            fonts_dir,
            out_dir / "logs" / "compose.log",
            timeout_s=c.SHOTS_RENDER_TIMEOUT_S,
        )


def _one_line(error: Exception) -> str:
    return " ".join(str(error).split())


def main(argv: list[str] | None = None) -> int:
    """CLI (see the module docstring). Scripts without shots are skipped. A script whose frames fail
    (ToonError, ComposeError) gets no folder and one stderr line naming it and the error; the rest go
    on. Returns 0 when it ran, 2 for a missing folder or a script that does not parse. Every error is
    printed on one line, since it can hold untrusted text and a line of its own could be a workflow
    command."""
    parser = argparse.ArgumentParser(prog="pipeline.visuals.shots")
    for name in ("scripts_dir", "images_dir", "out_dir"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args(argv)
    for folder in (args.scripts_dir, args.images_dir):
        if not folder.is_dir():
            print(f"folder not found: {folder}", file=sys.stderr)
            return 2
    try:
        scripts = [
            Script.model_validate_json(path.read_text(encoding="utf-8"))
            for path in sorted(args.scripts_dir.glob("*.json"))
        ]
    except (OSError, ValueError) as error:
        print(f"cannot read scripts: {_one_line(error)}", file=sys.stderr)
        return 2
    for script in scripts:
        if script.shots is None:
            continue
        try:
            frames = critic_frames(script, args.images_dir / script.id)
        except (ToonError, ComposeError) as error:
            print(f"{script.id}: {_one_line(error)}", file=sys.stderr)
            continue
        folder = args.out_dir / script.id
        folder.mkdir(parents=True, exist_ok=True)
        for beat, data in enumerate(frames):
            (folder / f"{beat}.jpg").write_bytes(data)
    return 0
