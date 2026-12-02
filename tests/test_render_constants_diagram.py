"""Diagram render constants (p3c-contracts-diagram-render): the G6 palette and the layout invariants."""

import re

from pipeline import constants as c
from tests.visuals.font_widths import drawn_px


def test_palette_is_d3() -> None:
    assert (c.DIAGRAM_BG_RGB, c.DIAGRAM_LINE_RGB, c.DIAGRAM_ACCENT_RGB) == ("12302F", "F1E6CF", "E3A332")
    for rgb in (c.DIAGRAM_BG_RGB, c.DIAGRAM_LINE_RGB, c.DIAGRAM_TEXT_RGB, c.DIAGRAM_ACCENT_RGB):
        assert re.fullmatch(r"[0-9A-F]{6}", rgb)


def test_area_sits_in_the_safe_zone_above_the_captions() -> None:
    left, top, right, bottom = c.DIAGRAM_AREA
    assert c.SAFE_LEFT_PX <= left < right <= c.SAFE_RIGHT_PX
    assert c.SAFE_TOP_PX <= top < bottom
    assert bottom + c.DIAGRAM_OUTLINE_PX <= c.CAPTION_BAND_TOP_PX
    assert bottom - top > 980 - 500, "bigger than the spike's box (G6)"
    assert 0 < c.DIAGRAM_FILL_MIN <= 1


def test_statement_zone_sits_above_the_area_and_holds_its_lines() -> None:
    top, bottom = c.DIAGRAM_STATEMENT_ZONE
    assert c.SAFE_TOP_PX <= top < bottom <= c.DIAGRAM_AREA[1]
    assert c.DIAGRAM_STATEMENT_LINES * c.DIAGRAM_STATEMENT_FONT_SIZE <= bottom - top
    assert 0 < c.DIAGRAM_STATEMENT_MIN_PX <= c.DIAGRAM_STATEMENT_FONT_SIZE
    assert c.DIAGRAM_STATEMENT_MIN_PX >= c.DIAGRAM_LABEL_MIN_PX


def test_widest_label_fits_the_area_above_the_floor() -> None:
    width = c.DIAGRAM_AREA[2] - c.DIAGRAM_AREA[0] - 2 * c.DIAGRAM_OUTLINE_PX
    longest = "W" * c.VISUAL_LABEL_MAX_CHARS
    assert drawn_px(longest, c.DIAGRAM_LABEL_MIN_PX) <= width
    assert c.DIAGRAM_LABEL_MIN_PX < c.DIAGRAM_LABEL_FONT_SIZE


def test_compare_ratio_keeps_the_small_shape() -> None:
    assert c.DIAGRAM_COMPARE_MAX_RATIO > 1
