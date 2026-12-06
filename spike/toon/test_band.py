"""Round 4 regression: word captions never cover art. Run: pytest spike/toon/test_band.py"""

from pathlib import Path

import pytest

from pipeline.render.captions_ass import POS_X, POS_Y, build_ass
from spike.toon import render


def built(spec_name: str) -> tuple[list[render.Scene], str, str, str]:
    spec, script = render.load_spec(spec_name)
    timings, voice_s = render.voice_for(script, Path("."), True)
    starts = render.scene_starts(script, timings)
    windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
    sprite_of = render.sprite_loader(spec["cast"], None, None, [])
    scenes, under, over, _ = render.build(spec, script, timings, windows, sprite_of, set())
    return scenes, under, over, render.band_captions(build_ass(timings))


@pytest.mark.parametrize("spec_name", ["paint-demo.spec.json", "sample-65s.spec.json"])
def test_no_caption_meets_art(spec_name: str) -> None:
    scenes, under, over, captions = built(spec_name)
    render.check_band(scenes, under, over, captions, spec_name)


def test_check_catches_a_caption_on_art() -> None:
    scenes, under, over, captions = built("paint-demo.spec.json")
    raised = captions.replace(f"\\pos({POS_X:g},{POS_Y:g})", f"\\pos({POS_X:g},900)")
    assert raised != captions
    with pytest.raises(AssertionError, match="caption .* meets art"):
        render.check_band(scenes, under, over, raised, "raised")
    with pytest.raises(AssertionError, match="caption .* meets rock"):  # the sprites alone, no ASS art
        render.check_band(scenes, "", "", raised, "raised")


def test_band_captions_have_no_box() -> None:
    _, _, _, captions = built("paint-demo.spec.json")
    assert "\\p1" not in captions
