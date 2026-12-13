"""Locked tests of build_toon_ass in pipeline/render/captions_ass.py (task p3g-compose-toon): plain toon
captions, the spike's plain_captions at e2c22e7. The events match tests/visuals/toon/toon_kit.captions,
which the locked checks tests use as the toon captions, so the two cannot drift.
"""

import pytest

from pipeline import constants as c
from pipeline.render.captions_ass import BLACK, HIGHLIGHT, STYLE_NAME, build_ass, build_toon_ass
from pipeline.schema import WordTiming
from tests.visuals.toon.toon_kit import captions, dry, script


def ass_colour(hex6: str) -> str:
    return f"&H00{hex6[4:6]}{hex6[2:4]}{hex6[0:2]}"


def events(ass: str) -> list[str]:
    return [ln for ln in ass.splitlines() if ln.startswith("Dialogue:")]


def style(ass: str) -> list[str]:
    (line,) = [ln for ln in ass.splitlines() if ln.startswith("Style:")]
    return line.removeprefix("Style: ").split(",")


@pytest.mark.parametrize("name", ["sample-65s", "paint-demo"])
def test_events_match_the_kit_captions_but_the_highlight(name: str) -> None:
    toon = build_toon_ass(dry(script(name))[0])
    accent = ass_colour(c.TOON_RGB["accent"])
    assert HIGHLIGHT not in toon
    assert events(toon.replace(accent, HIGHLIGHT)) == events(captions(name))


def test_the_style_is_plain_outlined_words() -> None:
    timings = [WordTiming(word="Bloop", start=0.0, end=0.4)]
    toon, plain = style(build_toon_ass(timings)), style(build_ass(timings))
    text, bg = ass_colour(c.TOON_RGB["text"]), ass_colour(c.TOON_RGB["bg"])
    assert toon[3:7] == [text, text, bg, BLACK]
    assert toon[16:18] == [str(c.TOON_CAP_BORD), "0"]
    assert toon[0] == STYLE_NAME
    assert toon[:3] + toon[7:16] + toon[18:] == plain[:3] + plain[7:16] + plain[18:]


def test_every_caption_sits_at_the_toon_y() -> None:
    toon = build_toon_ass(dry(script("sample-65s"))[0])
    assert all(f",{c.TOON_CAPTION_Y})" in e for e in events(toon))


@pytest.mark.parametrize("args", [([], 3), ([WordTiming(word="a", start=0.0, end=0.1)], 0)])
def test_bad_input_raises_as_build_ass(args: tuple[list[WordTiming], int]) -> None:
    with pytest.raises(ValueError):
        build_toon_ass(*args)
