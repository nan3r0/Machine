"""diagram-demo renders end to end as a diagram video (task p3c-router-diagram, milestone M1b).

Heavy, CI only: the real voice, alignment, router, diagram module and compose. QA (sync, loudness,
size), compose time against RENDER_BUDGET_S scaled to a 90 s narration, golden frames for visual QA,
and three pixel checks: a corner shows the palette background, the counter scene's accent pixels
grow from its start to its settled frame, and scene 1 (no diagram) shows its statement, read from
the top of the statement zone to the bottom of DIAGRAM_AREA so it holds for the top line and for the
big statement (owner 2026-12-03, pinned in tests/visuals/test_router_diagram_clear.py). The
look itself is for visual QA and the owner (M1b).
"""

import json
import time
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline import render_one
from pipeline.render import compose
from pipeline.visuals import diagram
from tests.media import ROOT, duration, extract_golden_frames
from tests.render.stills_kit import near, pixel, row

DEMO = ROOT / "tests" / "fixtures" / "scripts" / "diagram-demo.json"
TIMES = ROOT / "out" / "logs" / "diagram-render.json"


def accent_pixels(video: Path, at: float) -> int:
    top, bottom = c.DIAGRAM_AREA[1], c.DIAGRAM_AREA[3]
    data = row(video, at, top, bottom - top)
    pixels = (tuple(data[i:i + 3]) for i in range(0, len(data), 3))
    return sum(near(p, c.DIAGRAM_ACCENT_RGB) for p in pixels)  # type: ignore[arg-type]


@pytest.mark.heavy
def test_acceptance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)  # IMAGES_DIR is relative to the repo root, as in render.yml
    assert not (ROOT / c.IMAGES_DIR / "diagram-demo").exists(), "a diagram video has no paintings"
    real_compose, real_diagram = compose.compose, diagram.diagram_events
    spent: list[float] = []
    scenes: list[tuple[str, float, float]] = []

    def timed(*args: Any, **kwargs: Any) -> Path:
        began = time.monotonic()
        result = real_compose(*args, **kwargs)
        spent.append(time.monotonic() - began)
        return result

    def recorded(kind: str, items: list[dict[str, str]], start: float, end: float) -> list[str]:
        scenes.append((kind, start, end))
        return real_diagram(kind, items, start, end)

    monkeypatch.setattr(compose, "compose", timed)
    monkeypatch.setattr(diagram, "diagram_events", recorded)
    out = tmp_path / "out"
    report = render_one.render(DEMO, out, ROOT / render_one.DEFAULT_CACHE_DIR)
    assert report.passed, report.failures
    assert [k for k, _, _ in scenes] == ["counter", "steps", "percent", "steps", "compare"]

    video = out / "final.mp4"
    voice_s = duration(video)
    assert spent, "compose ran"
    per_s = spent[0] / voice_s
    TIMES.parent.mkdir(parents=True, exist_ok=True)
    TIMES.write_text(json.dumps({"compose_s": round(spent[0], 2), "voice_s": round(voice_s, 2),
                                 "compose_s_at_65": round(per_s * 65, 2),
                                 "compose_s_at_90": round(per_s * 90, 2)}), encoding="utf-8")
    print(f"compose {spent[0]:.1f} s for {voice_s:.1f} s of voice; "
          f"{per_s * 65:.1f} s at 65 s, {per_s * 90:.1f} s at 90 s")
    assert per_s * 90 < c.RENDER_BUDGET_S, f"compose would take {per_s * 90:.0f} s at 90 s"
    extract_golden_frames(video)

    _, start, end = scenes[0]
    settled = start + c.DIAGRAM_DELAY_S + c.COUNTER_STEPS * c.COUNTER_STEP_S + 0.3
    assert settled < end - 0.1, "the counter scene is long enough to settle"
    for at in (0.5, start + 0.05, settled):
        assert near(pixel(video, at, 8, 8), c.DIAGRAM_BG_RGB, tolerance=12), f"corner at {at:.1f} s"
    before, after = accent_pixels(video, start + 0.05), accent_pixels(video, settled)
    assert after > 2 * before + 2000, f"accent pixels {before} -> {after} in the counter scene"
    top, bottom = c.DIAGRAM_STATEMENT_ZONE[0], c.DIAGRAM_AREA[3]
    zone = row(video, start / 2, top, bottom - top)  # scene 1: no diagram, only its statement
    lit = sum(near(tuple(zone[i:i + 3]), rgb)  # type: ignore[arg-type]
              for i in range(0, len(zone), 3) for rgb in (c.DIAGRAM_TEXT_RGB, c.DIAGRAM_ACCENT_RGB))
    assert lit > 1000, f"the statement line shows in scene 1 ({lit} text pixels)"
