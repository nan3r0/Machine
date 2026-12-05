"""Build spike/toon/geo/world.json from Natural Earth GeoJSON (public domain), for the globe locator.

Usage: python -I spike/toon/geo_build.py SRC_DIR OUT_DIR
SRC_DIR holds countries.geojson, states.geojson and marine.geojson, downloaded from the URLs in
geo/SOURCE.txt. Rings are flat lists of [lon, lat, ...] in tenths of a degree (integers), with repeated
points dropped. Stdlib only.
"""

import json
import sys
from pathlib import Path


def rings(geometry: dict, step: int) -> list[list[int]]:
    """Outer rings, a point kept only once it is `step` tenths of a degree from the last kept one."""
    polys = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    out = []
    for poly in polys:
        for ring in poly[:1]:  # outer rings only: holes are lakes, invisible at this scale
            flat: list[int] = []
            for lon, lat in ring:
                p = [round(lon * 10), round(lat * 10)]
                if not flat or max(abs(p[0] - flat[-2]), abs(p[1] - flat[-1])) >= step:
                    flat += p
            if len(flat) >= 8:
                out.append(flat)
    return out


def features(path: Path, name_key: str, extra: str | None = None, step: int = 1) -> list[dict]:
    out = []
    for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
        if f["geometry"] is None:
            continue
        item = {"name": f["properties"][name_key], "rings": rings(f["geometry"], step)}
        if extra:
            item["country"] = f["properties"][extra]
        if item["rings"]:
            out.append(item)
    return out


def main(argv: list[str]) -> None:
    src, out = Path(argv[0]), Path(argv[1])
    world = {
        "countries": features(src / "countries.geojson", "NAME"),
        "states": features(src / "states.geojson", "name", "admin", step=3),  # 50m detail is unseen
        "marine": features(src / "marine.geojson", "name"),
    }
    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(world, separators=(",", ":"))
    (out / "world.json").write_text(text, encoding="utf-8")
    print(len(text), "bytes;", "states for:", sorted({s["country"] for s in world["states"]}))


if __name__ == "__main__":
    main(sys.argv[1:])
