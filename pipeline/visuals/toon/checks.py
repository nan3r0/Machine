"""Toon checks: every rule a built toon video must meet, run on `scene.build`'s result and the captions.

The spike's render.py at e2c22e7 (secs, check_events, check_camera, check_cues, check_lines,
check_overlays, check_globe, check_calendars, caption_rects and their helpers, lines 1836 to 2237 and
2489), with every number from constants.py ("Checks" and the layout, effects and scene blocks). Shared
code is imported, never copied: layout's union, body_rect, silhouette, entering and moving, scene's
shown_subjects, text_of and text_rects, effects' frame_spans. Deltas from the spike:
- the build runs no checks (p3g-scene); p3g-wire calls `check` on the build;
- layers are TOON_UNDER_LAYER and TOON_OVER_LAYER keys; there is no trail, so no trail rule;
- a backdrop line is checked against the headline's full-width band, from the top of the frame down
  to the lowest headline text box drawn in over.ass, not only against the text boxes (owner T3); a
  subject is still checked against the headline's text boxes;
- a line meets a box only when their spans overlap by more than half a frame (the spike's strict
  overlap made the previous scene's boxes live in a scene's first frame, see check_lines);
- check_cues pairs `Scene.calendars` with `Scene.dates` (None entries skipped) and reads
  `Scene.beat_times` and `Scene.locate_t`;
- `check_shown` is new (M3 bar 2): every shot with a target, other than wide, shows that target;
- no fill check: `layout.fit` already refuses a scene under TOON_FILL_MIN.

Every failure raises ToonError naming where (the `where` argument, "scene <n>" from `check`), what
failed and the time; the fragments the tests match are given in each docstring. Nothing is skipped
silently. A drawing is a Dialogue whose text holds "\\p1}"; it is a line when it is on a line layer
(under: ground, ice_line, ring; over: part, ring) and its path has no "b" command or it is drawn with a
clear fill ("\\1a&HFF&", effects.outline): filled dots and filled curves are not lines.
"""

import re
from collections.abc import Sequence

import numpy as np
import numpy.typing as npt

from pipeline import constants as c
from pipeline.visuals import diagram
from pipeline.visuals.toon import effects as E
from pipeline.visuals.toon import globe
from pipeline.visuals.toon import layout as L
from pipeline.visuals.toon.effects import Calendar
from pipeline.visuals.toon.layout import Member
from pipeline.visuals.toon.scene import (
    _SHOWN_SCALE,
    Build,
    Scene,
    _centre_box,
    _in_safe_x,
    _is_year,
    _overlaps,
    _pad,
    shown_subjects,
    text_of,
    text_rects,
)
from pipeline.visuals.toon.types import Rect, ToonError

Box = tuple[float, float, Rect, str]  # start s, end s, screen box, name ("caption", "headline", ...)

_BEZIER_STEPS = 8
_UNDER_LINES = {c.TOON_UNDER_LAYER[k] for k in ("ground", "ice_line", "ring")}
_OVER_LINES = {c.TOON_OVER_LAYER[k] for k in ("part", "ring")}


def secs(stamp: str) -> float:
    """An ASS time ("H:MM:SS.cc") in seconds."""
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def _events(ass: str) -> list[str]:
    # Not splitlines(): that also breaks at control characters, which would hide them from check_events.
    return [ln for ln in ass.split("\n") if ln.startswith("Dialogue:")]


def _span(event: str) -> tuple[float, float]:
    _, start, end, _ = event.split(",", 3)
    return secs(start), secs(end)


def _layer(event: str) -> int:
    return int(event.split(",", 1)[0].split()[1])


def _is_drawing(event: str) -> bool:
    return "\\p1}" in event


def _path(event: str) -> str:
    return event.split("\\p1}", 1)[1].split("{")[0]


def _live_at(event: str, t: float) -> bool:
    start, end = _span(event)
    return start <= t < end


def _subpath_boxes(event: str) -> list[Rect]:
    out: list[Rect] = []
    for sub in _path(event).split("m ")[1:]:
        nums = [float(v) for v in re.findall(r"-?[\d.]+", sub)]
        out.append((min(nums[0::2]), min(nums[1::2]), max(nums[0::2]), max(nums[1::2])))
    return out


def caption_rects(ass: str) -> list[tuple[float, float, Rect]]:
    """(start, end, box) of each caption Dialogue: centred on its \\pos, its text's measured width
    (diagram's width table at CAPTION_FONT_SIZE) at most the safe width, one TOON_CAP_LINE x
    CAPTION_FONT_SIZE line high, two when wider than the safe width (libass wraps it). Raises ToonError
    ("no position") for a caption without \\pos."""
    safe = c.SAFE_RIGHT_PX - c.SAFE_LEFT_PX
    out = []
    for event in _events(ass):
        pos = re.search(r"\\pos\(([\d.]+),([\d.]+)\)", event)
        if pos is None:
            raise ToonError(f"caption with no position: {event[:80]}")
        x, y = float(pos[1]), float(pos[2])
        width = diagram._px(text_of(event), c.CAPTION_FONT_SIZE)
        w = min(width, safe)
        h = (1 if width <= safe else 2) * c.CAPTION_FONT_SIZE * c.TOON_CAP_LINE
        out.append((*_span(event), (x - w / 2, y - h / 2, x + w / 2, y + h / 2)))
    return out


def check_events(build: Build) -> None:
    """Every Dialogue of under.ass and over.ass starts and ends inside one scene's [a, b], 1 / FPS
    allowed ("event outside"), and holds no control character ("control character"). In each counter
    scene the numbers of `Scene.counter_events` (its events whose text is not the label), read as
    numbers in time order, never go down ("counter goes down")."""
    slack = 1 / c.FPS
    for event in _events(build.under) + _events(build.over):
        start, end = _span(event)
        if not any(s.a - slack <= start <= end <= s.b + slack for s in build.scenes):
            raise ToonError(f"event outside every scene: {event[:80]}")
        if any(ord(ch) < 0x20 for ch in event):
            raise ToonError(f"control character at {start:.2f}s: {event[:80]!r}")
    for n, scene in enumerate(build.scenes, 1):
        numbers = sorted((e for e in scene.counter_events if text_of(e) != scene.label), key=_span)
        shown = [text_of(e) for e in numbers]
        values = [float(re.sub(r"[^\d.]", "", s) or 0) for s in shown]
        if values != sorted(values):
            raise ToonError(f"scene {n}: counter goes down from {scene.counter_t:.2f}s: {shown}")


def check_camera(scene: Scene, where: str) -> None:
    """No shot lasts over TOON_SHOT_MAX_S ("shot ... s"). A pull_out or follow the beats asked for (not
    auto) has a target that moves (`layout.moving`) within TOON_STILL_LOOKBACK_S from the shot's start
    ("on a still subject"). Between consecutive frames of one shot (no shot starts within one frame
    of the second), when the camera moved (TOON_CAM_ZOOM_WEIGHT x |dz| + |dcx| + |dcy| over
    TOON_CAM_EPS), some member moved in the TOON_STILL_LOOKBACK_S before it, not before `a` ("camera
    moves ... no subject moving")."""
    for sh in scene.shots:
        if sh.t1 - sh.t0 > c.TOON_SHOT_MAX_S + 1e-6:
            raise ToonError(f"{where}: shot {sh.kind} at {sh.t0:.2f}s lasts {sh.t1 - sh.t0:.2f} s")
        if sh.kind in ("pull_out", "follow") and not sh.auto:
            if sh.target is None or not L.moving(sh.target, sh.t0, c.TOON_STILL_LOOKBACK_S):
                raise ToonError(f"{where}: {sh.kind} at {sh.t0:.2f}s on a still subject")
    keys = sorted(scene.cams)
    for k0, k1 in zip(keys, keys[1:], strict=False):
        c0, c1 = scene.cams[k0], scene.cams[k1]
        if k1 != k0 + 1 or any(abs(sh.t0 * c.FPS - k1) < 1.0 for sh in scene.shots):
            continue
        jump = c.TOON_CAM_ZOOM_WEIGHT * abs(c1.z - c0.z) + abs(c1.cx - c0.cx) + abs(c1.cy - c0.cy)
        if jump <= c.TOON_CAM_EPS:
            continue
        t = k1 / c.FPS
        lb = max(scene.a, t - c.TOON_STILL_LOOKBACK_S)
        if not any(L.moving(m, lb, t - lb + 1e-3) for m in scene.members):
            raise ToonError(f"{where}: camera moves at {t:.2f}s with no subject moving")


def check_cues(scene: Scene, where: str) -> None:
    """Every beat gets a shot of its own (not auto, not the globe) starting within 1 / FPS of its cue
    time in `beat_times` ("gets no shot of its own"); each placed calendar's last reveal lands within
    1 / FPS of its date's spoken time ("calendar lands off"); with a locate, the globe lights its place
    (g0 + globe.highlight_at) within 1 / FPS of `locate_t` ("globe lights")."""
    cuts = [sh.t0 for sh in scene.shots if not sh.auto and sh.kind != "globe"]
    for t, beat in zip(scene.beat_times, scene.spec.beats, strict=True):
        if not any(abs(cut - t) <= 1 / c.FPS for cut in cuts):
            raise ToonError(f"{where}: beat {beat.cue!r} at {t:.2f}s gets no shot of its own")
    for (year, _, t), cal in zip(scene.dates, scene.calendars, strict=True):
        if cal is not None and abs(cal.reveals[-1] - t) > 1 / c.FPS:
            raise ToonError(f"{where}: calendar lands off {year}: {cal.reveals[-1]:.2f}s, spoken at {t:.2f}s")
    if scene.locate and scene.locate_t is not None:
        place, (g0, _) = scene.locate
        lit = g0 + globe.highlight_at(place)
        if abs(lit - scene.locate_t) > 1 / c.FPS:
            raise ToonError(f"{where}: globe lights at {lit:.2f}s, cue at {scene.locate_t:.2f}s")


def _appearing(m: Member, t: float) -> bool:
    seg = m.seg_at(t)
    return seg is not None and seg[1] == "appear" and t - seg[0] < c.TOON_APPEAR_S


def _in_view(m: Member, k_i: int, t: float, scene: Scene, k: int) -> bool:
    inst = m.insts[k_i]
    s = L.state(m, k_i, t)
    if s is None or s.scale <= _SHOWN_SCALE or any(lo <= t < hi for lo, hi in inst.off):
        return False
    x0, y0, x1, y1 = L.body_rect(m, inst, s, scene.cams[k])
    return 0 <= (x0 + x1) / 2 <= c.WIDTH and 0 <= (y0 + y1) / 2 <= c.HEIGHT


def check_shown(scene: Scene, where: str) -> None:
    """New (M3 bar 2: no empty frame). In every frame of a shot with a target and a kind other than
    wide (auto shots too), outside the globe, some instance of the target that its shot does not leave
    out shows (`layout.state` not None, scale over 0.01) with its body's centre (`layout.body_rect`
    through the frame's camera) inside the frame ("shows no <member id>"). A frame is free while the
    target is entering (a fall, a rise) or inside the first TOON_APPEAR_S of an appear segment."""
    for sh in scene.shots:
        m = sh.target
        if m is None or sh.kind in ("wide", "globe"):
            continue
        for k, _, _ in E.frame_spans(sh.t0, sh.t1):
            t = k / c.FPS
            if scene.globe_on(t) or L.entering(m, t) or _appearing(m, t):
                continue
            if not any(_in_view(m, i, t, scene, k) for i in range(len(m.insts))):
                raise ToonError(f"{where}: {sh.kind} shot shows no {m.id} at {t:.2f}s")


def _subpaths(path: str) -> list[npt.NDArray[np.float64]]:
    """ASS drawing commands (m, l, b) as point arrays, beziers flattened to _BEZIER_STEPS segments."""
    out: list[list[tuple[float, float]]] = []
    toks, i, cmd = path.split(), 0, ""
    while i < len(toks):
        if toks[i] in ("m", "l", "b"):
            cmd, i = toks[i], i + 1
            if cmd == "m":
                out.append([])
            continue
        n = 6 if cmd == "b" else 2
        v = [float(x) for x in toks[i : i + n]]
        i += n
        if cmd == "b":
            (x0, y0), (x1, y1, x2, y2, x3, y3) = out[-1][-1], v
            for u in np.linspace(1 / _BEZIER_STEPS, 1, _BEZIER_STEPS):
                p, q, r, s = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u**3
                out[-1].append((p * x0 + q * x1 + r * x2 + s * x3, p * y0 + q * y1 + r * y2 + s * y3))
        else:
            out[-1].append((v[0], v[1]))
    return [np.array(p) for p in out if len(p) > 1]


def _crosses(polys: list[npt.NDArray[np.float64]], r: Rect) -> bool:
    """Whether any closed polygon's outline enters `r`. Liang-Barsky on every edge at once: a drawing
    can hold thousands of edges, too many for effects.inside one segment at a time."""
    p0 = np.concatenate(polys)
    d = np.concatenate([np.roll(p, -1, axis=0) for p in polys]) - p0
    tmin, tmax = np.zeros(len(p0)), np.ones(len(p0))
    for p, q in (
        (-d[:, 0], p0[:, 0] - r[0]),
        (d[:, 0], r[2] - p0[:, 0]),
        (-d[:, 1], p0[:, 1] - r[1]),
        (d[:, 1], r[3] - p0[:, 1]),
    ):
        with np.errstate(divide="ignore", invalid="ignore"):
            u = q / p
        tmin = np.where(p < 0, np.maximum(tmin, u), tmin)
        tmax = np.where(p > 0, np.minimum(tmax, u), tmax)
        tmax = np.where((p == 0) & (q < 0), -1.0, tmax)
    return bool((tmin <= tmax).any())


def _line_events(build: Build) -> list[str]:
    out = []
    for doc, layers in ((build.under, _UNDER_LINES), (build.over, _OVER_LINES)):
        out += [
            e for e in _events(doc)
            if _is_drawing(e) and _layer(e) in layers
            and ("b" not in _path(e).split() or "\\1a&HFF&" in e)
        ]
    return out


def check_lines(build: Build, boxes: list[Box], where: str) -> None:
    """No line drawing (see the module docstring) crosses a box of `boxes` live at the same time (their
    spans overlap by more than half a frame: ASS times are centiseconds and scene windows are floats, so
    a line from a scene's first frame must not meet the previous scene's boxes), each box shrunk
    TOON_LINE_ALLOW px a side (every edge of every subpath, beziers flattened to 8 steps)
    ("line crosses <name>"). Over water, in every frame outside the globe, the waterline (TOON_WATER_Y
    through the frame's camera) is not inside a live box shrunk the same way ("waterline crosses")."""
    shrunk = [(a, b, _pad(r, -c.TOON_LINE_ALLOW), name) for a, b, r, name in boxes]
    for event in _line_events(build):
        s, t = _span(event)
        live = [(r, name) for a, b, r, name in shrunk if min(t, b) - max(s, a) > 0.5 / c.FPS]
        polys = _subpaths(_path(event)) if live else []
        hit = next(((r, name) for r, name in live if polys and _crosses(polys, r)), None)
        if hit:
            raise ToonError(f"{where}: a line crosses {hit[1]} {hit[0]} at {s:.2f}s: {event[:60]}")
    for scene in (sc for sc in build.scenes if sc.water):
        for k, cam in scene.cams.items():
            t = k / c.FPS
            if scene.globe_on(t):
                continue
            y = cam(0, c.TOON_WATER_Y)[1]
            name = next((n for a, b, r, n in shrunk if a <= t < b and r[1] < y < r[3]), None)
            if name:
                raise ToonError(f"{where}: the waterline crosses {name} at {t:.2f}s")


def _globe_box(live: list[str], t: float, where: str) -> Rect:
    layers = c.TOON_OVER_LAYER
    drawn = [r for e in live if _layer(e) == layers["globe"] for r in _subpath_boxes(e)]
    if not drawn:
        raise ToonError(f"{where}: the globe has no drawing at {t:.2f}s")
    box = L.union(drawn)
    for event in (e for e in live if _layer(e) == layers["globe_mask"]):
        window = _pad(L.union(_subpath_boxes(event)[1:]), c.TOON_LINE_PX)
        box = max(box[0], window[0]), max(box[1], window[1]), min(box[2], window[2]), min(box[3], window[3])
    return box


def check_globe(scene: Scene, over: list[str], boxes: list[Box], where: str) -> None:
    """In every frame of the locate span, the globe's box (its globe layer drawings live then, trimmed to
    the mask's window padded TOON_LINE_PX; the mask's first subpath covers the frame) meets no box of
    `boxes` live then ("the globe ... meets")."""
    if scene.locate is None:
        raise ToonError(f"{where}: no locate to check the globe against")
    g0, g1 = scene.locate[1]
    layers = {c.TOON_OVER_LAYER["globe"], c.TOON_OVER_LAYER["globe_mask"]}
    mine = [e for e in over if _is_drawing(e) and _layer(e) in layers]
    for k, _, _ in E.frame_spans(g0, g1):
        t = k / c.FPS
        box = _globe_box([e for e in mine if _live_at(e, t)], t, where)
        hit = next(((r, name) for a, b, r, name in boxes if a <= t < b and _overlaps(box, r)), None)
        if hit:
            raise ToonError(f"{where}: the globe {box} meets {hit[1]} {hit[0]} at {t:.2f}s")


def _holds(outer: Rect, r: Rect) -> bool:
    return outer[0] <= r[0] and outer[1] <= r[1] and r[2] <= outer[2] and r[3] <= outer[3]


def _calendar_texts(cal: Calendar, events: list[str], t: float, where: str) -> list[str]:
    """The texts `cal` shows at `t`: those no page on a higher layer meets. A text half covered fails."""
    live = [e for e in events if _live_at(e, t)]
    pages = [(_layer(e), L.union(_subpath_boxes(e))) for e in live if _is_drawing(e)]
    shown = []
    for event in (e for e in live if not _is_drawing(e)):
        r = _pad(text_rects(event)[0], -c.TOON_LINE_ALLOW)
        above = [p for up, p in pages if up > _layer(event) and _overlaps(p, r)]
        if not all(_holds(p, r) for p in above):
            raise ToonError(f"calendar {cal.year} half covers {text_of(event)} at {t:.2f}s ({where})")
        if not above:
            shown.append(text_of(event))
    return shown


def _check_calendar_frame(scene: Scene, cal: Calendar, events: list[str], k: int, where: str) -> None:
    t = k / c.FPS
    texts = _calendar_texts(cal, events, t, where)
    years = [x for x in texts if _is_year(x)]
    months = [x for x in texts if x.lower() in c.TOON_MONTHS]
    if len(years) != 1 or len(months) != bool(cal.month) or len(texts) != len(years + months):
        raise ToonError(f"calendar {cal.year} shows {texts} at {t:.2f}s ({where})")
    if scene.globe_on(t):
        raise ToonError(f"calendar {cal.year} over the globe at {t:.2f}s ({where})")
    for m, inst, s in shown_subjects(scene, t):
        if any(_overlaps(p, cal.rect) for p in L.silhouette(m, inst, s, scene.cams[k])):
            raise ToonError(f"calendar {cal.year} on {m.id} at {t:.2f}s ({where})")
    if any(_overlaps(box, cal.rect) for box in scene.cuts_at(t)):
        raise ToonError(f"calendar {cal.year} on a line gap at {t:.2f}s ({where})")


def check_calendars(scene: Scene, over: list[str], where: str) -> None:
    """For each placed calendar, in every frame it shows (frame_spans of its start and end), read from
    its drawn layers (cal to cal_rings): a text half covered by a page on a higher layer fails ("half
    covers"); the uncovered texts are exactly one year and, with a month, one month ("calendar <year>
    shows"); the globe is off ("over the globe"); no shown subject's silhouette meets it ("on
    <member id>"); and no box of `scene.cuts_at` meets it ("on a line gap"). Every message starts
    "calendar <year>"."""
    low, high = c.TOON_OVER_LAYER["cal"], c.TOON_OVER_LAYER["cal_rings"]
    drawn = [e for e in over if low <= _layer(e) <= high]
    for cal in (x for x in scene.calendars if x is not None):
        for k, _, _ in E.frame_spans(cal.start, cal.end):
            _check_calendar_frame(scene, cal, drawn, k, where)


def _text_boxes(events: Sequence[str], name: str | None = None) -> list[Box]:
    """A box per text rect of `events` over each event's span, named `name` or by its shown text."""
    return [(*_span(e), r, name or text_of(e)) for e in events for r in text_rects(e)]


def _headline_boxes(scene: Scene, texts: list[str]) -> list[Box]:
    lines = {text_of(e) for e in scene.headline}
    return [
        (scene.a, scene.b, r, "headline")
        for e in texts
        if text_of(e) in lines and abs(_span(e)[0] - scene.a) <= 1 / c.FPS
        for r in text_rects(e)
    ]


def _counter_events(scene: Scene, texts: list[str], where: str) -> tuple[list[str], list[str]]:
    """(label events, number events) of a counter scene as drawn in over.ass."""
    mine = [e for e in texts if scene.a <= _span(e)[0] < scene.b]
    # The headline can hold the label's words, from the scene's start.
    labels = [
        e for e in mine
        if scene.label and text_of(e) == scene.label and _span(e)[0] >= scene.counter_t - 1 / c.FPS
    ]
    own = {e for e in scene.counter_events if text_of(e) != scene.label}
    numbers = [e for e in mine if e in own]
    for _, _, n, text in _text_boxes(numbers):
        hit = next((r for _, _, r, _ in _text_boxes(labels) if _overlaps(n, r)), None)
        if hit:
            raise ToonError(f"{where}: number {text} {n} meets its label {hit} from {scene.counter_t:.2f}s")
    return labels, numbers


def _caption_hides(m: Member, parts: list[Rect], r: Rect, wide: bool, t: float) -> bool:
    seg = m.seg_at(t)
    if wide and (m.slides or (seg is not None and seg[1] != "still")):
        return any(_overlaps(p, r) for p in parts)
    return _overlaps(_centre_box(parts[0]), r)


def _check_subjects(scene: Scene, boxes: list[Box], where: str) -> None:
    for k, cam in scene.cams.items():
        t = k / c.FPS
        if scene.globe_on(t):
            continue
        live = [(r, name) for a, b, r, name in boxes if a <= t < b]
        wide = scene.shot_at(k).kind == "wide"
        for m, inst, s in shown_subjects(scene, t):
            parts = L.silhouette(m, inst, s, cam)
            out = next((p for p in parts if not _in_safe_x(p)), None)
            if out:
                raise ToonError(f"{where}: {m.id} {out} leaves the safe frame at {t:.2f}s")
            for r, name in live:
                if name == "caption":
                    if _caption_hides(m, parts, r, wide, t):
                        raise ToonError(f"{where}: caption {r} covers {m.id} at {t:.2f}s")
                elif any(_overlaps(p, r) for p in parts):
                    raise ToonError(f"{where}: {name} {r}: {m.id} hides behind it at {t:.2f}s")


def _band(heads: list[Box]) -> list[Box]:
    if not heads:
        return []
    a, b, _, name = heads[0]
    return [(a, b, (0.0, 0.0, float(c.WIDTH), max(h[2][3] for h in heads)), name)]


def check_overlays(build: Build, captions: str) -> None:
    """The text over the art never hides a subject, and nothing cuts the art inside the frame:
    - no drawing holds "\\clip(" ("a clip cuts");
    - every caption box ends at or over SAFE_BOTTOM_PX ("below the safe zone");
    - in every frame outside the globe, each shown subject's silhouette stays in TOON_X_RANGE (1 px
      allowed) or wholly over or under the frame ("leaves the safe frame"); a live caption covers no
      shown subject's centre box (the middle half each way) or, in a wide shot, no part of the
      silhouette of a subject that can move during its beat (a motion other than still at `t`, or a
      slider) ("caption ... covers <member id>"); no other live box meets any silhouette ("<name> ...
      hides behind");
    - the boxes, with their names: captions ("caption"); THEORY (its drawn events, "THEORY"); each
      scene's headline (over.ass text events whose text is one of `Scene.headline`'s, starting within
      1 / FPS of `a`, live over [a, b), "headline"); in a counter scene the label (text `Scene.label`,
      from `counter_t` - 1 / FPS) and the numbers (the scene's other count-up events), each named by
      its shown text for the subject rule ("TRAVELED AS FAR AS ... hides behind") and "label" or
      "number" for check_lines; a number never meets the label ("number ... meets its label");
    - then check_globe for a scene with a locate, check_calendars for every scene, and check_lines
      with the captions, THEORY, the label and numbers, and each headline as its full-width band
      (top of the frame to its lowest box, live over [a, b))."""
    drawn = _events(build.under) + _events(build.over)
    clipped = next((e for e in drawn if "\\clip(" in e), None)
    if clipped:
        raise ToonError(f"a clip cuts the art inside the frame at {_span(clipped)[0]:.2f}s: {clipped[:80]}")
    caps: list[Box] = [(a, b, r, "caption") for a, b, r in caption_rects(captions)]
    for start, _, r, _ in caps:
        if r[3] > c.SAFE_BOTTOM_PX:
            raise ToonError(f"caption below the safe zone at {start:.2f}s: {r}")
    over = _events(build.over)
    texts = [e for e in over if not _is_drawing(e)]
    tags = _text_boxes([e for e in texts if text_of(e) == "THEORY"], "THEORY")
    line_boxes = caps + tags
    for n, scene in enumerate(build.scenes, 1):
        where = f"scene {n}"
        heads = _headline_boxes(scene, texts)
        boxes = [x for x in caps + tags if x[0] < scene.b and scene.a < x[1]] + heads
        line_boxes += _band(heads)
        if scene.counter:
            labels, numbers = _counter_events(scene, texts, where)
            boxes += _text_boxes(labels + numbers)
            line_boxes += _text_boxes(labels, "label") + _text_boxes(numbers, "number")
        _check_subjects(scene, boxes, where)
        if scene.locate:
            check_globe(scene, over, boxes, where)
    for n, scene in enumerate(build.scenes, 1):
        check_calendars(scene, over, f"scene {n}")
    check_lines(build, line_boxes, "overlays")


def check(build: Build, captions: str) -> None:
    """Every check: check_events, then per scene ("scene <n>", from 1) check_camera, check_cues and
    check_shown, then check_overlays."""
    check_events(build)
    for n, scene in enumerate(build.scenes, 1):
        where = f"scene {n}"
        check_camera(scene, where)
        check_cues(scene, where)
        check_shown(scene, where)
    check_overlays(build, captions)
