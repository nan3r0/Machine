"""FFmpeg render of background, voice and captions to final.mp4 (task p1-compose).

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
from pipeline.visuals.router import Reveal, Shot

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


# Texture recipes of the spike (p3c-motion-spike); tuning that lives only here.
_FOG_LUT = "clip((val-100)*3,0,255)*0.4"  # mask contrast and strength: roughly 4 to 23% cover
_FOG_SIGMA = 30
_PARTICLE_THRESHOLD = 176  # noise of strength 100 spans 128 +-50, so this lights about 1 cell in 100
_PARTICLE_SIGMA = 2.5
_IRIS_SCALE = 4  # the iris mask is made at 1/4 size
_COUNT_S = constants.COUNTER_STEPS * constants.COUNTER_STEP_S


def _held(frames: int) -> str:
    """Loop one texture frame for exactly `frames` frames on the clip's time base."""
    return f"loop=loop=-1:size=1:start=0,settb=1/{constants.FPS},setpts=N,trim=end_frame={frames}"


def _colour(rgb: str, frames: int) -> str:
    return f"color=c=0x{rgb}:s={constants.WIDTH}x{constants.HEIGHT}:r={constants.FPS},trim=end_frame={frames}"


def _over(i: int, mask: str, rgb: str, frames: int) -> str:
    """A flat colour layer whose alpha is the gray stream `mask`, laid over camera clip [k<i>] into [c<i>]."""
    return (f"{mask}[mm{i}];{_colour(rgb, frames)}[mc{i}];[mc{i}][mm{i}]alphamerge[ml{i}];"
            f"[k{i}][ml{i}]overlay=0:0:format=yuv420:eof_action=pass[c{i}]")


def _fog(i: int, frames: int) -> str:
    drift = constants.FOG_DRIFT_PX
    wide = constants.WIDTH + math.ceil(drift * frames) + 2
    mask = (f"color=c=gray:s=24x43:d=1:r=1,format=gray,noise=alls=90:allf=u:all_seed={101 + i},"
            f"scale={wide}:{constants.HEIGHT}:flags=bicubic,gblur=sigma={_FOG_SIGMA},lut=c0='{_FOG_LUT}',"
            f"{_held(frames)},crop={constants.WIDTH}:{constants.HEIGHT}"
            f":x='min(n*{drift:g},{wide - constants.WIDTH})':y=0")
    return _over(i, mask, constants.FOG_RGB, frames)


# Not a tuning knob: the suspected yuv/gbrp loss follows width mod 16, and 32 also covers a coarser one.
_GBRP_ALIGN = 32


def _ripples(i: int, frames: int) -> str:
    h, px, drift = constants.HEIGHT, constants.RIPPLE_PX, constants.RIPPLE_DRIFT_PX
    # Suspected cause of the black right strip (M1 QA): the yuv/gbrp round trip drops the last 8 columns
    # of a 1080 px frame (1080 mod 16). So the round trip runs on an aligned width, edges smeared
    # outwards so the displacement pulls in no pad colour, and is cropped back at an even offset.
    w = -(-(constants.WIDTH + 2 * (px + 2)) // _GBRP_ALIGN) * _GBRP_ALIGN
    side = (w - constants.WIDTH) // 2 // 2 * 2
    qw, qh = (w + math.ceil(drift * frames) + 4 + 3) // 4, h // 4
    calm = constants.RIPPLE_CALM_TOP
    k = f"clip((Y/{qh}-{calm:g})/{1 - calm:g},0,1)"
    maps = {"x": f"128+{px}*{k}*sin(2*PI*(Y/10+X/90))", "y": f"128+{px}*{k}*sin(2*PI*(Y/7-X/125))"}
    parts = [f"nullsrc=s={qw}x{qh}:d=1:r=1,format=gbrp,geq=r='{e}':g='{e}':b='{e}',"
             f"scale={qw * 4}:{h}:flags=bicubic,{_held(frames)},"
             f"crop={w}:{h}:x='min(n*{drift:g},{qw * 4 - w})':y=0[r{axis}{i}]" for axis, e in maps.items()]
    # Only the rows below the calm top go through gbrp; the top stays the untouched camera clip, so the
    # yuv to rgb round trip cannot change the number's zone.
    cut = 2 * round(h * calm / 2)
    right = w - constants.WIDTH - side
    parts.append(f"[k{i}]split[ka{i}][kb{i}];[kb{i}]pad={w}:{h}:{side}:0,"
                 f"fillborders=left={side}:right={right}:mode=smear,format=gbrp[kg{i}];"
                 f"[kg{i}][rx{i}][ry{i}]displace=edge=smear,format=yuv420p,"
                 f"crop={constants.WIDTH}:{h - cut}:{side}:{cut}[kd{i}];"
                 f"[ka{i}][kd{i}]overlay=0:{cut}:format=yuv420:eof_action=pass[c{i}]")
    return ";".join(parts)


def _particles(i: int, frames: int, kind: str) -> str:
    dx, dy = constants.PARTICLE_DRIFT_PX[kind]
    cell, w, h = constants.PARTICLE_CELL_PX, constants.WIDTH, constants.HEIGHT
    pw = math.ceil((w + abs(dx) * frames + 4) / cell) * cell
    ph = math.ceil((h + abs(dy) * frames + 4) / cell) * cell
    xs, ys = math.ceil(max(0.0, dx) * frames), math.ceil(max(0.0, dy) * frames)
    mask = (f"color=c=gray:s={pw // cell}x{ph // cell}:d=1:r=1,format=gray,"
            f"noise=alls=100:allf=u:all_seed={7 + i},lut=c0='255*gt(val,{_PARTICLE_THRESHOLD})',"
            f"scale={pw}:{ph}:flags=neighbor,gblur=sigma={_PARTICLE_SIGMA:g},"
            f"lut=c0='min(255,val*3)*{constants.PARTICLE_ALPHA:g}',{_held(frames)},"
            f"crop={w}:{h}:x='{xs}-n*({dx:g})':y='{ys}-n*({dy:g})'")
    return _over(i, mask, "FFFFFF", frames)


def _layer(i: int, frames: int, motion: str | None) -> str:
    """The filters from camera clip [k<i>] to [c<i>] for one shot's motion layer (None: pass through)."""
    if motion is None:
        return f"[k{i}]null[c{i}]"
    if motion == "fog":
        return _fog(i, frames)
    if motion == "ripples":
        return _ripples(i, frames)
    if motion in constants.PARTICLE_DRIFT_PX:
        return _particles(i, frames, motion)
    raise ComposeError(f"unknown motion layer {motion!r}")


def _iris(j: int, reveal: Reveal) -> str:
    """O2: dark fog closing in on the overlay number until it covers `reveal.share`, over its seconds."""
    frames = round((reveal.end - reveal.start) * constants.FPS)
    if frames <= 0:
        raise ComposeError(f"a reveal at {reveal.start} s ends at {reveal.end} s")
    w, h, q, edge_px = constants.WIDTH, constants.HEIGHT, _IRIS_SCALE, constants.IRIS_EDGE_PX
    x, y = constants.OVERLAY_NUM_POS
    r0 = (math.hypot(max(x, w - x), max(y, h - y)) + edge_px) / q
    r1 = math.sqrt((1 - reveal.share) * w * h / math.pi) / q
    radius = f"({r1:.2f}+{r0 - r1:.2f}*pow(1-min(T/{_COUNT_S:g},1),3))"
    mask = (f"nullsrc=s={w // q}x{h // q}:r={constants.FPS},trim=end_frame={frames},format=gray,"
            f"geq=lum='clip((hypot(X-{x / q:g},Y-{y / q:g})-{radius})*{255 / (edge_px / q):.2f},0,255)"
            f"*{constants.IRIS_ALPHA:g}',scale={w}:{h}:flags=bicubic")
    return (f"{mask}[im{j}];{_colour(constants.IRIS_RGB, frames)}[ic{j}];"
            f"[ic{j}][im{j}]alphamerge,setpts=PTS+{reveal.start:.3f}/TB[il{j}]")


def _painted_graph(shots: Sequence[Shot], voice_s: float) -> str:
    """Filtergraph that turns inputs 0..n-1 (the paintings) into [painted]: F1, K1, C1, T1, motion, O2.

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
                     f"zoompan={_camera_expr(shot, end - begin)},setsar=1,settb=1/{fps},format=yuv420p[k{i}]")
        parts.append(_layer(i, end - begin, shot.motion))
    joined = "c0"
    for i in range(1, len(shots)):
        parts.append(f"[{joined}][c{i}]xfade=transition={constants.TRANSITION}"
                     f":duration={overlap / fps:g}:offset={offsets[i] / fps:.6f}[x{i}]")
        joined = f"x{i}"
    reveals = [reveal for shot in shots for reveal in shot.reveals]
    for j, reveal in enumerate(reveals):
        parts.append(_iris(j, reveal))
        parts.append(f"[{joined}][il{j}]overlay=0:0:format=yuv420:eof_action=pass[o{j}]")
        joined = f"o{j}"
    return ";".join(parts) + f";[{joined}]null[painted]"


def build_ffmpeg_args(voice: Path, captions: Path, out: Path, fonts_dir: Path,
                      measured: dict[str, str] | None = None, *,
                      scenes: Path | None = None, shots: Sequence[Shot] = (),
                      voice_s: float | None = None) -> list[str]:
    """Return the FFmpeg argument list for the main render, starting with "ffmpeg".

    Solid BACKGROUND_COLOR at WIDTH x HEIGHT and FPS, captions burned in with the subtitles
    filter (fonts from `fonts_dir`), libx264 with yuv420p, AAC audio normalised with loudnorm to
    LOUDNESS_LUFS, `-hide_banner -loglevel error`, and `out` as the last argument. With `voice_s`
    the video stops at round(voice_s * FPS) frames (`-frames:v` on the solid background, a trim in
    the painted graph), since `-shortest` alone can run past the voice; audio is still cut by
    `-shortest`. With `measured` (from `parse_loudnorm_json`) loudnorm runs as pass 2 in linear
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
        if voice_s is not None:
            source += ["-frames:v", str(round(voice_s * constants.FPS))]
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

    The voice length is read from the wav for every render, after `log_path` is created, and
    caps the video. With `shots` the paintings replace the solid background (Ken Burns and zoom
    transitions); their times are checked against the voice's length before FFmpeg runs.
    FFmpeg's full stderr goes to `log_path` (parent folders created). Raises ComposeError, with
    the stderr tail in the message, if an input is missing, the voice wav is unreadable, FFmpeg
    exits non-zero or `out` is missing or empty afterwards.
    """
    for name in (voice, captions, *([scenes] if scenes else []), *(shot.image for shot in shots)):
        if not name.is_file():
            raise ComposeError(f"input missing: {name}")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("", encoding="utf-8")
    voice_s = _wav_seconds(voice)
    if shots:
        _check_shots(shots, voice_s)
    measured = parse_loudnorm_json(_run_ffmpeg(build_measure_args(voice), log_path))
    render_log = _run_ffmpeg(build_ffmpeg_args(voice, captions, out, fonts_dir, measured, scenes=scenes,
                                               shots=shots, voice_s=voice_s), log_path)
    if not out.is_file() or out.stat().st_size == 0:
        raise ComposeError(f"ffmpeg wrote no output at {out}:\n{_tail(render_log)}")
    return out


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
    (linear pass 2 with `measured`, as `build_ffmpeg_args`), to [a]. `-map [v] -map [a]`,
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
    and creates `log_path` first, as `compose`; reads voice_s from the wav; n_frames is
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
