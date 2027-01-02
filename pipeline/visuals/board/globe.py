"""The globe (Phase 3i, task p3i-globe; port of `globe` of spike/toon/b9/sample.py on branch
spike/b9-sample) on the places of toon/globe.py: states, countries and seas, world.json names only. It
may import `find`, `project`, `ocean_cap` and the private ring loaders `_rings`, `_land` and `_front` of
toon/globe.py, which stays for this. Contract: signatures and docstrings are the Architect's.
"""

import math
from functools import cache
from typing import NamedTuple

import numpy as np

from pipeline import constants as c
from pipeline.visuals.board import ink
from pipeline.visuals.board.types import Box, Drawn, Mark, Points, done_at, reveal
from pipeline.visuals.toon.globe import Place, _front, _land, _rings, find, project
from pipeline.visuals.toon.types import Pt, ease

# Drawing data (paths_allowed excludes constants.py, as for figure.py and props.py): the pen spends the first
# RIM_SHARE of the reveal on the outline, the globe turns over the rest. Coasts and fills are thinned to a
# point about every r / COAST_DIV px, the place's own rings every r / PLACE_DIV px, so any radius fits the
# budget.
RIM_SHARE, RIM_PTS, RIM_PEN, COAST_PEN = 0.3, 96, 9.0, 2.4
COAST_DIV, PLACE_DIV = 110.0, 330.0
TURN_END = 1 - c.BOARD_PLACE_ZOOM_S / c.BOARD_REVEAL_S  # the share where the turn ends and the zoom starts

_Ring = tuple[Points, list[Points]]
"""A projected ring thinned for its fill, and the coast lines of its part on the front of the globe."""


class _Zoom(NamedTuple):
    """The map scaled by `k` about the disc's centre, then moved by `shift`, and clipped to `rim`."""

    k: float
    shift: np.ndarray
    rim: Points


@cache
def _place(name: str) -> Place:
    return find(name)


def _share(t: float, length: float) -> float:
    """How much of the pen's work is done at `t`: 0 to 1, and 1 as soon as the reveal is over."""
    share = reveal(t, length) / c.BOARD_REVEAL_S
    return 1.0 if share > 1 - 1e-9 else max(share, 0.0)


def _thin(xy: Points, step: float) -> Points:
    """The ring with a point about every `step` px along it; a ring that would be left under 3 points stays
    whole."""
    keep = [0]
    last = xy[0]
    for i in range(1, len(xy)):
        if math.dist(xy[i], last) >= step:
            keep.append(i)
            last = xy[i]
    return xy[keep] if len(keep) >= 3 else xy


def _coasts(xy: Points, thin: Points, front: np.ndarray, step: float) -> list[Points]:
    """The coast of a projected ring (`thin` is its thinned fill): closed when the whole ring is on the
    front, else one open line for each run of front points, so no line follows the limb or crosses open
    water."""
    if front.all():
        return [np.vstack([thin, thin[:1]])]
    start = int(np.argmin(front))  # a point behind the limb, so no run wraps round the end
    xy, front = np.roll(xy, -start, axis=0), np.roll(front, -start)
    edges = np.diff(np.r_[False, front, False].astype(int))
    runs = zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True)
    return [_thin(xy[a:b], step) for a, b in runs if b - a >= 2]


def _clip_fill(ring: Points, rim: Points) -> Points | None:
    """The ring cut to the rim polygon (Sutherland-Hodgman, the rim runs anticlockwise so its inside is
    the left of each edge), or None when nothing is left."""
    for a, b in zip(rim[:-1], rim[1:], strict=True):
        d = (b[0] - a[0]) * (ring[:, 1] - a[1]) - (b[1] - a[1]) * (ring[:, 0] - a[0])
        inside = d >= 0
        crossing = inside != np.roll(inside, -1)
        gap = np.where(crossing, d - np.roll(d, -1), 1.0)
        hit = ring + (np.roll(ring, -1, axis=0) - ring) * (d / gap)[:, None]
        ring = np.stack([ring, hit], 1)[np.stack([inside, crossing], 1)]
        if len(ring) < 3:
            return None
    return ring


def _clip_line(line: Points, rim: Points) -> list[Points]:
    """The pieces of an open line inside the rim polygon (Liang-Barsky, each segment against every edge)."""
    start, step = line[:-1], np.diff(line, axis=0)
    a, edge = rim[:-1], np.diff(rim, axis=0)
    d0 = edge[:, 0] * (start[:, None, 1] - a[:, 1]) - edge[:, 1] * (start[:, None, 0] - a[:, 0])
    dd = edge[:, 0] * step[:, None, 1] - edge[:, 1] * step[:, None, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = -d0 / dd  # where the segment meets the edge's line
    first = np.where(dd > 0, t, 0.0).max(axis=1)
    last = np.where(dd < 0, t, 1.0).min(axis=1)
    kept = (first < last) & ~((dd == 0) & (d0 < 0)).any(axis=1)
    pieces: list[list[np.ndarray]] = []
    joined = -1  # the segment the open piece ends with
    for i in np.flatnonzero(kept):
        if pieces and i == joined + 1 and last[joined] == 1.0 and first[i] == 0.0:
            pieces[-1].append(start[i] + step[i] * last[i])
        else:
            pieces.append([start[i] + step[i] * first[i], start[i] + step[i] * last[i]])
        joined = int(i)
    return [np.array(piece) for piece in pieces]


def _front_rings(rings: list[np.ndarray], lon0: float, lat0: float, r: float, centre: Pt, step: float,
                 zoom: _Zoom | None = None) -> list[_Ring]:
    """The rings with a point on the front, projected, zoomed and thinned, each with its coast lines;
    with `zoom`, clipped to the disc, and the rings left with nothing inside it dropped."""
    out: list[_Ring] = []
    for ring in rings:
        front = _front(ring, lon0, lat0) >= 0
        if len(ring) >= 3 and front.any():
            xy = project(ring, lon0, lat0, r, centre)
            if zoom:
                xy = centre + zoom.k * (xy - centre) + zoom.shift
            thin = _thin(xy, step)
            lines = _coasts(xy, thin, front, step)
            if zoom and np.hypot(*(xy - centre).T).max() > r * (1 + 1e-9):
                clipped = _clip_fill(thin, zoom.rim)
                if clipped is None:
                    continue
                thin = clipped
                lines = [piece for line in lines for piece in _clip_line(line, zoom.rim)]
            out.append((thin, lines))
    return out


def _rim(x: float, y: float, r: float) -> Points:
    az = np.linspace(-math.pi / 2, 3 * math.pi / 2, RIM_PTS + 1)
    rim: Points = np.stack([x + r * np.cos(az), y + r * np.sin(az)], 1)
    return rim


def _zoom(rings: list[np.ndarray], lon0: float, lat0: float, centre: Pt, r: float, rim: Points, u: float
          ) -> _Zoom | None:
    """The map's zoom `u` (0 where the zoom starts, 1 at `done`) of the way to the place's size, or None
    when it is not zoomed (u at 0, or the place already large enough)."""
    q = ease(u)
    box = _bounds(tuple(project(ring, lon0, lat0, r, centre) for ring in rings))
    side = max(box[2] - box[0], box[3] - box[1])
    full = min(1.05 * c.BOARD_PLACE_MIN_PX, 1.4 * r) / side
    if q == 0 or full <= 1:
        return None
    middle = np.array([(box[0] + box[2]) / 2, (box[1] + box[3]) / 2])
    return _Zoom(1 + (full - 1) * q, -q * full * (middle - centre), rim)


def _bounds(paths: tuple[Points, ...]) -> Box:
    every = np.concatenate(paths)
    x0, y0 = every.min(axis=0)
    x1, y1 = every.max(axis=0)
    return (float(x0), float(y0), float(x1), float(y1))


def globe(place: str, x: float, y: float, r: float, t: float, length: float) -> Drawn:
    """A globe of radius `r` centred on (x, y) that turns to `place` (toon.globe.find) and colours it.
    Its marks are only: the disc filled BOARD_PALETTE["globe_sea"], land filled
    BOARD_PALETTE["globe_land"] with thin BOARD_INK coasts, the place filled BOARD_ACCENT (a sea by its
    own world.json rings, under the land; `ocean_cap` only aims the turn; a country or state over the
    coasts, so their ink never hides it: p3i-look-contracts, Greece's islands), and the disc's BOARD_INK
    outline. Nothing else: no cross, pin, circle, arrow or lettering. The pen draws the outline, then the
    globe turns to face the place (its target lon and lat at the disc's centre) and the place is
    coloured, then the map zooms in on it, all inside the reveal, so at `done` the place is turned,
    coloured and grown. Its radius never changes. The zoom takes the last BOARD_PLACE_ZOOM_S of the
    reveal on the reveal clock (types.reveal: from BOARD_REVEAL_S - BOARD_PLACE_ZOOM_S to
    BOARD_REVEAL_S, so a short beat's zoom is as compressed as its reveal); the turn ends and the place
    is coloured where the zoom starts (p3i-look-contracts, ruling (a): a camera zoom on Greece took
    longer than its beat allowed; p3i-look-land: a zoom after `done` grew Greece only as its sentence
    ended, and the critic frame, at `done`, showed a 19 px place). Over the zoom, eased, the map is the
    same projection at radius k x r, moved in step with k so the centre of the place's box ends on the
    disc's centre, clipped to the disc, k rising from 1 to the factor that makes the focus's larger side
    min(1.05 x BOARD_PLACE_MIN_PX, 1.4 x r), never under 1 (a place already that large is neither
    zoomed nor moved); k stays there after. A box of 1.4 x r centred in the disc has its corners inside
    it, so clipping never cuts the place. So at camera zoom 1 the place is BOARD_PLACE_MIN_PX across on
    any globe with r at least 1.05 x BOARD_PLACE_MIN_PX / 1.4 (120 px). Only rings with a point on the
    front and inside the disc are drawn, and coasts are thinned in proportion to `r` on screen (a point
    about every r / 110 px, at any k), so every place at any radius stays within BOARD_POINTS_MAX.
    The place's own rings are thinned no coarser than about r / 330 px, and a ring that thinning would
    leave under 3 points stays whole, so no place vanishes. Coasts and fills are the projected rings,
    thinned and never wobbled; only the disc's outline is drawn by the pen. From the zoom's start the
    globe faces the place's lon and lat (toon.globe.find). `focus` is the box of the place's accent
    fill from the zoom's start, zoomed with the map.
    Raises ToonError naming a place world.json does not have."""
    target = _place(place)
    done = done_at(length)
    box = (x - r, y - r, x + r, y + r)
    if t <= 0:
        return Drawn((), box, done)
    s = _share(t, length)
    rim = _rim(x, y, r)
    outline = ink.draw_on([rim], s / RIM_SHARE, c.BOARD_INK, RIM_PEN)
    if s < RIM_SHARE:
        return Drawn(tuple(outline), box, done)

    turn = ease((s - RIM_SHARE) / (TURN_END - RIM_SHARE))
    lon0 = target.lon + c.GLOBE_SPIN_FROM[0] * (1 - turn)
    lat0 = target.lat * turn + c.GLOBE_SPIN_FROM[1] * (1 - turn)
    centre = (x, y)

    fill: Mark | None = None
    zoom: _Zoom | None = None
    if s >= TURN_END:
        rings = _rings(target.kind, target.name, target.country)
        zoom = _zoom(rings, lon0, lat0, centre, r, rim, (s - TURN_END) / (1 - TURN_END))
        paths = tuple(ring for ring, _ in _front_rings(rings, lon0, lat0, r, centre, r / PLACE_DIV, zoom))
        fill = Mark("fill", paths, c.BOARD_ACCENT)
    # a sea lies under the land, a state or country over it and its coasts
    fills = [fill] if fill else []
    sea = target.kind == "marine"

    land = _front_rings(_land(), lon0, lat0, r, centre, r / COAST_DIV, zoom)
    marks = [Mark("fill", (rim,), c.BOARD_PALETTE["globe_sea"]), *(fills if sea else [])]
    marks += [Mark("fill", (ring,), c.BOARD_PALETTE["globe_land"]) for ring, _ in land]
    coasts = tuple(line for _, lines in land for line in lines)
    marks += [Mark("line", coasts, c.BOARD_INK, COAST_PEN)] if coasts else []
    marks += [] if sea else fills
    focus = _bounds(fill.paths) if fill else None
    return Drawn(tuple(marks + outline), box, done, focus=focus)
