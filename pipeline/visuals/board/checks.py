"""The owner's rules as checks on the built scene (Phase 3i, task p3i-checks; docs/DESIGN.md and
.harness/handoffs/p3i-plan.md, "Owner rules as checks"). They read marks, boxes, letterings and camera keys,
never pixels, and run before the first frame is drawn. Contract: signatures and docstrings are the
Architect's.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board import camera
from pipeline.visuals.board.types import (
    Box,
    Drawn,
    Lettering,
    Mark,
    Points,
    Scene,
    Thing,
    View,
    judged_at,
    screen,
    seen,
)

RULES = ("camera", "paper", "stays", "stray", "date", "count", "figure", "name", "reveal", "empty", "set",
         "place", "stack")
"""Each problem's rule, the second part of its text. A thing's done frame is the first frame (a
multiple of 1 / FPS) more than 1 ms after cue + draw(cue + BOARD_REVEAL_S).done, so float error never
catches a drawing on its last stroke (ink.draw_object swaps its ink outlines for one fill at share 1);
its box and focus are that frame's Drawn's.
- camera: from frame to frame (1 / FPS) the view's centre moves at most BOARD_STEP_MAX of seen(view)'s
  width and the zoom changes by at most a factor BOARD_ZOOM_STEP_MAX (the frames of `problems`, the
  last step from the last frame to scene.duration); the view at scene.duration, where the loop starts
  again, is the first frame's.
- paper: every frame's screen(view) lies inside the union of the scenery things' boxes.
- stays: from its done frame on, a date's, count's or object's mark count and each mark's points never
  shrink while any of its box is inside screen(view) (a globe turns, a figure blinks and scenery moves,
  so they are not held to it).
- stray: every mark lies inside the station of its thing (scenery: its set's box).
- date: every Lettering of a date lies inside its frame (the page).
- count: from its done frame a count has exactly `count` x `cell` marks, or, when `cell` is 0, one
  Lettering whose text with its commas dropped is `count` written in digits ("1,200" for 1200); at its
  done frame the box of every copy (the points of marks[i x cell : (i + 1) x cell]) or of the lettering
  lies inside seen(view).
- figure: in every whole second from a figure's cue to its beat's end, some joint (Thing.pose) is, at
  some frame of that second, at least BOARD_MOVE_SHARE of its Thing.height from where it was at the
  second's start (as tests/visuals/board/test_figure.py measures it, so a motion that comes back within
  the second still counts).
- name: Letterings whose text is a CHANNEL_PRINT word stand on scenery things only, at most
  BOARD_NAME_MAX_SURFACES of them, each with all three words in order; each surface is inside seen(view)
  for at least BOARD_NAME_HOLD_S in one run, its letters at least BOARD_NAME_MIN_PX high on screen (size x
  zoom), and no point of a later thing's mark lies inside its letterings' boxes, nor does a later fill
  cover any of their centres (even-odd).
- reveal: every thing but scenery has its focus when set, else its box, inside seen(view) at its done
  frame; types.judged_at(scene, beat) lies inside the beat, and at that time every thing of
  Scene.shows[beat] (focus when set, else box) is inside seen(view).
- empty (p3i-look-contracts): no run of frames longer than BOARD_EMPTY_MAX_S in which no thing but
  scenery, with the frame's time at or after its cue, has a box that meets seen(view). The run is
  reported on the beat of its first frame, with its length in seconds.
- set: at types.judged_at(scene, beat) of every plan beat, screen(view) lies inside the box of one
  scenery thing, so a resting view never shows two sets or a set's hard edge (only a glide may).
- place: for every place thing, some frame from its done frame up to (not including) the first frame at
  or after the first cue later than its own of any other non-scenery thing (else up to the last frame;
  no such frame when that cue comes before the done frame) has its focus inside
  seen(view) with the focus's larger side times the view's zoom at least BOARD_PLACE_MIN_PX.
- stack (p3i-look-land: antikythera's shipwreck stood on the 60 BC calendar): at types.judged_at(scene,
  beat) of every plan beat, no object of the beat whose box overlaps in x the box of a date, count or
  place of the same beat has its box's centre higher (a smaller y) than that box's centre."""


EPS = 1e-6
COVER_STRIDE = 6  # frames between looks at what could cover the name; a drawing does not blink in 0.2 s
STRAY_STRIDE = 3

Found = list[tuple[str, str]]
"""(rule, what was measured) of one thing."""


@dataclass(frozen=True)
class _Run:
    scene: Scene
    times: list[float]
    views: list[View]

    def beat_at(self, k: int) -> int:
        for i, (start, end) in enumerate(self.scene.beats):
            if start <= self.times[k] < end:
                return i
        return len(self.scene.beats) - 1

    def done_frame(self, thing: Thing) -> int:
        done = thing.cue + thing.draw(thing.cue + c.BOARD_REVEAL_S).done
        return min(math.floor((done + 0.001) * c.FPS) + 1, len(self.times) - 1)


def _points(marks: tuple[Mark, ...]) -> Points:
    paths = [p for m in marks for p in m.paths if len(p)]
    return np.concatenate(paths) if paths else np.empty((0, 2))


def _bounds(points: Points) -> Box:
    return (float(points[:, 0].min()), float(points[:, 1].min()),
            float(points[:, 0].max()), float(points[:, 1].max()))


def _rounded(box: Box) -> tuple[int, ...]:
    return tuple(round(v) for v in box)


def _inside(a: Box, b: Box) -> bool:
    return a[0] >= b[0] - EPS and a[1] >= b[1] - EPS and a[2] <= b[2] + EPS and a[3] <= b[3] + EPS


def _meets(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _bare(box: Box, sets: list[Box]) -> bool:
    """True when some part of `box` lies under none of `sets` (tested on the cells their edges cut)."""
    xs = sorted({box[0], box[2], *[v for s in sets for v in (s[0], s[2]) if box[0] < v < box[2]]})
    ys = sorted({box[1], box[3], *[v for s in sets for v in (s[1], s[3]) if box[1] < v < box[3]]})
    for x0, x1 in zip(xs, xs[1:], strict=False):
        for y0, y1 in zip(ys, ys[1:], strict=False):
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            if not any(s[0] - EPS <= x <= s[2] + EPS and s[1] - EPS <= y <= s[3] + EPS for s in sets):
                return True
    return False


def _odd(paths: tuple[Points, ...], x: float, y: float) -> bool:
    """Even-odd: is (x, y) inside the rings `paths` filled together."""
    hits = 0
    for ring in paths:
        x0, y0 = ring.T
        x1, y1 = np.roll(ring, -1, axis=0).T
        crosses = (y0 > y) != (y1 > y)
        at = x0 + (y - y0) * (x1 - x0) / np.where(crosses, y1 - y0, 1.0)
        hits += int(np.count_nonzero(crosses & (x < at)))
    return hits % 2 == 1


def _first(run: _Run, text: Callable[[View, View], str]) -> list[str]:
    """The first frame step for which `text(from, to)` gives a message, as a camera problem."""
    for k in range(len(run.times) - 1):
        said = text(run.views[k], run.views[k + 1])
        if said:
            return [f"beat {run.beat_at(k)}: camera: {said} at {run.times[k]:.2f} s"]
    return []


def _step_text(a: View, b: View) -> str:
    width = seen(a)[2] - seen(a)[0]
    moved = math.hypot(b.x - a.x, b.y - a.y)
    if moved > c.BOARD_STEP_MAX * width + EPS:
        return f"the view moved {moved:.0f} px, over {c.BOARD_STEP_MAX} of {width:.0f} px"
    return ""


def _zoom_text(a: View, b: View) -> str:
    factor = max(b.zoom / a.zoom, a.zoom / b.zoom)
    if factor > c.BOARD_ZOOM_STEP_MAX + EPS:
        return f"the zoom changed by {factor:.3f}, over {c.BOARD_ZOOM_STEP_MAX}"
    return ""


def _camera(run: _Run) -> list[str]:
    first, last = run.views[0], run.views[-1]
    same = all(math.isclose(a, b, abs_tol=EPS)
               for a, b in ((first.x, last.x), (first.y, last.y), (first.zoom, last.zoom)))
    loop = [] if same else ["video: camera: the view at the end is not the first view, so the loop jumps"]
    return [*_first(run, _step_text), *_first(run, _zoom_text), *loop]


def _paper(run: _Run, sets: list[Box]) -> list[str]:
    for k, view in enumerate(run.views):
        if _bare(screen(view), sets):
            return [f"beat {run.beat_at(k)}: paper: bare paper in the frame at {run.times[k]:.2f} s"]
    return []


def _stray(thing: Thing, drawn: Drawn) -> str:
    points = _points(drawn.marks)
    if len(points) and not _inside(_bounds(points), thing.station):
        return f"a mark lies outside its station, box {_rounded(_bounds(points))}"
    return ""


def _stays(prev: Drawn, now: Drawn, prev_view: View, view: View) -> str:
    if not (_meets(prev.box, screen(prev_view)) and _meets(now.box, screen(view))):
        return ""
    fewer = len(now.marks) < len(prev.marks)
    thinner = any(sum(len(p) for p in a.paths) < sum(len(p) for p in b.paths)
                  for a, b in zip(now.marks, prev.marks, strict=False))
    return "a finished drawing lost marks while in view" if fewer or thinner else ""


def _count_text(thing: Thing, drawn: Drawn) -> str:
    if thing.cell:
        if len(drawn.marks) == thing.count * thing.cell:
            return ""
        return f"{len(drawn.marks) / thing.cell:g} copies drawn, {thing.count} stated"
    texts = [lt.text for lt in drawn.letterings]
    if len(texts) == 1 and texts[0].replace(",", "") == str(thing.count):
        return ""
    return f"lettered {texts}, {thing.count} stated"


def _done_frame(thing: Thing, drawn: Drawn, view: View) -> Found:
    """What the frame a thing is done in must show: it is in view, a date stays on its page, every copy of
    a count is in view."""
    found: Found = []
    shown = seen(view)
    if not _inside(drawn.focus or drawn.box, shown):
        found.append(("reveal", f"it is not in the picture when it is done, box {_rounded(drawn.box)}"))
    if thing.kind == "date":
        found += [("date", f"{lt.text!r} leaves its page") for lt in drawn.letterings
                  if not _inside(lt.box, lt.frame)]
    if thing.kind == "count" and thing.cell and len(drawn.marks) == thing.count * thing.cell:
        for i in range(thing.count):
            points = _points(drawn.marks[i * thing.cell:(i + 1) * thing.cell])
            if len(points) and not _inside(_bounds(points), shown):
                found.append(("count", f"copy {i} of {thing.count} is cut off by the picture's edge"))
                break
    return found


def _covers(marks: tuple[Mark, ...], lettering: tuple[Lettering, ...]) -> bool:
    points = _points(marks)
    for lt in lettering:
        x0, y0, x1, y1 = lt.box
        if len(points) and ((points[:, 0] > x0) & (points[:, 0] < x1) & (points[:, 1] > y0)
                            & (points[:, 1] < y1)).any():
            return True
        centre = ((x0 + x1) / 2, (y0 + y1) / 2)
        if any(m.kind == "fill" and _odd(m.paths, *centre) for m in marks):
            return True
    return False


def _stands_still(thing: Thing, end: float) -> str:
    """The first whole second of the figure's beat in which no joint moves far enough, else ""."""
    if thing.pose is None:
        return "it has no pose"
    second = thing.cue
    while second + 1 <= end + EPS:
        start = thing.pose(second)
        moved = max(math.dist(start[j], thing.pose(second + f / c.FPS)[j])
                    for f in range(1, c.FPS + 1) for j in start)
        if moved < c.BOARD_MOVE_SHARE * thing.height:
            return f"no joint moves {c.BOARD_MOVE_SHARE} of its height in the second from {second:.2f} s"
        second += 1
    return ""


def _thing_problems(run: _Run, i: int, thing: Thing, finals: dict[int, Drawn],
                    surfaces: list[tuple[int, tuple[Lettering, ...]]]) -> list[str]:
    """One pass over the frames of one thing (a set only at the end, drawn whole by then), so no frame's
    marks are kept."""
    found: dict[str, str] = {}

    def bad(rule: str, text: str) -> None:
        found.setdefault(rule, f"beat {thing.beat}: {rule}: {text}")

    scenery = thing.kind == "scenery"
    done = len(run.times) - 1 if scenery else run.done_frame(thing)
    prev: Drawn | None = None
    for k in [done] if scenery else range(len(run.times)):
        drawn = finals[i] if scenery else thing.draw(run.times[k])
        if scenery or k % STRAY_STRIDE == 0:
            if text := _stray(thing, drawn):
                bad("stray", text)
        if not scenery and any(lt.text in c.CHANNEL_PRINT for lt in drawn.letterings):
            bad("name", f"the channel name is lettered on a {thing.kind}")
        if (scenery or k % COVER_STRIDE == 0) and any(s < i and _covers(drawn.marks, lets)
                                                      for s, lets in surfaces):
            bad("name", "a later drawing covers the channel name")
        if not scenery and k >= done:
            if k == done:
                for rule, text in _done_frame(thing, drawn, run.views[k]):
                    bad(rule, text)
            if thing.kind == "count" and (text := _count_text(thing, drawn)):
                bad("count", text)
            if prev and thing.kind in ("date", "count", "object") and (
                    text := _stays(prev, drawn, run.views[k - 1], run.views[k])):
                bad("stays", text)
            prev = drawn
    if thing.kind == "figure" and (text := _stands_still(thing, run.scene.beats[thing.beat][1])):
        bad("figure", text)
    return list(found.values())


def _critic_frames(run: _Run) -> list[str]:
    out: list[str] = []
    scene = run.scene
    for beat, shown in enumerate(scene.shows):
        at = judged_at(scene, beat)
        if not scene.beats[beat][0] <= at < scene.beats[beat][1]:
            out.append(f"beat {beat}: reveal: the critic's frame at {at:.2f} s is outside the beat")
            continue
        view = camera.view_at(scene.keys, at)
        for i in shown:
            drawn = scene.things[i].draw(at)
            if not _inside(drawn.focus or drawn.box, seen(view)):
                out.append(f"beat {beat}: reveal: thing {i} ({scene.things[i].kind}) is not in the critic's "
                           f"frame at {at:.2f} s")
    return out


def _held(run: _Run, lets: tuple[Lettering, ...]) -> float:
    """Seconds of the longest run of frames in which every word is whole and big enough on screen."""
    best = streak = 0
    for view in run.views:
        ok = all(_inside(lt.box, seen(view)) and lt.size * view.zoom >= c.BOARD_NAME_MIN_PX for lt in lets)
        streak = streak + 1 if ok else 0
        best = max(best, streak)
    return max(best - 1, 0) / c.FPS


def _name(run: _Run, finals: dict[int, Drawn]) -> tuple[list[str], list[tuple[int, tuple[Lettering, ...]]]]:
    """The surfaces the channel name stands on, and what is wrong with them."""
    out: list[str] = []
    surfaces: list[tuple[int, tuple[Lettering, ...]]] = []
    for i, drawn in finals.items():
        lets = tuple(lt for lt in drawn.letterings if lt.text in c.CHANNEL_PRINT)
        if not lets:
            continue
        beat = run.scene.things[i].beat
        if tuple(lt.text for lt in lets) != c.CHANNEL_PRINT:
            out.append(f"beat {beat}: name: the words are {[lt.text for lt in lets]}, "
                       f"not {list(c.CHANNEL_PRINT)}")
            continue
        surfaces.append((i, lets))
        held = _held(run, lets)
        if held < c.BOARD_NAME_HOLD_S - EPS:
            out.append(f"beat {beat}: name: whole and {c.BOARD_NAME_MIN_PX} px high for {held:.2f} s, "
                       f"under {c.BOARD_NAME_HOLD_S} s")
    if len(surfaces) > c.BOARD_NAME_MAX_SURFACES:
        out.append(f"video: name: on {len(surfaces)} surfaces, at most {c.BOARD_NAME_MAX_SURFACES}")
    return out, surfaces


def _shows_a_thing(run: _Run, k: int) -> bool:
    """Is some started thing but scenery in frame k? Things whose station is far from the view are skipped
    before they are drawn."""
    t, shown = run.times[k], seen(run.views[k])
    return any(th.kind != "scenery" and th.cue <= t + EPS and _meets(th.station, shown)
               and _meets(th.draw(t).box, shown) for th in run.scene.things)


def _empty(run: _Run) -> list[str]:
    out: list[str] = []
    start = 0
    for k in range(len(run.times) + 1):
        if k < len(run.times) and not _shows_a_thing(run, k):
            continue
        seconds = (k - start) / c.FPS
        if seconds > c.BOARD_EMPTY_MAX_S + EPS:
            out.append(f"beat {run.beat_at(start)}: empty: nothing but the set in view for {seconds:.2f} s "
                       f"from {run.times[start]:.2f} s, over {c.BOARD_EMPTY_MAX_S} s")
        start = k + 1
    return out


def _sets(run: _Run, boxes: list[Box]) -> list[str]:
    out: list[str] = []
    for beat in range(len(run.scene.shows)):  # the beats of the plan; a closing beat has no critic frame
        at = judged_at(run.scene, beat)
        if not any(_inside(screen(camera.view_at(run.scene.keys, at)), box) for box in boxes):
            out.append(f"beat {beat}: set: the resting view at {at:.2f} s is not inside one set")
    return out


def _place_size(drawn: Drawn, view: View) -> float:
    """The focus's larger side on screen, 0 when it is not wholly in view."""
    x0, y0, x1, y1 = drawn.focus or drawn.box
    return max(x1 - x0, y1 - y0) * view.zoom if _inside((x0, y0, x1, y1), seen(view)) else 0.0


def _places(run: _Run) -> list[str]:
    out: list[str] = []
    for thing in run.scene.things:
        if thing.kind != "place":
            continue
        later = [o.cue for o in run.scene.things if o.kind != "scenery" and o.cue > thing.cue]
        stop = next((k for k, t in enumerate(run.times) if later and t >= min(later) - EPS), len(run.times))
        best = max((_place_size(thing.draw(run.times[k]), run.views[k])
                    for k in range(run.done_frame(thing), stop)), default=0.0)
        if best < c.BOARD_PLACE_MIN_PX:
            out.append(f"beat {thing.beat}: place: its named part is {best:.0f} px across at most before "
                       f"the next thing is cued, under {c.BOARD_PLACE_MIN_PX} px")
    return out


def _stacks(run: _Run) -> list[str]:
    out: list[str] = []
    scene = run.scene
    for beat in range(len(scene.shows)):
        at = judged_at(scene, beat)
        objects = [t.draw(at).box for t in scene.things if t.beat == beat and t.kind == "object"]
        labelled = [t.draw(at).box for t in scene.things
                    if t.beat == beat and t.kind in ("date", "count", "place")]
        for a in objects:
            for b in labelled:
                if a[0] < b[2] and b[0] < a[2] and a[1] + a[3] < b[1] + b[3]:
                    out.append(f"beat {beat}: stack: an object (box {_rounded(a)}) stands above a date, "
                               f"count or place (box {_rounded(b)}) at {at:.2f} s")
    return out


def problems(scene: Scene) -> list[str]:
    """Every broken rule of `scene`, as "beat <i>: <rule>: <what was measured>" (the beat the thing or the
    frame belongs to; a rule about the whole video says "video" for the beat), [] when it keeps them all.
    Samples the camera at every frame (k / FPS) from 0 up to scene.duration, then at scene.duration.
    Never raises for a broken rule; the renderer refuses to draw a scene with problems."""
    times = [k / c.FPS for k in range(math.floor(scene.duration * c.FPS) + 1)]
    if times[-1] < scene.duration:
        times.append(scene.duration)
    run = _Run(scene, times, [camera.view_at(scene.keys, t) for t in times])
    finals = {i: t.draw(scene.duration) for i, t in enumerate(scene.things) if t.kind == "scenery"}
    name_problems, surfaces = _name(run, finals)
    sets = [d.box for d in finals.values()]
    out = [*_camera(run), *_paper(run, sets), *name_problems]
    for i, thing in enumerate(scene.things):
        out += _thing_problems(run, i, thing, finals, surfaces)
    return [*out, *_critic_frames(run), *_empty(run), *_sets(run, sets), *_places(run),
            *_stacks(run)]
