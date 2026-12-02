"""render_one wires the paintings (task p3c-router-paint, milestone M1 re-render).

render_one reads the script's paintings from IMAGES_DIR/<script id> (relative to the working
directory, like FONTS_DIR), gets the shots from router.plan_shots and passes that same list to
compose as `shots`. build_scenes_ass gets `painted=bool(shots)`, so paintings and flat sets never
mix. The voice levels step is gone with the host.

The heavy acceptance renders sample-65s and paint-demo with their committed paintings, checks QA and
the render budget, and writes frames for visual QA to out/frames/: golden frames, a strip of
GOLDEN_STRIP_FRAMES frames GOLDEN_STRIP_STEP_S apart across the first picture change, and as many
consecutive full-resolution frames from the middle of the first shot.
"""

import subprocess
import time
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants, render_one
from pipeline.render import compose
from pipeline.schema import Script, WordTiming
from pipeline.visuals import router
from tests.media import FRAMES_DIR, duration, extract_frames
from tests.test_render_one import SAMPLE, Fakes, fakes  # noqa: F401  (fakes is a fixture)

ROOT = Path(__file__).resolve().parent
PAINT_DEMO = ROOT / "fixtures" / "scripts" / "paint-demo.json"
SCENES_TEXT = "[Script Info]\n; scenes\n"


class Recorder:
    """Stand-ins for router.plan_shots and router.build_scenes_ass that log their calls into `fakes`."""

    def __init__(self, fakes: Fakes, shots: list[Any]) -> None:  # noqa: F811
        self.fakes, self.shots = fakes, shots
        self.images: list[Path] = []
        self.painted: list[bool] = []
        self.timings: list[list[WordTiming]] = []

    def plan_shots(self, script: Script, timings: list[WordTiming], images: Path) -> list[Any]:
        self.images.append(Path(images))
        self.fakes.calls.append(("shots", (script,)))
        return self.shots

    def build_scenes_ass(self, script: Script, timings: list[WordTiming], *, painted: bool) -> str:
        self.painted.append(painted)
        self.timings.append(timings)
        self.fakes.calls.append(("scenes", (script,)))
        return SCENES_TEXT


@pytest.mark.parametrize("shots", [[], ["shot one", "shot two"]], ids=["fallback", "painted"])
def test_plans_shots_from_the_images_folder_and_passes_them_to_compose(
    fakes: Fakes,  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    shots: list[Any],
) -> None:
    recorder = Recorder(fakes, shots)
    monkeypatch.setattr(router, "plan_shots", recorder.plan_shots)
    monkeypatch.setattr(router, "build_scenes_ass", recorder.build_scenes_ass)
    out = tmp_path / "out"
    render_one.render(SAMPLE, out, tmp_path / "cache")
    script = Script.model_validate_json(SAMPLE.read_text(encoding="utf-8"))
    [images] = recorder.images
    assert images.resolve() == (Path(constants.IMAGES_DIR) / script.id).resolve()
    assert recorder.painted == [bool(shots)], "paintings and flat sets never mix"
    assert [t.word for t in recorder.timings[0]] == script.narration_words()
    scenes = out / "scenes.ass"
    assert scenes.read_text(encoding="utf-8") == SCENES_TEXT
    assert fakes.compose_kwargs.get("scenes") == scenes
    if shots:
        assert fakes.compose_kwargs.get("shots") is shots, "compose gets the router's shots as they are"
    else:
        assert not fakes.compose_kwargs.get("shots"), "no shots: compose runs as before"
    steps = fakes.steps()
    assert steps.index("align") < steps.index("shots") < steps.index("compose")
    assert steps.index("align") < steps.index("scenes") < steps.index("compose")


def strip_and_steps(video: Path, prefix: str, change: float, middle: float) -> None:
    n, step = constants.GOLDEN_STRIP_FRAMES, constants.GOLDEN_STRIP_STEP_S
    start = max(0.0, change - step * n / 2)
    extract_frames(video, f"{prefix}-strip", tuple(round(start + k * step, 2) for k in range(n)))
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{middle:.2f}", "-i", str(video),
         "-frames:v", str(n), str(FRAMES_DIR / f"{prefix}-step-%02d.png")],
        check=True,
    )


@pytest.mark.heavy
@pytest.mark.parametrize("script_path", [SAMPLE, PAINT_DEMO], ids=["sample-65s", "paint-demo"])
def test_acceptance(script_path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT.parent)  # IMAGES_DIR is relative to the repo root, as in render.yml
    real_compose, real_plan = compose.compose, router.plan_shots
    spent: list[float] = []
    planned: list[list[router.Shot]] = []

    def timed(*args: Any, **kwargs: Any) -> Path:
        began = time.monotonic()
        result = real_compose(*args, **kwargs)
        spent.append(time.monotonic() - began)
        return result

    def plan(*args: Any, **kwargs: Any) -> list[router.Shot]:
        planned.append(real_plan(*args, **kwargs))
        return planned[-1]

    monkeypatch.setattr(compose, "compose", timed)
    monkeypatch.setattr(router, "plan_shots", plan)
    out = tmp_path / "out"
    report = render_one.render(script_path, out, ROOT.parent / render_one.DEFAULT_CACHE_DIR)
    assert report.passed, report.failures
    [shots] = planned
    assert len(shots) >= constants.IMAGES_PER_VIDEO[0], "the committed paintings are used"
    assert spent and spent[0] < constants.RENDER_BUDGET_S, f"compose took {spent[0]:.0f} s"
    video = out / "final.mp4"
    prefix = script_path.stem
    end = duration(video) - constants.GOLDEN_END_OFFSET_S
    extract_frames(video, f"{prefix}-golden", (*constants.GOLDEN_FRAME_TIMES_S, end))
    strip_and_steps(video, prefix, shots[1].start, shots[1].start / 2)
