"""The last scene's fog reveal lasts as long as its overlay (task p3c-render-fixes).

build_scenes_ass runs the last scene's overlay SCENE_TAIL_S past the last word, so its Reveal must
too, or the trailing voice shows the number with no fog (M1 visual QA, render.yml runs 47031596465
and 47031654506). Reveals of other scenes still end at their span's end
(test_router.py::test_percent_overlay_reveals_on_the_shot_holding_its_scene).
"""

from pathlib import Path

import pytest

from pipeline import constants as c
from pipeline.visuals import router
from tests.visuals.test_router import paint, prompt, script, timings_for


def test_acceptance(tmp_path: Path) -> None:
    percent = {"kind": "percent", "label": "still unexplored", "value": "95%"}
    s = script(2, [10, 10], 2, [prompt(), {"overlay": percent}])
    timings = timings_for(s)
    paint(tmp_path, 1)
    [shot] = router.plan_shots(s, timings, tmp_path)
    [reveal] = shot.reveals
    assert reveal.end == pytest.approx(timings[-1].end + c.SCENE_TAIL_S), "the last scene's overlay end"
