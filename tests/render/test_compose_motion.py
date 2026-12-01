"""compose draws the motion layers and the O2 fog reveal over painted shots (task p3c-compose-motion).

All heavy (FFmpeg, CI only). Each layer is checked against the same render with no layer, so the
camera's own motion cancels out. Contract details are in test_compose_stills.py and in the
docstrings of router.Shot and router.Reveal; the layer numbers are in constants.py.
"""

import time
from pathlib import Path

import pytest

from pipeline import constants as c
from pipeline.render import compose
from pipeline.visuals import ass_kit
from pipeline.visuals.router import Reveal, Shot
from tests.media import duration, write_captions
from tests.render.stills_kit import make_painting, near, pixel, row
from tests.wavs import write_wav

ROOT = Path(__file__).resolve().parents[2]
PAINT_DEMO_IMAGES = ROOT / c.IMAGES_DIR / "paint-demo"
GREY = "808080"
pytestmark = pytest.mark.heavy


def render(tmp_path: Path, name: str, shots: list[Shot], voice_s: float, scenes: Path | None = None) -> Path:
    folder = tmp_path / name
    folder.mkdir()
    voice = write_wav(folder / "voice.wav", voice_s, c.VOICE_SAMPLE_RATE)
    captions = write_captions(folder / "captions.ass")
    return compose.compose(voice, captions, folder / "o.mp4", Path(c.FONTS_DIR), folder / "log.txt",
                           scenes=scenes, shots=shots)


def diff(a: bytes, b: bytes) -> float:
    return sum(abs(x - y) for x, y in zip(a, b, strict=True)) / len(a)


def still(image: Path, motion: str | None, reveals: tuple[Reveal, ...] = ()) -> Shot:
    return Shot(image=image, start=0.0, camera="still", motion=motion,
                zoom=(c.CHAIN_OPEN_ZOOM, c.CHAIN_END_ZOOM), reveals=reveals)


def test_every_motion_layer_moves_pixels_the_bare_painting_does_not(tmp_path: Path) -> None:
    image = make_painting(tmp_path / "grid.jpg", GREY, grid=True)
    bare = render(tmp_path, "none", [still(image, None)], 3.0)
    band = 120
    for name in c.MOTION_LAYERS:
        out = render(tmp_path, name, [still(image, name)], 3.0)
        changed = max(diff(row(out, at, y, band), row(bare, at, y, band))
                      for at in (1.0, 2.0) for y in (900, round(c.HEIGHT * 0.8)))
        assert changed > 0.2, f"{name} shows in the frame"
        if name == "ripples":
            top = round(c.HEIGHT * c.RIPPLE_CALM_TOP / 2)
            assert diff(row(out, 1.5, top, band), row(bare, 1.5, top, band)) < 2.0, "calm top"


def test_fog_reveal_closes_on_the_number_and_leaves_with_its_scene(tmp_path: Path) -> None:
    image = make_painting(tmp_path / "grey.jpg", GREY)
    count_s = c.COUNTER_STEPS * c.COUNTER_STEP_S
    reveal = Reveal(share=0.9, start=0.5, end=0.5 + count_s + 1.0)
    out = render(tmp_path, "reveal", [still(image, None, (reveal,))], reveal.end + 1.0)
    corner = (30, 30)
    assert near(pixel(out, 0.3, *corner), GREY), "no fog before the reveal"
    settled = pixel(out, reveal.start + count_s + 0.3, *corner)
    assert max(settled) < 70, f"the fog covers the corner once settled: {settled}"
    assert near(pixel(out, reveal.start + count_s + 0.3, *c.OVERLAY_NUM_POS), GREY), "the number stays clear"
    assert near(pixel(out, reveal.end + 0.5, *corner), GREY), "the fog leaves with its scene"


def test_acceptance(tmp_path: Path) -> None:
    """A 90 s, 8-shot render with every approved layer stays under RENDER_BUDGET_S."""
    voice_s, count = 90.0, 8
    paintings = sorted(PAINT_DEMO_IMAGES.glob("*.jpg"))
    assert len(paintings) >= 6, "the committed paint-demo stills"
    length = voice_s / count
    motions = [*c.MOTION_LAYERS, None, "fog", "ripples"][:count]
    cameras = [c.CAMERA_MOVES[i % len(c.CAMERA_MOVES)] for i in range(count)]
    shots = []
    for i in range(count):
        start = i * length
        reveals = (Reveal(0.95, start + c.OVERLAY_DELAY_S, start + length),) if i == count - 1 else ()
        shots.append(Shot(image=paintings[i % len(paintings)], start=start, camera=cameras[i],
                          motion=motions[i], zoom=(c.CHAIN_OPEN_ZOOM, c.CHAIN_END_ZOOM), reveals=reveals))
    scenes = tmp_path / "scenes.ass"
    lines = [ass_kit.text_event(f"{n:,}", i * length + 0.3, (i + 1) * length, 30, c.OVERLAY_NUM_POS, 210,
                                c.OVERLAY_NUM_RGB) for i in range(count) for n in (60, 3219)]
    scenes.write_text(ass_kit.header() + "\n".join(lines) + "\n", encoding="utf-8")
    began = time.monotonic()
    out = render(tmp_path, "budget", shots, voice_s, scenes)
    seconds = time.monotonic() - began
    print(f"painted compose of {voice_s:g} s with every layer: {seconds:.1f} s, "
          f"{seconds / c.RENDER_BUDGET_S:.2f} of RENDER_BUDGET_S")
    assert seconds < c.RENDER_BUDGET_S
    assert abs(duration(out) - voice_s) <= c.DURATION_MATCH_TOLERANCE_S
