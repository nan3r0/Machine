"""Visual router: scene spans, the painted shots and the scenes.ass overlays (task p3c-router-paint).

A painted video is its paintings (plan_shots, drawn by compose) with the overlays in scenes.ass on
top. A script with no painting renders on the flat set DEFAULT_SET[template] for the whole video,
overlays included; paintings and sets never mix. A chart or steps script with a `diagram` key is a
diagram video instead (task p3c-router-diagram), drawn through the `diagram` module.
Trusts a validated script. The only file read is art.load_set, called through the `art` module (and
overlays through `overlays`) so tests can replace them.
"""

from dataclasses import dataclass, replace
from pathlib import Path

from pipeline import constants as c
from pipeline.schema import Script, WordTiming
from pipeline.visuals import art, diagram, overlays
from pipeline.visuals.ass_kit import header
from pipeline.visuals.sets import set_events


@dataclass(frozen=True)
class Span:
    """The stretch of the video that story scene `index` (0-based) is on screen."""

    index: int
    start: float
    end: float


@dataclass(frozen=True)
class Reveal:
    """The O2 fog reveal of a percent overlay, in absolute seconds of the video. From `start`, dark fog
    (IRIS_RGB at IRIS_ALPHA, soft edge IRIS_EDGE_PX) closes in on OVERLAY_NUM_POS over the count-up
    time (COUNTER_STEPS * COUNTER_STEP_S) until it covers `share` (0 to 1) of the frame, then holds
    until `end`, when it is gone."""

    share: float
    start: float
    end: float


@dataclass(frozen=True)
class Shot:
    """One painting on screen, as compose receives it (contract of p3c-contracts-render).

    `image` is the painting's file. The shot starts at `start` seconds (the first shot at 0) and runs
    to the next shot's start, the last one to the end of the voice. `camera` is in CAMERA_MOVES,
    `motion` in MOTION_LAYERS or None, and `zoom` is (opening, ending) zoom, eased as constants.py
    describes for C1. `reveals` start inside the shot; the last shot's may end after the voice, as
    its overlay does, and -shortest cuts them.
    """

    image: Path
    start: float
    camera: str
    motion: str | None
    zoom: tuple[float, float]
    reveals: tuple[Reveal, ...] = ()


def plan_shots(script: Script, timings: list[WordTiming], images: Path) -> list[Shot]:
    """The shots of a painted video; [] means the whole video takes the flat set fallback.

    `images` is IMAGES_DIR/<script id>. A scene whose `image` key has a file `images/<n>.jpg` (n the
    1-based scene number) starts a new shot at its span's start; any other scene extends the shot
    before it. The first painting found is shown from 0. A later picture change is skipped, so the
    painting before it holds, when it comes less than SHOT_MIN_S after the start of the shot kept
    before it or less than SHOT_MIN_S before timings[-1].end. Every shot of a painted script chains:
    zoom (CHAIN_OPEN_ZOOM, CHAIN_END_ZOOM). camera and motion come from the scene whose painting it
    is (camera DEFAULT_CAMERA when absent). A percent overlay adds a Reveal of share value / 100
    from its scene start + OVERLAY_DELAY_S to its scene end (the last scene's end + SCENE_TAIL_S, where
    build_scenes_ass ends its overlay), on the shot holding that scene.
    Returns [] for a script whose template is not in PAINTED_TEMPLATES or with no painting.
    """
    if script.template not in c.PAINTED_TEMPLATES:
        return []
    spans = scene_spans(script, timings)
    end = timings[-1].end
    shots: list[Shot] = []
    for sp, scene in zip(spans, script.scenes, strict=True):
        data = scene.visual.data
        image = images / f"{sp.index + 1}.jpg"
        if "image" not in data or not image.is_file():
            continue
        start = sp.start if shots else 0.0
        if shots and (start - shots[-1].start < c.SHOT_MIN_S or end - start < c.SHOT_MIN_S):
            continue
        shots.append(Shot(image, start, data.get("camera", c.DEFAULT_CAMERA), data.get("motion"),
                          (c.CHAIN_OPEN_ZOOM, c.CHAIN_END_ZOOM)))
    for sp, scene in zip(spans, script.scenes, strict=True):
        overlay = scene.visual.data.get("overlay")
        if not shots or not overlay or overlay["kind"] != "percent":
            continue
        k = max(i for i, shot in enumerate(shots) if shot.start <= sp.start)
        until = sp.end + c.SCENE_TAIL_S if sp is spans[-1] else sp.end
        reveal = Reveal(int(str(overlay["value"]).rstrip("%")) / 100, sp.start + c.OVERLAY_DELAY_S, until)
        shots[k] = replace(shots[k], reveals=(*shots[k].reveals, reveal))
    return shots


def scene_spans(script: Script, timings: list[WordTiming]) -> list[Span]:
    """One span per scene in order, contiguous: each span ends where the next starts.

    Word counts of the hook, each scene and the loop line (split as Script.narration_words splits
    them) map onto `timings`. The hook belongs to scene 0, which starts at 0; scene k > 0 starts at
    its first word's start; the loop line belongs to the last scene, which ends at timings[-1].end.
    Raises ValueError if len(timings) differs from the script's word count.
    """
    counts = [len(script.hook.split()), *(len(sc.narration.split()) for sc in script.scenes),
              len(script.loop_line.split())]
    if sum(counts) != len(timings):
        raise ValueError(f"script has {sum(counts)} words, timings has {len(timings)}")
    starts = [0.0]
    first = counts[0]
    for n in counts[1:-2]:
        first += n
        starts.append(timings[first].start)
    ends = [*starts[1:], timings[-1].end]
    return [Span(k, a, b) for k, (a, b) in enumerate(zip(starts, ends, strict=True))]


def build_scenes_ass(script: Script, timings: list[WordTiming], *, painted: bool) -> str:
    """The complete scenes.ass: ass_kit.header() then events, back to front.

    - Not `painted` (the flat set fallback): the set DEFAULT_SET[script.template] for every scene,
      with the scene's camera (DEFAULT_CAMERA when absent), dimmed under an overlay, fading in over
      SCENE_FADE_S at every scene start but the first.
    - Both: overlays.overlay_events for each scene with an overlay, over its span.
    - A DIAGRAM_TEMPLATES script with a `diagram` key in any scene: diagram_lines instead.
    The last scene's events run to timings[-1].end + SCENE_TAIL_S; compose's -shortest cuts them.
    """
    spans = scene_spans(script, timings)
    if script.template in c.DIAGRAM_TEMPLATES and any("diagram" in sc.visual.data for sc in script.scenes):
        return header() + "\n".join(diagram_lines(script, spans, timings[-1].end + c.SCENE_TAIL_S)) + "\n"
    flat = None if painted else art.load_set(c.DEFAULT_SET[script.template])
    lines: list[str] = []
    for sp, scene in zip(spans, script.scenes, strict=True):
        data = scene.visual.data
        overlay = data.get("overlay")
        end = sp.end + c.SCENE_TAIL_S if sp is spans[-1] else sp.end
        if flat is not None:
            fade = c.SCENE_FADE_S if sp.index else 0.0
            lines += set_events(flat, sp.start, end, data.get("camera", c.DEFAULT_CAMERA),
                                dim=bool(overlay), fade_in=fade)
        if overlay:
            lines += overlays.overlay_events(overlay["kind"], overlay["label"], overlay["value"],
                                             sp.start, end)
    return header() + "\n".join(lines) + "\n"


def diagram_lines(script: Script, spans: list[Span], last: float) -> list[str]:
    """A diagram video's events, back to front: the background from 0 to `last`, each keyed scene's
    diagram from its span's start to the next keyed scene's start (or `last`), so a scene with no key
    holds the diagram before it, then every scene's statement over its own span (the last to `last`).
    No set, no overlays, no images.
    """
    keyed = [(sp, sc.visual.data) for sp, sc in zip(spans, script.scenes, strict=True)
             if "diagram" in sc.visual.data]
    ends = [sp.start for sp, _ in keyed[1:]] + [last]
    lines = diagram.background_events(0.0, last)
    for (sp, data), end in zip(keyed, ends, strict=True):
        lines += diagram.diagram_events(data["diagram"], data["items"], sp.start, end)
    for sp, sc in zip(spans, script.scenes, strict=True):
        lines += diagram.statement_events(sc.on_screen_text, sp.start, last if sp is spans[-1] else sp.end)
    return lines
