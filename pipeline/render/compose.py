"""FFmpeg render of background, voice and captions to final.mp4 (task p1-compose).

FFmpeg always gets an argument list through subprocess, never a shell string.
"""

import json
import subprocess
import wave
from collections.abc import Sequence
from pathlib import Path, PurePath

from pipeline import constants
from pipeline.visuals.router import Shot

# loudnorm option name -> field in its pass 1 JSON.
_MEASURED_FIELDS = {"measured_I": "input_i", "measured_TP": "input_tp",
                    "measured_LRA": "input_lra", "measured_thresh": "input_thresh",
                    "offset": "target_offset"}


class ComposeError(RuntimeError):
    """FFmpeg failed. The message ends with the tail of FFmpeg's stderr."""


def subtitles_filter_value(path: PurePath) -> str:
    """Escape `path` for use as `subtitles=<value>` inside an FFmpeg filtergraph.

    Works for Windows paths (backslashes become `/`, the drive colon becomes `\\:`, so
    `C:\\work\\captions.ass` contains `C\\:/work/captions.ass`) and for Linux paths containing
    spaces, `'`, `,`, `[`, `]` or `;`.
    """
    return _quote_filter_arg(path)


def _quote_filter_arg(path: PurePath) -> str:
    """Escape for the option parser (backslash, colon, quote), then single-quote for the filtergraph."""
    option = path.as_posix().replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return "'" + option.replace("'", "'\\''") + "'"


def _loudnorm_target() -> str:
    return f"loudnorm=I={constants.LOUDNESS_LUFS:g}:TP={constants.TRUE_PEAK_DBTP:g}"


def build_measure_args(voice: Path) -> list[str]:
    """Return the FFmpeg argument list for loudnorm pass 1: measure `voice`, write nothing."""
    return ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "info", "-i", str(voice),
            "-af", f"{_loudnorm_target()}:print_format=json", "-f", "null", "-"]


def parse_loudnorm_json(stderr: str) -> dict[str, str]:
    """Return the measured_* values loudnorm printed as a JSON block at the end of `stderr`."""
    start, end = stderr.rfind("{"), stderr.rfind("}")
    try:
        data = json.loads(stderr[start:end + 1])
        return {option: str(data[field]) for option, field in _MEASURED_FIELDS.items()}
    except (ValueError, KeyError) as exc:
        raise ComposeError("loudnorm pass 1 printed no measurement") from exc


def _wav_seconds(voice: Path) -> float:
    try:
        with wave.open(str(voice), "rb") as wav:
            return wav.getnframes() / wav.getframerate()
    except (wave.Error, EOFError, OSError) as exc:
        raise ComposeError(f"cannot read the voice length of {voice}: {exc}") from exc


def _check_shots(shots: Sequence[Shot], voice_s: float) -> None:
    """Raise ComposeError for a first shot not at 0, starts not increasing or a shot under SHOT_MIN_S."""
    if shots[0].start != 0:
        raise ComposeError(f"the first shot must start at 0, not {shots[0].start}")
    ends = [shot.start for shot in shots[1:]] + [voice_s]
    for shot, end in zip(shots, ends, strict=True):
        if end - shot.start < constants.SHOT_MIN_S:
            raise ComposeError(f"shot at {shot.start} s is shorter than {constants.SHOT_MIN_S} s "
                               "(or starts are not increasing)")


def _camera_expr(shot: Shot, frames: int) -> str:
    """zoompan options for one clip: the C1 zoom about the centre, plus a pan's drift across the margin."""
    z0, z1 = shot.zoom
    p = f"(on/{frames})"
    u = f"({p}+{constants.CHAIN_SURGE:g}*sin(2*PI*{p})/(2*PI))"
    shift = {"pan_right": p, "pan_left": f"(1-{p})"}.get(shot.camera, "0.5")
    return (f"z='{z0:g}*pow({z1 / z0:g},{u})':x='(iw-iw/zoom)*{shift}':y='(ih-ih/zoom)/2'"
            f":d={frames}:s={constants.WIDTH}x{constants.HEIGHT}:fps={constants.FPS}")


def _painted_graph(shots: Sequence[Shot], voice_s: float) -> str:
    """Filtergraph that turns inputs 0..n-1 (the paintings) into [painted]: F1, K1, C1 and T1.

    Works in whole frames: a clip runs from half a transition before its shot to half after, so
    neighbouring clips overlap by exactly one xfade and the video has round(voice_s * FPS) frames.
    """
    _check_shots(shots, voice_s)
    fps, total = constants.FPS, round(voice_s * constants.FPS)
    overlap = round(constants.TRANSITION_S * fps)
    before = overlap // 2
    cuts = [round(shot.start * fps) for shot in shots] + [total]
    big = f"{constants.WIDTH * constants.KB_UPSCALE}:{constants.HEIGHT * constants.KB_UPSCALE}"
    parts, offsets = [], []
    for i, shot in enumerate(shots):
        begin = cuts[i] - (before if i else 0)
        end = cuts[i + 1] + (overlap - before if i + 1 < len(shots) else 0)
        offsets.append(begin)
        parts.append(f"[{i}:v]crop=ih*{constants.WIDTH}/{constants.HEIGHT}:ih,scale={big}:flags=lanczos,"
                     f"zoompan={_camera_expr(shot, end - begin)},setsar=1,format=yuv420p[c{i}]")
    joined = "c0"
    for i in range(1, len(shots)):
        parts.append(f"[{joined}][c{i}]xfade=transition={constants.TRANSITION}"
                     f":duration={overlap / fps:g}:offset={offsets[i] / fps:.6f}[x{i}]")
        joined = f"x{i}"
    return ";".join(parts) + f";[{joined}]null[painted]"


def build_ffmpeg_args(voice: Path, captions: Path, out: Path, fonts_dir: Path,
                      measured: dict[str, str] | None = None, *,
                      scenes: Path | None = None, shots: Sequence[Shot] = (),
                      voice_s: float | None = None) -> list[str]:
    """Return the FFmpeg argument list for the main render, starting with "ffmpeg".

    Solid BACKGROUND_COLOR at WIDTH x HEIGHT and FPS, captions burned in with the subtitles
    filter (fonts from `fonts_dir`), libx264 with yuv420p, AAC audio normalised with loudnorm to
    LOUDNESS_LUFS, `-hide_banner -loglevel error`, and `out` as the last argument. The video ends
    with the voice. With `measured` (from `parse_loudnorm_json`) loudnorm runs as pass 2 in linear
    mode, which lands on the target; without it, single pass. With `scenes` (an .ass file), it is
    burned in first, so the captions sit on top of it.
    """
    loudnorm = _loudnorm_target()
    if measured:
        loudnorm += "".join(f":{option}={value}" for option, value in measured.items())
        loudnorm += ":linear=true"
    fontsdir = f":fontsdir={_quote_filter_arg(fonts_dir)}"
    layers = ([scenes] if scenes else []) + [captions]
    subtitles = ",".join(f"subtitles=filename={subtitles_filter_value(layer)}{fontsdir}" for layer in layers)
    size = f"{constants.WIDTH}x{constants.HEIGHT}"
    if shots:
        if voice_s is None:
            raise ComposeError("voice_s is needed to place shots")
        graph = f"{_painted_graph(shots, voice_s)};[painted]{subtitles}[v]"
        inputs = [arg for shot in shots for arg in ("-i", str(shot.image))]
        source = [*inputs, "-i", str(voice), "-filter_complex", graph,
                  "-map", "[v]", "-map", f"{len(shots)}:a"]
    else:
        background = f"color=c={constants.BACKGROUND_COLOR}:s={size}:r={constants.FPS}"
        source = ["-f", "lavfi", "-i", background, "-i", str(voice), "-vf", subtitles]
    return [
        "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        *source,
        "-af", loudnorm,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(constants.FPS),
        "-c:a", "aac", "-b:a", constants.AUDIO_BITRATE, "-ar", str(constants.AUDIO_SAMPLE_RATE_HZ),
        "-shortest",
        str(out),
    ]


def compose(voice: Path, captions: Path, out: Path, fonts_dir: Path, log_path: Path, *,
            scenes: Path | None = None, shots: Sequence[Shot] = ()) -> Path:
    """Render `out` from `voice`, `captions` and the optional `scenes` .ass, and return `out`.

    With `shots` the paintings replace the solid background (Ken Burns and zoom transitions);
    their times are checked against the voice's length before FFmpeg runs.
    FFmpeg's full stderr goes to `log_path` (parent folders created). Raises ComposeError, with
    the stderr tail in the message, if an input is missing, FFmpeg exits non-zero or `out` is
    missing or empty afterwards.
    """
    for name in (voice, captions, *([scenes] if scenes else []), *(shot.image for shot in shots)):
        if not name.is_file():
            raise ComposeError(f"input missing: {name}")
    voice_s = _wav_seconds(voice) if shots else None
    if shots and voice_s is not None:
        _check_shots(shots, voice_s)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("", encoding="utf-8")
    measured = parse_loudnorm_json(_run_ffmpeg(build_measure_args(voice), log_path))
    render_log = _run_ffmpeg(build_ffmpeg_args(voice, captions, out, fonts_dir, measured, scenes=scenes,
                                               shots=shots, voice_s=voice_s), log_path)
    if not out.is_file() or out.stat().st_size == 0:
        raise ComposeError(f"ffmpeg wrote no output at {out}:\n{_tail(render_log)}")
    return out


def _tail(stderr: str) -> str:
    return "\n".join(stderr.splitlines()[-constants.COMPOSE_STDERR_TAIL_LINES:])


def _log_partial(log_path: Path, partial: str | bytes | None) -> None:
    """Append what FFmpeg printed before a timeout; TimeoutExpired may hold bytes or None."""
    if isinstance(partial, bytes):
        partial = partial.decode("utf-8", errors="replace")
    if partial:
        with log_path.open("a", encoding="utf-8") as log:
            log.write(partial)


def _run_ffmpeg(args: list[str], log_path: Path) -> str:
    """Run FFmpeg, append its stderr to `log_path` and return it. Raises ComposeError on failure."""
    try:
        result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=constants.COMPOSE_TIMEOUT_S)
    except subprocess.TimeoutExpired as exc:
        _log_partial(log_path, exc.stderr)
        raise ComposeError(f"ffmpeg timed out after {constants.COMPOSE_TIMEOUT_S} s") from exc
    except OSError as exc:
        raise ComposeError(f"could not run ffmpeg: {exc}") from exc
    with log_path.open("a", encoding="utf-8") as log:
        log.write(result.stderr)
    if result.returncode != 0:
        raise ComposeError(f"ffmpeg exited {result.returncode}:\n{_tail(result.stderr)}")
    return result.stderr
