"""The globe (Phase 3i, task p3i-globe; port of `globe` of spike/toon/b9/sample.py on branch
spike/b9-sample) on the places of toon/globe.py: states, countries and seas, world.json names only. It
may import `find`, `project`, `ocean_cap` and the private ring loaders `_rings`, `_land` and `_front` of
toon/globe.py, which stays for this. Contract: signatures and docstrings are the Architect's.
"""

import math
from functools import cache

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

_Ring = tuple[Points, list[Points]]
"""A projected ring thinned for its fill, and the coast lines of its part on the front of the globe."""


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


def _front_rings(rings: list[np.ndarray], lon0: float, lat0: float, r: float, centre: Pt, step: float
                 ) -> list[_Ring]:
    """The rings with a point on the front, projected and thinned, each with its coast lines."""
    out: list[_Ring] = []
    for ring in rings:
        front = _front(ring, lon0, lat0) >= 0
        if len(ring) >= 3 and front.any():
            xy = project(ring, lon0, lat0, r, centre)
            thin = _thin(xy, step)
            out.append((thin, _coasts(xy, thin, front, step)))
    return out


def _rim(x: float, y: float, r: float) -> Points:
    az = np.linspace(-math.pi / 2, 3 * math.pi / 2, RIM_PTS + 1)
    rim: Points = np.stack([x + r * np.cos(az), y + r * np.sin(az)], 1)
    return rim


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
    globe turns over the reveal to face the place (its target lon and lat at the disc's centre) and the
    place is coloured from `done`. Its radius never changes. After its reveal the map zooms in on the
    place (p3i-look-contracts, ruling (a): a camera zoom on Greece took longer than its beat allowed):
    from `done` over BOARD_PLACE_ZOOM_S, eased, the map is the same projection at radius k x r, moved
    in step with k so the centre of the place's box ends on the disc's centre, clipped to the disc, k
    rising from 1 to the factor that makes the focus's larger side min(1.05 x BOARD_PLACE_MIN_PX,
    1.4 x r), never under 1 (a place already that large is neither zoomed nor moved); k stays there
    after. A box of 1.4 x r centred in the disc has its corners inside it, so clipping never cuts the
    place. So at camera zoom 1 the place is BOARD_PLACE_MIN_PX across on any globe with r at least
    1.05 x BOARD_PLACE_MIN_PX / 1.4 (120 px). Only rings with a point on the front and inside the disc
    are drawn, and coasts are thinned in proportion to `r` on screen (a point about every r / 110 px, at
    any k), so every place at any radius stays within BOARD_POINTS_MAX. The place's own rings are
    thinned no coarser than about r / 330 px, and a ring that thinning would leave under 3 points stays
    whole, so no place vanishes. Coasts and fills are the projected rings, thinned and never wobbled;
    only the disc's outline is drawn by the pen. From `done` the globe faces the place's lon and lat
    (toon.globe.find). `focus` is the box of the place's accent fill from `done`, zoomed with the map.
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

    k = ease((s - RIM_SHARE) / (1 - RIM_SHARE))
    lon0 = target.lon + c.GLOBE_SPIN_FROM[0] * (1 - k)
    lat0 = target.lat * k + c.GLOBE_SPIN_FROM[1] * (1 - k)
    land = _front_rings(_land(), lon0, lat0, r, (x, y), r / COAST_DIV)
    marks = [Mark("fill", (rim,), c.BOARD_PALETTE["globe_sea"])]
    marks += [Mark("fill", (ring,), c.BOARD_PALETTE["globe_land"]) for ring, _ in land]
    coasts = tuple(line for _, lines in land for line in lines)
    marks += [Mark("line", coasts, c.BOARD_INK, COAST_PEN)] if coasts else []

    focus = None
    if s >= 1:
        rings = _rings(target.kind, target.name, target.country)
        paths = tuple(ring for ring, _ in _front_rings(rings, lon0, lat0, r, (x, y), r / PLACE_DIV))
        focus = _bounds(paths)
        colour = Mark("fill", paths, c.BOARD_ACCENT)
        # a sea lies under the land, a state or country over it (before the coasts)
        marks.insert(1 if target.kind == "marine" else 1 + len(land), colour)
    return Drawn(tuple(marks + outline), box, done, focus=focus)
