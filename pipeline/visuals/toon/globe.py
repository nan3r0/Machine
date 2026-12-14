"""Toon globe locator: Natural Earth outlines on an orthographic globe that spins to a place, lights
its country then its state in the accent, then zooms in (task p3g-globe; port of spike/toon/globe.py
at e2c22e7). Paths are ASS drawing strings; toon/scene.py turns them into over.ass events and keeps
the zoom inside its window. Stdlib json and numpy only; the one IO is a cached read of GEO_WORLD_PATH.

Rules the locked tests read (tests/visuals/toon/test_globe.py):
- A drawing is "m x y l x y x y ... " per ring, whole px, one "m" per ring on the front of the globe.
  A ring wholly behind the limb is left out; points of a drawn ring behind the limb sit on the limb.
- Every number comes from pipeline.constants (GLOBE_*, GEO_*). Times are seconds from the globe's
  start.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np

from pipeline.constants import GLOBE_R0, TOON_FOCUS
from pipeline.visuals.toon.types import Pt

Kind = Literal["state", "country", "marine"]


@dataclass(frozen=True)
class Place:
    """A place in world.json. `name` is its world.json spelling; `country` is a state's country, a
    country's own name, and "" for a marine area. `lon`, `lat` and `radius` (degrees) are the
    target: for a state or country the normalised mean of its ring points' unit vectors and the
    largest angle from there to a ring point, clamped into GLOBE_RADIUS_DEG; for a marine area its
    `ocean_cap`."""

    kind: Kind
    name: str
    country: str
    lon: float
    lat: float
    radius: float


@dataclass(frozen=True)
class GlobeFrame:
    """The globe's drawings at one moment. `r` is the globe's radius in px. `disc` is the globe's
    outline, a GLOBE_DISC_PTS-point circle. `land` holds every country outline, plus the country's
    state outlines from GLOBE_STATE_LEAD_S before a state lights. `country` and `state` are the lit
    outlines ("" before they light or when the place has none); the country is drawn at
    `country_alpha`: 0 for a country, GLOBE_UNDER_STATE_ALPHA under a lit state. `marine` holds a
    marine area's GLOBE_MARINE_RINGS nested caps from GLOBE_COUNTRY_AT, smallest first, each drawn at
    GLOBE_MARINE_ALPHA and blurred `marine_blur` px (a cap behind the globe is ""); for any other
    place `marine` is empty and `marine_blur` 0."""

    r: float
    disc: str
    land: str
    country: str
    state: str
    country_alpha: int
    marine: tuple[str, ...]
    marine_blur: int


def find(place: str) -> Place:
    """The place by name, case and outer spaces ignored: a state first, then a country, then a marine
    area. Raises ToonError naming the place when world.json has no such name."""
    raise NotImplementedError("p3g-globe")


def highlight_at(place: Place) -> float:
    """Seconds from the globe's start to when the place itself lights: GLOBE_STATE_AT for a state,
    else GLOBE_COUNTRY_AT."""
    raise NotImplementedError("p3g-globe")


def ocean_cap(name: str) -> tuple[float, float, float]:
    """(lon, lat, angular radius) of a marine area's highlight: the area-weighted (cos lat) middle of
    the GLOBE_GRID_DEG grid cell centres inside its rings (even-odd), and the radius round it that
    holds GLOBE_CAP_SHARE of that weight. Cached."""
    raise NotImplementedError("p3g-globe")


def project(pts: np.ndarray, lon0: float, lat0: float, r: float, centre: Pt) -> np.ndarray:
    """Orthographic projection of (n, 2) lon/lat degrees to (n, 2) screen px, the globe of radius `r`
    centred on `centre` facing (lon0, lat0), north up. A point behind the limb is moved onto it."""
    raise NotImplementedError("p3g-globe")


def paths(place: Place, u: float, centre: Pt = TOON_FOCUS, r0: float = GLOBE_R0) -> GlobeFrame:
    """The globe `u` s after its start. It faces (lon + GLOBE_SPIN_FROM[0] x (1 - k), lat x k +
    GLOBE_SPIN_FROM[1] x (1 - k)), k = ease(u / GLOBE_SPIN_S). Its radius is r0 x (1 + (zoom - 1) x
    ease((u - GLOBE_ZOOM_AT) / GLOBE_ZOOM_S)): for a state or country zoom = GLOBE_VIEW_HALF_PX /
    (r0 sin radius) clamped into GLOBE_ZOOM; for a marine area zoom = max(GLOBE_MARINE_MIN_ZOOM,
    1 / sin(radius + GLOBE_SHORE_DEG)), angles capped at GLOBE_RADIUS_DEG[1]. Cap j (0-based) has
    radius x (j + 1) / GLOBE_MARINE_RINGS; marine_blur = ceil(GLOBE_MARINE_SOFT x r x sin(radius) /
    GLOBE_MARINE_RINGS)."""
    raise NotImplementedError("p3g-globe")
