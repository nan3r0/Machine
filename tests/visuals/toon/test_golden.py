"""Golden parity plans (p3g-scene): the dry builds of sample-65s and paint-demo match the spike's.

`tests/fixtures/toon/golden/<name>.json` holds, per scene, the window, home camera, region, top line,
shots and grid cells, and at sampled frames (each shot's first, middle and last frame and each beat's
cue frame) the camera, the body box of every shown instance and the count of live ASS events per layer.
It was generated from the spike at e2c22e7 with the owner's deltas patched in (no trail, the ring layer
6, the number halo OVERLAY_HALO_BLUR, the headline band in the line cuts; see the p3g-contracts-render
handoff), on the same inputs as toon_kit: dry timings and blob sprites. Geometry only: no paths, line
widths or colours, so TOON_LINE_MAX_PX can be tuned without new plans. Locked.
"""

import json
import re

import pytest

from pipeline import constants as c
from pipeline.visuals.toon import layout as L
from pipeline.visuals.toon import scene as S
from tests.visuals.toon.toon_kit import FIXTURES, built

GOLDEN = FIXTURES / "golden"
PX_TOL = 2.0
ZOOM_TOL = 0.01
TIME_TOL = 1 / c.FPS
DIALOGUE = re.compile(r"^Dialogue: (\d+),(\d+):(\d\d):(\d\d\.\d\d),(\d+):(\d\d):(\d\d\.\d\d),", re.M)


def events(side: str, ass: str) -> list[tuple[str, float, float]]:
    """(side + layer, start, end) of every Dialogue line of one ASS document."""
    out = []
    for m in DIALOGUE.finditer(ass):
        h0, m0, s0, h1, m1, s1 = m.groups()[1:]
        out.append((f"{side}{m[1]}", int(h0) * 3600 + int(m0) * 60 + float(s0),
                    int(h1) * 3600 + int(m1) * 60 + float(s1)))
    return out


def cam_plan(cam) -> list[float]:  # noqa: ANN001
    return [round(cam.z, 4), round(cam.cx, 1), round(cam.cy, 1)]


def scene_plan(sc) -> dict:  # noqa: ANN001
    """The per-scene part of a plan; `sc` is a production or spike Scene."""
    return {
        "a": round(sc.a, 4), "b": round(sc.b, 4), "home": cam_plan(sc.home),
        "region": [round(v, 1) for v in sc.region], "top_line": round(sc.top_line, 1),
        "shots": [[sh.kind, round(sh.t0, 4), round(sh.t1, 4), sh.auto, sh.target.id if sh.target else None]
                  for sh in sc.shots],
        "cells": [[round(v, 1) for v in cell] for cell in sc.cells] if sc.grid else [],
    }


def frame_plan(sc, k: int, evs: list[tuple[str, float, float]], shown, body_rect) -> dict:  # noqa: ANN001
    """Frame `k` of a plan: camera, body boxes of the shown instances ("<member id>:<inst index>"; none in
    a grid, whose cells pin it) and live events per layer. `shown` and `body_rect` are
    scene.shown_subjects and layout.body_rect, or the spike's."""
    t, cam = k / c.FPS, sc.cams[k]
    boxes = {} if sc.grid else {
        f"{m.id}:{next(i for i, x in enumerate(m.insts) if x is inst)}":
            [round(v, 1) for v in body_rect(m, inst, s, cam)]
        for m, inst, s in shown(sc, t)
    }
    live: dict[str, int] = {}
    for layer, a, b in evs:
        if a <= t < b:
            live[layer] = live.get(layer, 0) + 1
    return {"k": k, "cam": cam_plan(cam), "boxes": boxes, "events": dict(sorted(live.items()))}


def near(got: list[float], want: list[float], tol: float) -> bool:
    return len(got) == len(want) and all(abs(g - w) <= tol for g, w in zip(got, want, strict=True))


def cam_near(got: list[float], want: list[float]) -> bool:
    return abs(got[0] - want[0]) <= ZOOM_TOL and near(got[1:], want[1:], PX_TOL)


@pytest.mark.parametrize("name", ["sample-65s", "paint-demo"])
def test_dry_build_matches_its_golden_plan(name: str) -> None:
    gold = json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))
    build = built(name)
    evs = events("u", build.under) + events("o", build.over)
    assert len(build.scenes) == len(gold["scenes"])
    for n, (sc, want) in enumerate(zip(build.scenes, gold["scenes"], strict=True), 1):
        got = scene_plan(sc)
        where = f"{name} scene {n}"
        assert near([got["a"], got["b"]], [want["a"], want["b"]], 1e-3), where
        assert cam_near(got["home"], want["home"]), f"{where} home {got['home']} != {want['home']}"
        assert near(got["region"] + [got["top_line"]], want["region"] + [want["top_line"]], PX_TOL), where
        assert [s[:1] + s[3:] for s in got["shots"]] == [s[:1] + s[3:] for s in want["shots"]], where
        for g, w in zip(got["shots"], want["shots"], strict=True):
            assert near(g[1:3], w[1:3], TIME_TOL), f"{where} shot {w}"
        assert len(got["cells"]) == len(want["cells"]), where
        assert all(near(g, w, PX_TOL) for g, w in zip(got["cells"], want["cells"], strict=True)), where
        for wf in want["frames"]:
            gf = frame_plan(sc, wf["k"], evs, S.shown_subjects, L.body_rect)
            at = f"{where} frame {wf['k']}"
            assert cam_near(gf["cam"], wf["cam"]), f"{at} cam {gf['cam']} != {wf['cam']}"
            assert gf["boxes"].keys() == wf["boxes"].keys(), at
            for key, box in wf["boxes"].items():
                assert near(gf["boxes"][key], box, PX_TOL), f"{at} {key} {gf['boxes'][key]} != {box}"
            assert gf["events"] == wf["events"], at
