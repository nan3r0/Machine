"""FFmpeg render of the board frames, voice and captions to final.mp4 (task p1-compose).

FFmpeg always gets an argument list through subprocess, never a shell string.
"""

import contextlib
import json
import math
import subprocess
import threading
import time
import wave
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path, PurePath

from pipeline import constants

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
    """Return the measured_* values loudnorm printed as a JSON block at the end of `stderr`.

    A silent voice makes loudnorm print `-inf` and pass 2 refuses it, so any value that is not a
    finite number gives an empty dict: the caller then runs loudnorm in one pass without measured_*.
    """
    start, end = stderr.rfind("{"), stderr.rfind("}")
    try:
        data = json.loads(stderr[start:end + 1])
        measured = {option: str(data[field]) for option, field in _MEASURED_FIELDS.items()}
        if not all(math.isfinite(float(value)) for value in measured.values()):
            return {}
        return measured
    except (ValueError, KeyError) as exc:
        raise ComposeError("loudnorm pass 1 printed no measurement") from exc


def _wav_seconds(voice: Path) -> float:
    try:
        with wave.open(str(voice), "rb") as wav:
            return wav.getnframes() / wav.getframerate()
    except (wave.Error, EOFError, OSError) as exc:
        raise ComposeError(f"cannot read the voice length of {voice}: {exc}") from exc


def build_toon_measure_args(voice: Path, knocks: Sequence[float], voice_s: float) -> list[str]:
    """Loudnorm pass 1 of a toon render: `build_measure_args(voice)` when `knocks` is empty, else the
    same measurement of the mix pass 2 normalises (voice plus knocks, as in `build_toon_args`), so
    linear mode lands on LOUDNESS_LUFS. Keeps `-nostdin`."""
    if not knocks:
        return build_measure_args(voice)
    graph = f"{_knock_mix(0, 1)}{_loudnorm_target()}:print_format=json[a]"
    return ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "info", "-i", str(voice),
            *_knock_input(knocks, voice_s), "-filter_complex", graph, "-map", "[a]", "-f", "null", "-"]


def _knock_input(knocks: Sequence[float], voice_s: float) -> list[str]:
    # The expression is single-quoted: its commas would otherwise end the filter.
    terms = "+".join(
        f"{constants.TOON_KNOCK_GAIN:g}*sin(2*PI*{constants.TOON_KNOCK_HZ:g}*(t-{ti:g}))"
        f"*exp(-max(t-{ti:g},0)/{constants.TOON_KNOCK_DECAY_S:g})"
        f"*gte(t,{ti:g})*lt(t,{ti + constants.TOON_KNOCK_S:g})"
        for ti in knocks)
    return ["-f", "lavfi", "-i", f"aevalsrc=exprs='{terms}':s={constants.AUDIO_SAMPLE_RATE_HZ}:d={voice_s:g}"]


def _knock_mix(voice_input: int, knock_input: int) -> str:
    return f"[{voice_input}:a][{knock_input}:a]amix=inputs=2:normalize=0:duration=first,"


def build_toon_args(voice: Path, under: Path, over: Path, captions: Path, out: Path, fonts_dir: Path,
                    measured: dict[str, str] | None, n_frames: int, knocks: Sequence[float],
                    voice_s: float) -> list[str]:
    """The FFmpeg argument list of a toon render (spike render_args), starting with "ffmpeg", with
    `-hide_banner -loglevel error -y` and no `-nostdin` (the sprite layer comes on stdin). Inputs in
    order: 0, a lavfi `color` of TOON_RGB["bg"] at WIDTH x HEIGHT and FPS; 1, `pipe:0` as `-f rawvideo
    -pix_fmt rgba -s WIDTHxHEIGHT -r FPS`; 2, `voice`; 3, only with `knocks`, a lavfi `aevalsrc` at
    AUDIO_SAMPLE_RATE_HZ lasting `voice_s` that sums one term per knock time: TOON_KNOCK_GAIN x
    sin(2 pi TOON_KNOCK_HZ (t - ti)) x exp(-(t - ti) / TOON_KNOCK_DECAY_S) for ti <= t < ti +
    TOON_KNOCK_S, else 0. The exponent is written clamped, `exp(-max(t-ti,0)/D)` with ti as `:g`:
    FFmpeg evaluates every factor, so an unclamped exp() overflows to inf more than about 28 s before
    a knock and inf x 0 from the gate is NaN through amix and loudnorm. One `-filter_complex`:
    `under` burned on input 0 with the subtitles filter, input 1 overlaid at 0:0 (straight alpha,
    eof_action pass), then `over`, then `captions` (fonts from `fonts_dir`, every path
    through `subtitles_filter_value`), to [v]; the audio is input 2, or inputs 2 and 3 through
    `amix` with normalize=0 and duration=first, then loudnorm to LOUDNESS_LUFS and TRUE_PEAK_DBTP
    (linear pass 2 with `measured`), to [a]. `-map [v] -map [a]`,
    `-frames:v n_frames` after the last input, libx264 yuv420p at FPS, AAC at AUDIO_BITRATE and
    AUDIO_SAMPLE_RATE_HZ, `-shortest`, and `out` last."""
    fontsdir = f":fontsdir={_quote_filter_arg(fonts_dir)}"

    def burn(path: Path) -> str:
        return f"subtitles=filename={subtitles_filter_value(path)}{fontsdir}"

    loudnorm = _loudnorm_target()
    if measured:
        loudnorm += "".join(f":{option}={value}" for option, value in measured.items()) + ":linear=true"
    audio_in = _knock_mix(2, 3) if knocks else "[2:a]"
    graph = (f"[0:v]{burn(under)}[u];[1:v]format=rgba[s];[u][s]overlay=0:0:eof_action=pass[o];"
             f"[o]{burn(over)},{burn(captions)}[v];{audio_in}{loudnorm}[a]")
    size = f"{constants.WIDTH}x{constants.HEIGHT}"
    background = f"color=c=0x{constants.TOON_RGB['bg']}:s={size}:r={constants.FPS}"
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", background,
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", size, "-r", str(constants.FPS), "-i", "pipe:0",
        "-i", str(voice),
        *(_knock_input(knocks, voice_s) if knocks else []),
        "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
        "-frames:v", str(n_frames),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(constants.FPS),
        "-c:a", "aac", "-b:a", constants.AUDIO_BITRATE, "-ar", str(constants.AUDIO_SAMPLE_RATE_HZ),
        "-shortest",
        str(out),
    ]


def compose_toon(voice: Path, under: Path, over: Path, captions: Path,
                 frames: Callable[[int], Iterator[bytes]], out: Path, fonts_dir: Path, log_path: Path,
                 knocks: Sequence[float] = (), timeout_s: float = constants.COMPOSE_TIMEOUT_S) -> Path:
    """Render a toon `out` and return it. Checks every input file exists (ComposeError "input missing")
    and creates `log_path` first; reads voice_s from the wav; n_frames is
    round(voice_s x FPS). Runs `build_toon_measure_args` (through `_run_ffmpeg`), then
    `build_toon_args` with subprocess.Popen, stdin a pipe and stderr appended to `log_path` (never a
    pipe: a full stderr pipe would block FFmpeg while this writes frames), and writes every frame of
    `frames(n_frames)` to stdin, then closes it and waits. Raises ComposeError, with the log's tail, when
    the frames and the wait together take over `timeout_s` (FFmpeg is killed), when FFmpeg exits
    non-zero or stops reading, or when `out` is missing or empty. FFmpeg is killed on any error while
    frames are written."""
    for name in (voice, under, over, captions):
        if not name.is_file():
            raise ComposeError(f"input missing: {name}")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("", encoding="utf-8")
    voice_s = _wav_seconds(voice)
    n_frames = round(voice_s * constants.FPS)
    measured = parse_loudnorm_json(_run_ffmpeg(build_toon_measure_args(voice, knocks, voice_s), log_path))
    args = build_toon_args(voice, under, over, captions, out, fonts_dir, measured, n_frames, knocks, voice_s)
    code = _pipe_frames(args, frames(n_frames), log_path, timeout_s)
    if code != 0:
        raise ComposeError(f"ffmpeg exited {code}:\n{_log_tail(log_path)}")
    if not out.is_file() or out.stat().st_size == 0:
        raise ComposeError(f"ffmpeg wrote no output at {out}:\n{_log_tail(log_path)}")
    return out


def _pipe_frames(args: list[str], frames: Iterator[bytes], log_path: Path, timeout_s: float) -> int:
    """Run FFmpeg with `frames` on its stdin and return its exit code. FFmpeg is killed on any error
    and after `timeout_s`."""
    deadline = time.monotonic() + timeout_s
    timed_out = f"ffmpeg timed out after {timeout_s:g} s"
    with log_path.open("ab") as err:
        try:
            proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err)
        except OSError as exc:
            raise ComposeError(f"could not run ffmpeg: {exc}") from exc
        if proc.stdin is None:
            proc.kill()
            raise ComposeError("ffmpeg started without a stdin pipe")
        # A write to a hung FFmpeg blocks, so the deadline checks below never run without this.
        watchdog = threading.Timer(timeout_s, proc.kill)
        watchdog.start()
        try:
            for frame in frames:
                proc.stdin.write(frame)
                if time.monotonic() > deadline:
                    raise ComposeError(f"{timed_out}\n{_log_tail(log_path)}")
            proc.stdin.close()
            return proc.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired as exc:
            _stop(proc)
            raise ComposeError(f"{timed_out}\n{_log_tail(log_path)}") from exc
        except OSError as exc:
            _stop(proc)
            reason = timed_out if time.monotonic() > deadline else f"ffmpeg stopped reading frames: {exc}"
            raise ComposeError(f"{reason}\n{_log_tail(log_path)}") from exc
        except BaseException:
            _stop(proc)
            raise
        finally:
            watchdog.cancel()


def _stop(proc: subprocess.Popen[bytes]) -> None:
    proc.kill()
    proc.wait()
    if proc.stdin is not None:
        # Closing flushes what is still buffered into a pipe nobody reads now; the caller's error stands.
        with contextlib.suppress(OSError):
            proc.stdin.close()


def _log_tail(log_path: Path) -> str:
    return _tail(log_path.read_text(encoding="utf-8", errors="replace"))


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
