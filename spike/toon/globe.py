"""Throwaway p3d-toon-round2 globe locator: Natural Earth outlines (geo/world.json) on an orthographic
globe that spins to a place, fills its country then its state in the accent, then zooms in. Paths are
ASS drawing strings; render.py turns them into events. Stdlib json and numpy only.
"""

import json
import math
from functools import cache
from pathlib import Path

import numpy as np

WORLD = Path(__file__).parent / "geo" / "world.json"
GLOBE_S = 3.4
SPIN_S, COUNTRY_AT, STATE_AT, ZOOM_AT, ZOOM_S = 1.2, 1.25, 1.6, 2.0, 1.2
R0 = 360  # globe radius before the zoom, px: the disc fills the middle of the frame, inside the safe width
VIEW_HALF_PX = 380  # the zoom stops when the place is about this wide either side of its centre
MIN_ZOOM, MAX_ZOOM = 1.5, 9  # a place too big to frame (an ocean) still gets a visible zoom in
CAP_SHARE = 0.6  # an ocean's highlight holds this share of its area (ocean_cap)
# round 9: a flat cap read as a stamped disc, so the highlight is nested caps, faintest outside. Round 10:
# three caps read as a bullseye, so MARINE_RINGS evenly spaced caps each add a little (ASS fill alpha
# MARINE_ALPHA, about 0.1 opacity, about 0.64 where all overlap), each blurred by the gap to the next
MARINE_RINGS, MARINE_ALPHA, MARINE_SOFT = 10, "E6", 2.5
SHORE_DEG = (
    12  # round 10: an ocean's zoom stops with this much of the globe in view past its cap, so a coast shows
)
MARINE_MIN_ZOOM = 1.3


def highlight_at(info: dict) -> float:
    """Seconds from the globe's start to when the place itself lights up."""
    return STATE_AT if info["kind"] == "state" else COUNTRY_AT


@cache
def world() -> dict:
    return json.loads(WORLD.read_text(encoding="utf-8"))


def _arrays(feature: dict) -> list[np.ndarray]:
    """The feature's rings in degrees. A ring round a pole (Antarctica) loses its seam: the points on the
    180 meridian and the pole, which would draw a straight line from the pole out to the coast."""
    out = []
    for r in feature["rings"]:
        ring = np.array(r, np.float64).reshape(-1, 2) / 10
        if (np.abs(ring[:, 1]) >= 89.9).any():
            ring = ring[(np.abs(ring[:, 0]) < 180) & (np.abs(ring[:, 1]) < 89.9)]
        out.append(ring)
    return out


def find(place: str) -> dict:
    """The place by name, case-insensitive: a state (with its country), a country or a marine area."""
    w, key = world(), place.strip().lower()
    info: dict | None = None
    for s in w["states"]:
        if info is None and s["name"].lower() == key:
            country = next(c for c in w["countries"] if c["name"] == s["country"])
            info = {"kind": "state", "state": s, "country": country}
    for c in w["countries"]:
        if info is None and c["name"].lower() == key:
            info = {"kind": "country", "country": c}
    for m in w["marine"]:
        if info is None and m["name"].lower() == key:
            info = {"kind": "marine", "marine": m}
    assert info is not None, f"globe: no place named {place!r} in world.json"
    info["target"] = target(info)
    return info


def _unit(lonlat: np.ndarray) -> np.ndarray:
    lon, lat = np.radians(lonlat[:, 0]), np.radians(lonlat[:, 1])
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], 1)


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
    """(lon, lat, angular radius) of a soft cap for a marine area: its area-weighted middle, and the
    radius that holds CAP_SHARE of its area. Natural Earth bounds an ocean by straight lines (the
    equator, 60.5 S, the 180 seam), so the round 8 highlight is this cap, the land drawn over it."""
    marine = next(m for m in world()["marine"] if m["name"] == name)
    lon, lat = np.meshgrid(np.arange(-179.5, 180, 1.0), np.arange(-89.5, 90, 1.0))
    keep = _inside(lon, lat, _arrays(marine))
    pts = np.stack([lon[keep], lat[keep]], 1)
    v, w = _unit(pts), np.cos(np.radians(pts[:, 1]))
    c = (v * w[:, None]).sum(0)
    c /= np.linalg.norm(c)
    dist = np.degrees(np.arccos(np.clip(v @ c, -1, 1)))
    order = np.argsort(dist)
    rho = float(dist[order][np.searchsorted(np.cumsum(w[order]), CAP_SHARE * w.sum())])
    return math.degrees(math.atan2(c[1], c[0])), math.degrees(math.asin(c[2])), rho


def _cap(lon0: float, lat0: float, rho: float, n: int = 120) -> np.ndarray:
    """A small circle `rho` degrees round (lon0, lat0), as lon/lat points."""
    p, d = math.radians(lat0), math.radians(rho)
    az = np.linspace(0, 2 * math.pi, n, endpoint=False)
    lat = np.arcsin(math.sin(p) * math.cos(d) + math.cos(p) * math.sin(d) * np.cos(az))
    lon = math.radians(lon0) + np.arctan2(
        np.sin(az) * math.sin(d) * math.cos(p), math.cos(d) - math.sin(p) * np.sin(lat)
    )
    return np.degrees(np.stack([lon, lat], 1))


def target(info: dict) -> tuple[float, float, float]:
    """(lon, lat, angular radius in degrees) of the place's points; a marine area's cap (ocean_cap)."""
    if info["kind"] == "marine":
        return ocean_cap(info["marine"]["name"])
    feature = info.get("state") or info.get("country")
    pts = np.concatenate(_arrays(feature))
    v = _unit(pts)
    c = v.mean(0)
    c /= np.linalg.norm(c)
    lon, lat = math.degrees(math.atan2(c[1], c[0])), math.degrees(math.asin(c[2]))
    radius = math.degrees(math.acos(float(np.clip(v @ c, -1, 1).min())))
    return lon, lat, max(radius, 2.0)


def project(pts: np.ndarray, lon0: float, lat0: float, r: float, cx: float, cy: float) -> np.ndarray:
    """Orthographic projection to screen px; points behind the limb are clamped onto it."""
    lon, lat = np.radians(pts[:, 0] - lon0), np.radians(pts[:, 1])
    p0 = math.radians(lat0)
    x = np.cos(lat) * np.sin(lon)
    y = math.cos(p0) * np.sin(lat) - math.sin(p0) * np.cos(lat) * np.cos(lon)
    front = math.sin(p0) * np.sin(lat) + math.cos(p0) * np.cos(lat) * np.cos(lon)
    norm = np.hypot(x, y)
    behind = (front < 0) & (norm > 0)
    x = np.where(behind, x / np.maximum(norm, 1e-9), x)
    y = np.where(behind, y / np.maximum(norm, 1e-9), y)
    return np.stack([cx + r * x, cy - r * y], 1)


def _path(rings: list[np.ndarray], lon0: float, lat0: float, r: float, centre: tuple[float, float]) -> str:
    out = []
    for ring in rings:
        lon, lat = np.radians(ring[:, 0] - lon0), np.radians(ring[:, 1])
        front = math.sin(math.radians(lat0)) * np.sin(lat) + math.cos(math.radians(lat0)) * np.cos(
            lat
        ) * np.cos(lon)
        if (front < 0).all():
            continue
        xy = project(ring, lon0, lat0, r, *centre)
        nums = " ".join(f"{x:.0f} {y:.0f}" for x, y in xy[1:])
        out.append(f"m {xy[0, 0]:.0f} {xy[0, 1]:.0f} l {nums} ")
    return "".join(out)


def ease(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def paths(info: dict, u: float, centre: tuple[float, float], r0: float = R0) -> dict:
    """Drawing strings and fill alphas at `u` s into the globe of radius `r0` before the zoom: disc,
    land, country, state, and marine (a list: an ocean's highlight in MARINE_RINGS fading rings, each
    blurred marine_blur px)."""
    lon, lat, radius = info["target"]
    k = ease(u / SPIN_S)
    lon0, lat0 = lon + 110 * (1 - k), lat * k + 15 * (1 - k)
    zoom = min(MAX_ZOOM, max(MIN_ZOOM, VIEW_HALF_PX / (r0 * math.sin(math.radians(min(radius, 89))))))
    if info["kind"] == "marine":  # round 10: its cap filled the window at full zoom, with no coast in view
        zoom = max(MARINE_MIN_ZOOM, 1 / math.sin(math.radians(min(radius + SHORE_DEG, 89))))
    r = r0 * (1 + (zoom - 1) * ease((u - ZOOM_AT) / ZOOM_S))
    land = _land("")
    if info["kind"] == "state" and u >= STATE_AT - 0.5:
        land = land + _land(info["country"]["name"])
    out = {
        "disc": "m " + " l ".join(f"{x:.0f} {y:.0f}" for x, y in _circle(centre, r)) + " ",
        "land": _path(land, lon0, lat0, r, centre),
        "country": "",
        "state": "",
        "marine": [],
        "country_alpha": "00" if info["kind"] == "country" else "80",
    }
    if info["kind"] in ("country", "state") and u >= COUNTRY_AT:
        out["country"] = _path(_arrays(info["country"]), lon0, lat0, r, centre)
    if info["kind"] == "state" and u >= STATE_AT:
        out["state"] = _path(_arrays(info["state"]), lon0, lat0, r, centre)
    if info["kind"] == "marine" and u >= COUNTRY_AT:
        out["marine"] = [
            (_path([_cap(lon, lat, radius * (j + 1) / MARINE_RINGS)], lon0, lat0, r, centre), MARINE_ALPHA)
            for j in range(MARINE_RINGS)
        ]
        # MARINE_SOFT gaps on screen: one gap still showed faint steps in a libass frame
        out["marine_blur"] = math.ceil(MARINE_SOFT * r * math.sin(math.radians(radius)) / MARINE_RINGS)
    return out


@cache
def _land(country: str) -> list[np.ndarray]:
    """Every country outline, or with `country` named, that country's state outlines."""
    w = world()
    if not country:
        return [ring for c in w["countries"] for ring in _arrays(c)]
    return [ring for s in w["states"] if s["country"] == country for ring in _arrays(s)]


def _circle(centre: tuple[float, float], r: float, n: int = 64) -> list[tuple[float, float]]:
    return [
        (centre[0] + r * math.cos(2 * math.pi * k / n), centre[1] + r * math.sin(2 * math.pi * k / n))
        for k in range(n)
    ]
