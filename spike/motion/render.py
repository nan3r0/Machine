"""Throwaway p3c-motion-spike (never merged): chained camera, FFmpeg motion layers, number type set
into the painting and a fog reveal for a percent, one timed FFmpeg call per variant.

Usage: python -m spike.motion.render STILLS_DIR OUT_DIR [--dry]
STILLS_DIR holds <story>/<scene>.jpg (and <scene>_mid.jpg) from spike.motion.flux. --dry uses fake word
timings, writes the .ass files and filtergraphs, checks the frame arithmetic, and runs no FFmpeg,
Kokoro or alignment.

Fixed base, approved at G2: K1 at 4x (upscale, then zoompan), F1 centre crop, T1 xfade zoomin at 0.5 s.
Camera. C0: each shot moves on its own, as in p3c-render-spike. C1: every shot pushes from C1_OPEN to
C1_END and the T1 zoom carries the push through the cut; "surge" eases so the push is fastest at both
ends of a shot (into and out of each cut) and slowest mid-shot, "lin" keeps a constant zoom rate.
Under C1 a pan keeps its sideways drift on top of the push; "still" pushes too.
Motion layers (per clip, before the xfade), each a texture made once per clip at low resolution,
looped and scrolled with crop, so no per-frame geq at full size:
  fog      a blurred noise mask over a pale colour, drifting sideways
  ripples  two sine displacement maps scrolled sideways, strongest at the bottom, none in the top 35%
  snow, dust, bubbles  sparse soft dots scrolled down, sideways or up
Overlays. O1: large amber type in a zone the prompt left clear ("top" upper third, "mid" middle band),
soft blurred halo, no box, no outline, fade and slow upward drift, label below. O2 (percent only): a
dark fog iris closes in until it covers that share of the frame, made in FFmpeg (geq on a quarter-size
mask, scaled up), with the O1 type on top.
"""

import json
import math
import subprocess
import sys
import time
import wave
from dataclasses import dataclass
from pathlib import Path

from pipeline.constants import (
    AUDIO_BITRATE,
    AUDIO_SAMPLE_RATE_HZ,
    CAPTION_BAND_TOP_PX,
    COUNTER_STEP_S,
    COUNTER_STEPS,
    DEFAULT_CAMERA,
    FONTS_DIR,
    FPS,
    HEIGHT,
    LOUDNESS_LUFS,
    RENDER_BUDGET_S,
    SAFE_TOP_PX,
    TRUE_PEAK_DBTP,
    WIDTH,
)
from pipeline.render.captions_ass import build_ass, escape_ass_text
from pipeline.render.compose import subtitles_filter_value
from pipeline.schema import Script, WordTiming

W, H = WIDTH, HEIGHT
HERE = Path(__file__).parent
VOICE = "bm_lewis"  # G1, set at runtime on pipeline.voice.kokoro as spike/p3c-voice did
VOICE_LANG = "b"
VOICE_SHA256 = "b5204750dcba01029d2ac9cec17aec3b20a6d64073c579d694a23cb40effbd0e"
VOICE_SPEED = 0.9
KB_UPSCALE = 4
TRANSITION_F = 15  # 0.5 s at 30 fps
PUSH_ZOOM, STILL_ZOOM, PAN_ZOOM = 1.15, 1.03, 1.15  # C0, p3c-render-spike values
C1_END = 1.25  # C1: zoom at the end of every shot; each opens at 1.0 (pulled out)
SURGE = 0.6  # C1 "surge": zoom rate is (1 + SURGE) times the mean at the cuts, (1 - SURGE) mid-shot
CALL_TIMEOUT_S = 1500  # above COMPOSE_TIMEOUT_S, so a slow variant is measured, not killed
FAKE_WORD_S = 0.42

FOG_RGB, FOG_DX = "C9D3DA", 0.3  # pale blue grey; px a frame
FOG_LUT = "clip((val-100)*3,0,255)*0.4"  # mask contrast and strength: roughly 4 to 23% cover
RIPPLE_PX, RIPPLE_DX = 3, 1.0  # largest shift; map scroll in px a frame
PARTICLES = {"snow": (0.6, 2.0), "dust": (0.8, -0.2), "bubbles": (0.0, -2.0)}  # (dx, dy) px a frame
PARTICLE_ALPHA, PARTICLE_CELL = 0.55, 6  # dots are 6 px cells, about 1% of cells lit, then blurred
IRIS_RGB, IRIS_ALPHA, IRIS_EDGE_PX = "1C262D", 0.9, 32
MOTION_LAYERS = ("fog", "ripples", *PARTICLES)

# O1 type. Number amber (the style prefix's accent, E3A332), label cream, halo dark and soft.
ZONES = {"top": ((540, 470), (540, 610)), "mid": ((540, 840), (540, 985))}  # (number, label) centres
NUM_FS, LABEL_FS, HALO_BLUR = 210, 60, 8
DELAY_S, FADE_MS, DRIFT_PX = 0.3, 400, 24
COUNT_S = COUNTER_STEPS * COUNTER_STEP_S

# tag, story, camera, ease, C1 end zoom, motion ("scene" = each scene's own key), overlay, captions and
# type. The answers G2b needs most run first; the every-shot layers, likeliest to run long, run last.
VARIANTS = (
    ("s_c1", "s", "c1", "surge", C1_END, None, "top", True),
    ("s_full_o1top", "s", "c1", "surge", C1_END, "scene", "top", True),
    ("s_c0", "s", "c0", "-", None, None, "top", True),
    ("a_full_o2", "a", "c1", "surge", C1_END, "scene", "o2", True),
    ("s_full_o2", "s", "c1", "surge", C1_END, "scene", "o2", True),
    ("s_full_o1mid", "s", "c1", "surge", C1_END, "scene", "mid", True),
    ("a_full_o1top", "a", "c1", "surge", C1_END, "scene", "top", True),
    ("a_full_o1mid", "a", "c1", "surge", C1_END, "scene", "mid", True),
    ("s_c1_z115", "s", "c1", "surge", 1.15, None, "top", True),
    ("s_c1_z140", "s", "c1", "surge", 1.4, None, "top", True),
    ("s_c1lin", "s", "c1", "lin", C1_END, None, "top", True),
    ("s_bare", "s", "c1", "surge", C1_END, None, None, False),
    ("s_m1fog", "s", "c1", "surge", C1_END, "fog", "top", True),
    ("s_m3particles", "s", "c1", "surge", C1_END, "particles", "top", True),
    ("s_m2ripples", "s", "c1", "surge", C1_END, "ripples", "top", True),
    ("s_c1_again", "s", "c1", "surge", C1_END, None, "top", True),  # run-to-run noise
)
# share of RENDER_BUDGET_S a layer adds: (name, with it, without it). A share smaller than
# run_to_run_noise has no measurable cost.
DELTAS = (
    ("run_to_run_noise", "s_c1_again", "s_c1"),
    ("c1_over_c0", "s_c1", "s_c0"),
    ("captions_and_type", "s_c1", "s_bare"),
    ("m1_fog_all_shots", "s_m1fog", "s_c1"),
    ("m2_ripples_all_shots", "s_m2ripples", "s_c1"),
    ("m3_particles_all_shots", "s_m3particles", "s_c1"),
    ("motion_per_scene", "s_full_o1top", "s_c1"),
    ("o2_fog_reveal", "s_full_o2", "s_full_o1top"),
)


@dataclass(frozen=True)
class Shot:
    scene: int  # 1-based number of the scene whose image this is
    camera: str
    motion: str | None
    has_mid: bool
    start: int  # frames
    end: int


def scene_starts(script: Script, timings: list[WordTiming]) -> list[float]:
    """Scene 1 starts at 0 and holds the hook; scene k starts at its first word.
    The last scene holds the loop line."""
    counts = [len(script.hook.split()), *(len(s.narration.split()) for s in script.scenes)]
    starts, first = [0.0], counts[0]
    for n in counts[1:-1]:
        first += n
        starts.append(timings[first].start)
    return starts


def shots(script: Script, starts: list[float], total: int) -> list[Shot]:
    begins = []
    for n, s in enumerate(script.scenes, 1):
        data = s.visual.data
        if "image" in data:
            motion = data.get("motion")
            assert motion is None or motion in MOTION_LAYERS, f"scene {n}: unknown motion {motion}"
            camera = data.get("camera", DEFAULT_CAMERA)
            begins.append((n, camera, motion, "image_mid" in data, round(starts[n - 1] * FPS)))
    assert begins and begins[0][4] == 0, "scene 1 needs an image"
    ends = [b[4] for b in begins[1:]] + [total]
    found = [Shot(*b, end) for b, end in zip(begins, ends, strict=True)]
    for shot in found:
        assert shot.end - shot.start > 2 * TRANSITION_F, f"shot {shot} is not longer than two transitions"
    return found


def camera(shot: Shot, length: int, v: dict) -> tuple[str, str]:
    """(zoom, x fraction) zoompan expressions over a clip of `length` frames."""
    p = f"min(on/{length - 1},1)"
    if v["camera"] == "c0":
        zoom = {"push_in": f"(1+{PUSH_ZOOM - 1:g}*{p})", "still": f"(1+{STILL_ZOOM - 1:g}*{p})"}
        z = zoom.get(shot.camera, f"{PAN_ZOOM:g}")
    else:
        u = p if v["ease"] == "lin" else f"({p}+{SURGE:g}*sin(2*PI*{p})/(2*PI))"
        z = f"pow({v['end_zoom']:g},{u})"
    fx = {"pan_left": f"(1-{p})", "pan_right": p}.get(shot.camera, "0.5")
    return f"({z})", fx


def painting(i: int, shot: Shot, length: int, v: dict) -> str:
    z, fx = camera(shot, length, v)
    w, h = W * KB_UPSCALE, H * KB_UPSCALE
    return (
        f"[{i}:v]crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',scale={w}:{h}:flags=lanczos,setsar=1,"
        f"format=yuv420p,zoompan=z='{z}':x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*0.5'"
        f":d={length}:s={W}x{H}:fps={FPS},setsar=1,settb=1/{FPS}[k{i}]"
    )


def held(length: int) -> str:
    """Loop one texture frame for exactly `length` frames on the clip's time base."""
    return f"loop=loop=-1:size=1:start=0,settb=1/{FPS},setpts=N,trim=end_frame={length}"


def colour(rgb: str, length: int) -> str:
    return f"color=c=0x{rgb}:s={W}x{H}:r={FPS},trim=end_frame={length}"


def over(i: int, mask: str, rgb: str, length: int) -> str:
    """A flat colour layer whose alpha is the gray stream `mask`, laid over clip [k<i>]."""
    return (
        f"{mask}[mm{i}];{colour(rgb, length)}[mc{i}];[mc{i}][mm{i}]alphamerge[ml{i}];"
        f"[k{i}][ml{i}]overlay=0:0:format=yuv420:eof_action=pass[v{i}]"
    )


def fog(i: int, length: int) -> str:
    fw = W + math.ceil(FOG_DX * length) + 2
    mask = (
        f"color=c=gray:s=24x43:d=1:r=1,format=gray,noise=alls=90:allf=u:all_seed={101 + i},"
        f"scale={fw}:{H}:flags=bicubic,gblur=sigma=30,lut=c0='{FOG_LUT}',{held(length)},"
        f"crop={W}:{H}:x='min(n*{FOG_DX:g},{fw - W})':y=0"
    )
    return over(i, mask, FOG_RGB, length)


def ripples(i: int, length: int) -> str:
    margin = math.ceil(RIPPLE_DX * length) + 4
    qw, qh = (W + margin + 3) // 4, H // 4
    k = f"clip((Y/{qh}-0.35)/0.65,0,1)"
    maps = {
        "x": f"128+{RIPPLE_PX}*{k}*sin(2*PI*(Y/10+X/90))",
        "y": f"128+{RIPPLE_PX}*{k}*sin(2*PI*(Y/7-X/125))",
    }
    parts = []
    for axis, e in maps.items():
        parts.append(
            f"nullsrc=s={qw}x{qh}:d=1:r=1,format=gbrp,geq=r='{e}':g='{e}':b='{e}',"
            f"scale={qw * 4}:{H}:flags=bicubic,{held(length)},"
            f"crop={W}:{H}:x='min(n*{RIPPLE_DX:g},{qw * 4 - W})':y=0[r{axis}{i}]"
        )
    parts.append(f"[k{i}]format=gbrp[kg{i}];[kg{i}][rx{i}][ry{i}]displace=edge=smear,format=yuv420p[v{i}]")
    return ";".join(parts)


def particles(i: int, length: int, kind: str) -> str:
    dx, dy = PARTICLES[kind]
    cell = PARTICLE_CELL
    pw = math.ceil((W + abs(dx) * length + 4) / cell) * cell
    ph = math.ceil((H + abs(dy) * length + 4) / cell) * cell
    xs, ys = math.ceil(max(0.0, dx) * length), math.ceil(max(0.0, dy) * length)
    # noise of strength 100 spans 128 +-50 in whole steps, so "> 176" lights about 1 cell in 100
    mask = (
        f"color=c=gray:s={pw // cell}x{ph // cell}:d=1:r=1,format=gray,"
        f"noise=alls=100:allf=u:all_seed={7 + i},lut=c0='255*gt(val,176)',"
        f"scale={pw}:{ph}:flags=neighbor,gblur=sigma=2.5,lut=c0='min(255,val*3)*{PARTICLE_ALPHA:g}',"
        f"{held(length)},crop={W}:{H}:x='{xs}-n*({dx:g})':y='{ys}-n*({dy:g})'"
    )
    return over(i, mask, "FFFFFF", length)


def motion_for(shot: Shot, mode: str | None) -> str | None:
    if mode == "scene":
        return shot.motion
    if mode == "particles":
        return shot.motion if shot.motion in PARTICLES else "dust"
    return mode


def layer(i: int, length: int, name: str | None) -> str:
    if name is None:
        return f"[k{i}]null[v{i}]"
    if name == "fog":
        return fog(i, length)
    if name == "ripples":
        return ripples(i, length)
    return particles(i, length, name)


def iris(j: int, centre: tuple[int, int], share: float, a: float, b: float) -> str:
    """Dark fog closing in on `centre` until it covers `share` of the frame, over [a, b] seconds."""
    frames = round((b - a) * FPS)
    q = 4
    cx, cy = centre[0] / q, centre[1] / q
    r0 = math.hypot(max(centre[0], W - centre[0]), max(centre[1], H - centre[1])) / q + IRIS_EDGE_PX / q
    r1 = math.sqrt((1 - share) * W * H / math.pi) / q
    radius = f"({r1:.2f}+{r0 - r1:.2f}*pow(1-min(T/{COUNT_S:g},1),3))"
    edge = 255 / (IRIS_EDGE_PX / q)
    mask = (
        f"nullsrc=s={W // q}x{H // q}:r={FPS},trim=end_frame={frames},format=gray,"
        f"geq=lum='clip((hypot(X-{cx:g},Y-{cy:g})-{radius})*{edge:.2f},0,255)*{IRIS_ALPHA:g}',"
        f"scale={W}:{H}:flags=bicubic"
    )
    return (
        f"{mask}[im{j}];{colour(IRIS_RGB, frames)}[ic{j}];"
        f"[ic{j}][im{j}]alphamerge,setpts=PTS+{a:.3f}/TB[il{j}]"
    )


def video_graph(
    found: list[Shot], v: dict, total: int, reveals: list[tuple[tuple[int, int], float, float, float]]
) -> tuple[str, list[dict]]:
    """The picture as filtergraph text ending in [vj], and each clip's frame range."""
    parts, ranges, h = [], [], TRANSITION_F // 2
    last = len(found) - 1
    for i, shot in enumerate(found):
        a, b = max(0, shot.start - h), min(total, shot.end + TRANSITION_F - h)
        name = motion_for(shot, v["motion"])
        parts += [painting(i, shot, b - a, v), layer(i, b - a, name)]
        ranges.append(
            {"scene": shot.scene, "camera": shot.camera, "motion": name, "from_frame": a, "to_frame": b}
        )
    prev = "v0"
    for i, shot in enumerate(found[1:], 1):
        out = f"x{i}"
        parts.append(
            f"[{prev}][v{i}]xfade=transition=zoomin:duration={TRANSITION_F / FPS:g}"
            f":offset={(shot.start - h) / FPS:g}[{out}]"
        )
        prev = out
    for j, (centre, share, a, b) in enumerate(reveals):
        parts.append(iris(j, centre, share, a, b))
        parts.append(f"[{prev}][il{j}]overlay=0:0:format=yuv420:eof_action=pass[o{j}]")
        prev = f"o{j}"
    parts.append(f"[{prev}]null[vj]")
    check_lengths(ranges, total)
    assert last >= 1, "a chained cut needs two shots"
    return ";".join(parts), ranges


def check_lengths(ranges: list[dict], total: int) -> None:
    """The joined clips must last exactly `total` frames, so the pictures stay on the voice."""
    lengths = [r["to_frame"] - r["from_frame"] for r in ranges]
    joined = sum(lengths) - TRANSITION_F * (len(lengths) - 1)
    assert joined == total, f"clips join to {joined} frames, want {total}"


# Overlays (libass). Tags are raw strings: a plain "\f" or "\t" would reach libass as a control byte
# (lessons.md 2026-11-26). Drift is \move, never \org (lessons.md 2026-11-27).
def ass_header() -> str:
    fmt = (
        "Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding"
    )
    halo = "&H60141418,&H80000000"  # outline (blurred into the halo) and back colour
    rest = "0,0,0,100,100,0,0,1"
    return "\n".join(
        [
            "[Script Info]",
            "ScriptType: v4.00+",
            f"PlayResX: {W}",
            f"PlayResY: {H}",
            "WrapStyle: 2",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            f"Format: {fmt}",
            f"Style: Num,Montserrat,{NUM_FS},&H0032A3E3,&H0032A3E3,{halo},1,{rest},6,0,5,0,0,0,1",
            f"Style: Label,Montserrat,{LABEL_FS},&H00CCE6F2,&H00CCE6F2,{halo},1,{rest},4,0,5,0,0,0,1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            "",
        ]
    )


def t(seconds: float) -> str:
    cs = round(seconds * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def event(start: float, end: float, style: str, text: str) -> str:
    return f"Dialogue: 3,{t(start)},{t(end)},{style},,0,0,0,,{text}"


def shown(kind: str, v: int) -> str:
    return {"timer": f"{v // 60}:{v % 60:02d}", "percent": f"{v}%"}.get(kind, f"{v:,}")


def overlay_events(kind: str, label: str, value: str, start: float, end: float, zone: str) -> list[str]:
    """The number counts up with a cubic ease-out, fades in over FADE_MS, drifts up DRIFT_PX over the
    scene and fades out at the end; the label fades and drifts with it."""
    (nx, ny), (lx, ly) = ZONES[zone]
    target = int(value.rstrip("%"))
    t0, t9 = start + DELAY_S, end - 0.05
    span, fade_s = t9 - t0, FADE_MS / 1000

    def y(base: int, at: float) -> int:
        return round(base + DRIFT_PX * (0.5 - (at - t0) / span))

    def fade_in(at: float) -> int:
        return round(255 * max(0.0, 1 - (at - t0) / fade_s))

    events = []
    for k in range(1, COUNTER_STEPS + 1):
        a = t0 + (k - 1) * COUNTER_STEP_S
        b = t9 if k == COUNTER_STEPS else t0 + k * COUNTER_STEP_S
        v = round(target * (1 - (1 - k / COUNTER_STEPS) ** 3))
        ms = round((b - a) * 1000)
        if k == COUNTER_STEPS:
            f = rf"\fade(0,0,255,0,0,{ms - FADE_MS},{ms})"
        elif a - t0 < fade_s:
            f = rf"\fade({fade_in(a)},{fade_in(b)},{fade_in(b)},0,{ms},{ms},{ms})"
        else:
            f = ""
        tags = rf"{{\move({nx},{y(ny, a)},{nx},{y(ny, b)})\blur{HALO_BLUR}{f}}}"
        events.append(event(a, b, "Num", tags + shown(kind, v)))
    tags = rf"{{\move({lx},{y(ly, t0)},{lx},{y(ly, t9)})\blur{HALO_BLUR}\fad({FADE_MS},{FADE_MS})}}"
    events.append(event(t0, t9, "Label", tags + escape_ass_text(label)))
    return events


def overlays(script: Script, starts: list[float], voice_s: float) -> list[tuple[int, dict, float, float]]:
    ends = starts[1:] + [voice_s]
    return [
        (n, s.visual.data["overlay"], a, b)
        for n, (s, a, b) in enumerate(zip(script.scenes, starts, ends, strict=True), 1)
        if s.visual.data.get("overlay")
    ]


def scenes_ass(found: list[tuple[int, dict, float, float]], zone: str) -> str:
    events = []
    for _, ov, a, b in found:
        events += overlay_events(ov["kind"], ov["label"], ov["value"], a, b, zone)
    for line in events:
        assert not any(ord(ch) < 0x20 for ch in line), f"control character in {line[:60]}"
    (_, ny), (_, ly) = ZONES[zone]
    assert SAFE_TOP_PX < ny - NUM_FS // 2 - DRIFT_PX and ly + LABEL_FS // 2 + DRIFT_PX < CAPTION_BAND_TOP_PX
    return ass_header() + "\n".join(events) + "\n"


def ffmpeg_args(stills: list[Path], voice: Path, graph: str, subs: list[Path], out: Path) -> list[str]:
    fonts = f":fontsdir={subtitles_filter_value(Path(FONTS_DIR))}"
    chain = ",".join(f"subtitles=filename={subtitles_filter_value(p)}{fonts}" for p in subs) or "null"
    graph += f";[vj]{chain}[v];[{len(stills)}:a]loudnorm=I={LOUDNESS_LUFS:g}:TP={TRUE_PEAK_DBTP:g}[a]"
    inputs = [arg for s in stills for arg in ("-framerate", str(FPS), "-i", str(s))]
    return [
        *("ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y"),
        *inputs,
        *("-i", str(voice), "-filter_complex", graph, "-map", "[v]", "-map", "[a]"),
        *("-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS)),
        *("-c:a", "aac", "-b:a", AUDIO_BITRATE, "-ar", str(AUDIO_SAMPLE_RATE_HZ), "-shortest", str(out)),
    ]


def run(args: list[str], log: Path, timeout: float = 300) -> float:
    started = time.perf_counter()
    result = subprocess.run(
        args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
    )
    log.write_text(result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{log.name}: ffmpeg exited {result.returncode}: {result.stderr[-1500:]}")
    return round(time.perf_counter() - started, 2)


def voice_for(script: Script, folder: Path, dry: bool) -> tuple[list[WordTiming], float]:
    words = script.narration_words()
    if dry:
        timings = [
            WordTiming(word=w, start=i * FAKE_WORD_S, end=(i + 1) * FAKE_WORD_S) for i, w in enumerate(words)
        ]
        return timings, len(words) * FAKE_WORD_S + 0.5
    from pipeline.voice import align, kokoro  # runner only: torch and stable-ts

    # Read at call time, so setting them here is enough. The voice name is a default argument, bound
    # at import, so it is passed explicitly.
    kokoro.VOICE_LANG_CODE = VOICE_LANG
    kokoro.VOICE_FILE_SHA256 = {**kokoro.VOICE_FILE_SHA256, f"voices/{VOICE}.pt": VOICE_SHA256}
    voice = folder / "voice.wav"
    kokoro.synthesize(script.narration_text(), voice, Path(".cache/models"), voice=VOICE, speed=VOICE_SPEED)
    timings = align.align_words(voice, script.narration_text(), Path(".cache/models"))
    with wave.open(str(voice)) as w:
        return timings, w.getnframes() / w.getframerate()


def probe(path: Path) -> dict[str, float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    ).stdout
    return {s["codec_type"]: float(s["duration"]) for s in json.loads(out)["streams"]}


def grab(video: Path, at: float, vf: str, png: Path, log_dir: Path) -> None:
    q = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{max(0.0, at):.3f}"]
    run(
        [*q, "-i", str(video), "-vf", vf, "-frames:v", "1", str(png)],
        log_dir / f"{png.stem}.log",
        timeout=600,
    )


def evidence(video: Path, tag: str, found: list[Shot], ovs: list, overlay: str | None, out: Path) -> None:
    """Strips and full-resolution frames for G2b and visual QA."""
    logs = out / "logs"
    for i in (1, len(found) // 2):  # two chained cuts: 8 frames 0.125 s apart across each
        cut = found[i].start / FPS
        grab(video, cut - 0.5, "fps=8,scale=270:-2,tile=8x1", out / f"{tag}_cut{i}_strip.png", logs)
    picks = "+".join(f"eq(n,{(s.start + s.end) // 2})" for s in found)
    grab(video, 0, f"select='{picks}',scale=270:480,tile={len(found)}x1", out / f"{tag}_shots.png", logs)
    if overlay is None:
        return
    for n, ov, a, _ in ovs:
        grab(
            video, a + DELAY_S + COUNT_S + 0.4, "null", out / f"{tag}_scene{n}_{ov['kind']}_settled.png", logs
        )
        if overlay == "o2" and ov["kind"] == "percent":
            grab(video, a + DELAY_S + COUNT_S / 2, "null", out / f"{tag}_scene{n}_reveal_midmove.png", logs)


def stills_for(found: list[Shot], story: str, zone: str, stills_dir: Path) -> list[Path]:
    return [
        stills_dir / story / f"{s.scene}{'_mid' if zone == 'mid' and s.has_mid else ''}.jpg" for s in found
    ]


def render_variant(v: dict, ctx: dict, stills_dir: Path, out: Path, dry: bool) -> dict:
    script, voice_s, starts, folder = ctx[v["story"]]
    total = round(voice_s * FPS)
    found = shots(script, starts, total)
    ovs = overlays(script, starts, voice_s)
    zone = "top" if v["overlay"] in ("top", "o2") else v["overlay"]
    reveals = [
        (ZONES["top"][0], int(ov["value"].rstrip("%")) / 100, a + DELAY_S, b)
        for _, ov, a, b in ovs
        if v["overlay"] == "o2" and ov["kind"] == "percent"
    ]
    graph, ranges = video_graph(found, v, total, reveals)
    subs = [folder / f"scenes_{zone}.ass", folder / "captions.ass"] if v["subs"] else []
    video = out / f"{v['tag']}.mp4"
    args = ffmpeg_args(
        stills_for(found, v["story"], zone or "top", stills_dir), folder / "voice.wav", graph, subs, video
    )
    record: dict = {**v, "voice": VOICE, "voice_s": round(voice_s, 3), "shots": ranges}
    record["scene_starts_s"] = [round(s, 3) for s in starts]
    (out / "graphs").mkdir(parents=True, exist_ok=True)
    (out / "graphs" / f"{v['tag']}.txt").write_text(graph, encoding="utf-8")
    if dry:
        return record
    seconds = run(args, out / "logs" / f"{v['tag']}.log", timeout=CALL_TIMEOUT_S)
    streams = probe(video)
    record.update(
        compose_s=seconds,
        budget_share=round(seconds / RENDER_BUDGET_S, 3),
        mp4_mb=round(video.stat().st_size / 1e6, 2),
        video_s=streams.get("video"),
        audio_s=streams.get("audio"),
        sync_ok=abs(streams.get("video", 0) - voice_s) <= 2 / FPS,
    )
    evidence(video, v["tag"], found, ovs, v["overlay"], out)
    return record


def shares(results: list[dict]) -> dict[str, float]:
    seconds = {r["tag"]: r["compose_s"] for r in results if "compose_s" in r}
    return {
        name: round((seconds[a] - seconds[b]) / RENDER_BUDGET_S, 3)
        for name, a, b in DELTAS
        if a in seconds and b in seconds
    }


def main(argv: list[str]) -> int:
    stills_dir, out, dry = Path(argv[0]), Path(argv[1]), "--dry" in argv
    (out / "logs").mkdir(parents=True, exist_ok=True)
    keys = ("tag", "story", "camera", "ease", "end_zoom", "motion", "overlay", "subs")
    variants = [dict(zip(keys, row, strict=True)) for row in VARIANTS]
    ctx = {}
    for story in sorted({v["story"] for v in variants}):
        script = Script.model_validate_json((HERE / f"{story}.json").read_text(encoding="utf-8"))
        folder = out / story
        folder.mkdir(parents=True, exist_ok=True)
        timings, voice_s = voice_for(script, folder, dry)
        starts = scene_starts(script, timings)
        (folder / "captions.ass").write_text(build_ass(timings), encoding="utf-8")
        for zone in ZONES:
            ass = scenes_ass(overlays(script, starts, voice_s), zone)
            (folder / f"scenes_{zone}.ass").write_text(ass, encoding="utf-8")
        ctx[story] = (script, voice_s, starts, folder)
    results, failed = [], False
    summary: dict = {"budget_s": RENDER_BUDGET_S, "variants": results}
    for v in variants:
        try:
            results.append(render_variant(v, ctx, stills_dir, out, dry))
        except subprocess.TimeoutExpired as exc:
            # Over the call timeout is a measurement (the variant does not fit), not a spike failure.
            results.append({**v, "timed_out_after_s": exc.timeout})
        except (RuntimeError, OSError, AssertionError) as exc:
            failed = True
            results.append({**v, "error": str(exc)[-1500:]})
        summary["shares"] = shares(results)
        (out / "results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    for r in results:
        print(
            r["tag"],
            r.get("compose_s", "-"),
            r.get("budget_share", "-"),
            r.get("sync_ok", "-"),
            r.get("error", "")[:200],
        )
    print("shares", summary["shares"])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
