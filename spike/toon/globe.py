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


def highlight_at(info: dict) -> float:
    """Seconds from the globe's start to when the place itself lights up."""
    return STATE_AT if info["kind"] == "state" else COUNTRY_AT


@cache
def world() -> dict:
    return json.loads(WORLD.read_text(encoding="utf-8"))


def _arrays(feature: dict) -> list[np.ndarray]:
    return [np.array(r, np.float64).reshape(-1, 2) / 10 for r in feature["rings"]]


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


def target(info: dict) -> tuple[float, float, float]:
    """(lon, lat, angular radius in degrees) of the place's points."""
    feature = info.get("state") or info.get("country") or info["marine"]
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


def paths(info: dict, u: float, centre: tuple[float, float]) -> dict:
    """Drawing strings and fill alphas at `u` s into the globe: disc, land, country, state, marine."""
    lon, lat, radius = info["target"]
    k = ease(u / SPIN_S)
    lon0, lat0 = lon + 110 * (1 - k), lat * k + 15 * (1 - k)
    zoom = min(MAX_ZOOM, max(MIN_ZOOM, VIEW_HALF_PX / (R0 * math.sin(math.radians(min(radius, 89))))))
    r = R0 * (1 + (zoom - 1) * ease((u - ZOOM_AT) / ZOOM_S))
    land = _land("")
    if info["kind"] == "state" and u >= STATE_AT - 0.5:
        land = land + _land(info["country"]["name"])
    out = {
        "disc": "m " + " l ".join(f"{x:.0f} {y:.0f}" for x, y in _circle(centre, r)) + " ",
        "land": _path(land, lon0, lat0, r, centre),
        "country": "",
        "state": "",
        "marine": "",
        "country_alpha": "00" if info["kind"] == "country" else "80",
    }
    if info["kind"] in ("country", "state") and u >= COUNTRY_AT:
        out["country"] = _path(_arrays(info["country"]), lon0, lat0, r, centre)
    if info["kind"] == "state" and u >= STATE_AT:
        out["state"] = _path(_arrays(info["state"]), lon0, lat0, r, centre)
    if info["kind"] == "marine" and u >= COUNTRY_AT:
        out["marine"] = _path(_arrays(info["marine"]), lon0, lat0, r, centre)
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
