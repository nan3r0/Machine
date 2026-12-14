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

import json
import math
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Literal

import numpy as np

from pipeline.constants import (
    GEO_UNITS_PER_DEG,
    GEO_WORLD_PATH,
    GLOBE_CAP_PTS,
    GLOBE_CAP_SHARE,
    GLOBE_COUNTRY_AT,
    GLOBE_DISC_PTS,
    GLOBE_GRID_DEG,
    GLOBE_MARINE_MIN_ZOOM,
    GLOBE_MARINE_RINGS,
    GLOBE_MARINE_SOFT,
    GLOBE_POLE_LAT,
    GLOBE_R0,
    GLOBE_RADIUS_DEG,
    GLOBE_SHORE_DEG,
    GLOBE_SPIN_FROM,
    GLOBE_SPIN_S,
    GLOBE_STATE_AT,
    GLOBE_STATE_LEAD_S,
    GLOBE_UNDER_STATE_ALPHA,
    GLOBE_VIEW_HALF_PX,
    GLOBE_ZOOM,
    GLOBE_ZOOM_AT,
    GLOBE_ZOOM_S,
    TOON_FOCUS,
)
from pipeline.visuals.toon.types import Pt, ToonError, ease

Kind = Literal["state", "country", "marine"]

_WORLD = Path(__file__).resolve().parents[3] / GEO_WORLD_PATH
_GROUPS: dict[Kind, str] = {"state": "states", "country": "countries", "marine": "marine"}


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


@cache
def _world() -> dict[str, list[dict[str, Any]]]:
    world: dict[str, list[dict[str, Any]]] = json.loads(_WORLD.read_text(encoding="utf-8"))
    return world


def _arrays(feature: dict[str, Any]) -> list[np.ndarray]:
    """The feature's rings in degrees. A ring round a pole (Antarctica) loses its seam: the points on
    the 180 meridian and the pole, which would draw a straight line from the pole out to the coast."""
    out = []
    for flat in feature["rings"]:
        ring = np.array(flat, np.float64).reshape(-1, 2) / GEO_UNITS_PER_DEG
        if (np.abs(ring[:, 1]) >= GLOBE_POLE_LAT).any():
            ring = ring[(np.abs(ring[:, 0]) < 180) & (np.abs(ring[:, 1]) < GLOBE_POLE_LAT)]
        out.append(ring)
    return out


@cache
def _rings(kind: Kind, name: str, country: str = "") -> list[np.ndarray]:
    """One feature's rings. A state also needs its country, since state names repeat across them."""
    feature = next(
        f
        for f in _world()[_GROUPS[kind]]
        if f["name"] == name and (kind != "state" or f["country"] == country)
    )
    return _arrays(feature)


@cache
def _land(country: str = "") -> list[np.ndarray]:
    """Every country outline, or with `country` named, that country's state outlines."""
    features = _world()["states" if country else "countries"]
    return [r for f in features if not country or f["country"] == country for r in _arrays(f)]


def _unit(lonlat: np.ndarray) -> np.ndarray:
    lon, lat = np.radians(lonlat[:, 0]), np.radians(lonlat[:, 1])
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], 1)


def _lonlat(vector: np.ndarray) -> tuple[float, float]:
    return math.degrees(math.atan2(vector[1], vector[0])), math.degrees(math.asin(vector[2]))


def _target(rings: list[np.ndarray]) -> tuple[float, float, float]:
    """(lon, lat, angular radius) round the rings' points."""
    v = _unit(np.concatenate(rings))
    mid = v.mean(0)
    mid /= np.linalg.norm(mid)
    radius = math.degrees(math.acos(float(np.clip(v @ mid, -1, 1).min())))
    low, high = GLOBE_RADIUS_DEG
    return (*_lonlat(mid), min(high, max(low, radius)))


def find(place: str) -> Place:
    """The place by name, case and outer spaces ignored: a state first, then a country, then a marine
    area. Raises ToonError naming the place when world.json has no such name."""
    key = place.strip().lower()
    for kind, group in _GROUPS.items():
        for feature in _world()[group]:
            name = feature["name"]
            if name.lower() != key:
                continue
            if kind == "marine":
                return Place(kind, name, "", *ocean_cap(name))
            country = feature["country"] if kind == "state" else name
            return Place(kind, name, country, *_target(_rings(kind, name, country)))
    raise ToonError(f"globe: no place named {place!r} in world.json")


def highlight_at(place: Place) -> float:
    """Seconds from the globe's start to when the place itself lights: GLOBE_STATE_AT for a state,
    else GLOBE_COUNTRY_AT."""
    return GLOBE_STATE_AT if place.kind == "state" else GLOBE_COUNTRY_AT


def _inside(lon: np.ndarray, lat: np.ndarray, rings: list[np.ndarray]) -> np.ndarray:
    """Whether each lon/lat point is inside any ring (even-odd ray casting in lon/lat)."""
    out = np.zeros(lon.shape, bool)
    for ring in rings:
        hit = np.zeros(lon.shape, bool)
        for (x0, y0), (x1, y1) in zip(ring, np.roll(ring, -1, axis=0), strict=True):
            if y0 == y1:
                continue
            crosses = (y0 > lat) != (y1 > lat)
            hit ^= crosses & (lon < x0 + (lat - y0) * (x1 - x0) / (y1 - y0))
        out |= hit
    return out


@cache
def ocean_cap(name: str) -> tuple[float, float, float]:
    """(lon, lat, angular radius) of a marine area's highlight: the area-weighted (cos lat) middle of
    the GLOBE_GRID_DEG grid cell centres inside its rings (even-odd), and the radius round it that
    holds GLOBE_CAP_SHARE of that weight. Cached."""
    step = GLOBE_GRID_DEG
    lon, lat = np.meshgrid(np.arange(-180 + step / 2, 180, step), np.arange(-90 + step / 2, 90, step))
    keep = _inside(lon, lat, _rings("marine", name))
    pts = np.stack([lon[keep], lat[keep]], 1)
    v, weight = _unit(pts), np.cos(np.radians(pts[:, 1]))
    mid = (v * weight[:, None]).sum(0)
    mid /= np.linalg.norm(mid)
    dist = np.degrees(np.arccos(np.clip(v @ mid, -1, 1)))
    order = np.argsort(dist)
    held = np.searchsorted(np.cumsum(weight[order]), GLOBE_CAP_SHARE * weight.sum())
    return (*_lonlat(mid), float(dist[order][held]))


def _cap(lon0: float, lat0: float, rho: float) -> np.ndarray:
    """A small circle `rho` degrees round (lon0, lat0), as lon/lat points."""
    p, d = math.radians(lat0), math.radians(rho)
    az = np.linspace(0, 2 * math.pi, GLOBE_CAP_PTS, endpoint=False)
    lat = np.arcsin(math.sin(p) * math.cos(d) + math.cos(p) * math.sin(d) * np.cos(az))
    lon = math.radians(lon0) + np.arctan2(
        np.sin(az) * math.sin(d) * math.cos(p), math.cos(d) - math.sin(p) * np.sin(lat)
    )
    cap: np.ndarray = np.degrees(np.stack([lon, lat], 1))
    return cap


def _front(pts: np.ndarray, lon0: float, lat0: float) -> np.ndarray:
    """Cosine of each point's angle from the view centre: negative is behind the limb."""
    lon, lat = np.radians(pts[:, 0] - lon0), np.radians(pts[:, 1])
    p0 = math.radians(lat0)
    front: np.ndarray = math.sin(p0) * np.sin(lat) + math.cos(p0) * np.cos(lat) * np.cos(lon)
    return front


def project(pts: np.ndarray, lon0: float, lat0: float, r: float, centre: Pt) -> np.ndarray:
    """Orthographic projection of (n, 2) lon/lat degrees to (n, 2) screen px, the globe of radius `r`
    centred on `centre` facing (lon0, lat0), north up. A point behind the limb is moved onto it."""
    lon, lat = np.radians(pts[:, 0] - lon0), np.radians(pts[:, 1])
    p0 = math.radians(lat0)
    x = np.cos(lat) * np.sin(lon)
    y = math.cos(p0) * np.sin(lat) - math.sin(p0) * np.cos(lat) * np.cos(lon)
    norm = np.hypot(x, y)
    behind = (_front(pts, lon0, lat0) < 0) & (norm > 0)
    x = np.where(behind, x / np.maximum(norm, 1e-9), x)
    y = np.where(behind, y / np.maximum(norm, 1e-9), y)
    return np.stack([centre[0] + r * x, centre[1] - r * y], 1)


def _drawing(xy: np.ndarray) -> str:
    """One ring of screen points as an ASS drawing."""
    rest = " ".join(f"{x:.0f} {y:.0f}" for x, y in xy[1:])
    return f"m {xy[0, 0]:.0f} {xy[0, 1]:.0f} l {rest} "


def _path(rings: list[np.ndarray], lon0: float, lat0: float, r: float, centre: Pt) -> str:
    """The drawings of every ring with a point on the front of the globe."""
    return "".join(
        _drawing(project(ring, lon0, lat0, r, centre))
        for ring in rings
        if (_front(ring, lon0, lat0) >= 0).any()
    )


def _zoom(place: Place, r0: float) -> float:
    """The full zoom that frames the place; an ocean keeps a coast in view."""
    high = GLOBE_RADIUS_DEG[1]
    if place.kind == "marine":
        shore = math.radians(min(place.radius + GLOBE_SHORE_DEG, high))
        return max(GLOBE_MARINE_MIN_ZOOM, 1 / math.sin(shore))
    fit = GLOBE_VIEW_HALF_PX / (r0 * math.sin(math.radians(min(place.radius, high))))
    return min(GLOBE_ZOOM[1], max(GLOBE_ZOOM[0], fit))


def paths(place: Place, u: float, centre: Pt = TOON_FOCUS, r0: float = GLOBE_R0) -> GlobeFrame:
    """The globe `u` s after its start. It faces (lon + GLOBE_SPIN_FROM[0] x (1 - k), lat x k +
    GLOBE_SPIN_FROM[1] x (1 - k)), k = ease(u / GLOBE_SPIN_S). Its radius is r0 x (1 + (zoom - 1) x
    ease((u - GLOBE_ZOOM_AT) / GLOBE_ZOOM_S)): for a state or country zoom = GLOBE_VIEW_HALF_PX /
    (r0 sin radius) clamped into GLOBE_ZOOM; for a marine area zoom = max(GLOBE_MARINE_MIN_ZOOM,
    1 / sin(radius + GLOBE_SHORE_DEG)), angles capped at GLOBE_RADIUS_DEG[1]. Cap j (0-based) has
    radius x (j + 1) / GLOBE_MARINE_RINGS; marine_blur = ceil(GLOBE_MARINE_SOFT x r x sin(radius) /
    GLOBE_MARINE_RINGS)."""
    k = ease(u / GLOBE_SPIN_S)
    lon0 = place.lon + GLOBE_SPIN_FROM[0] * (1 - k)
    lat0 = place.lat * k + GLOBE_SPIN_FROM[1] * (1 - k)
    r = r0 * (1 + (_zoom(place, r0) - 1) * ease((u - GLOBE_ZOOM_AT) / GLOBE_ZOOM_S))

    def draw(rings: list[np.ndarray]) -> str:
        return _path(rings, lon0, lat0, r, centre)

    is_state = place.kind == "state"
    lit = place.kind != "marine" and u >= GLOBE_COUNTRY_AT
    land = _land()
    if is_state and u >= GLOBE_STATE_AT - GLOBE_STATE_LEAD_S:
        land = land + _land(place.country)
    caps: tuple[str, ...] = ()
    blur = 0
    if place.kind == "marine" and u >= GLOBE_COUNTRY_AT:
        caps = tuple(
            draw([_cap(place.lon, place.lat, place.radius * (j + 1) / GLOBE_MARINE_RINGS)])
            for j in range(GLOBE_MARINE_RINGS)
        )
        spread = r * math.sin(math.radians(place.radius))
        blur = math.ceil(GLOBE_MARINE_SOFT * spread / GLOBE_MARINE_RINGS)
    az = np.linspace(0, 2 * math.pi, GLOBE_DISC_PTS, endpoint=False)
    disc = np.stack([centre[0] + r * np.cos(az), centre[1] + r * np.sin(az)], 1)
    return GlobeFrame(
        r=r,
        disc=_drawing(disc),
        land=draw(land),
        country=draw(_rings("country", place.country)) if lit else "",
        state=(draw(_rings("state", place.name, place.country)) if is_state and u >= GLOBE_STATE_AT else ""),
        country_alpha=GLOBE_UNDER_STATE_ALPHA if is_state else 0,
        marine=caps,
        marine_blur=blur,
    )
