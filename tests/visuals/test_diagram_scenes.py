"""The big statement and labels as written (task p3c-diagram-scenes; owner decisions 2026-12-03 after
the M1b visual QA of render run 47031673688, plan in .harness/handoffs/p3c-diagram-fixes-plan.md).

Contract for pipeline/visuals/diagram.py:
- big_statement_events(text, start, end): a scene's on_screen_text large and centred in DIAGRAM_AREA,
  for a scene with no diagram (5a). [] for blank text. Events inside [start, end], on a layer above
  BACKGROUND_LAYER, no drawings. At most DIAGRAM_BIG_STATEMENT_LINES lines, one ass_kit text event
  each, centred (no `\\an` or `\\an5`) on the middle of DIAGRAM_AREA's x, each line between the
  area's left and right by widths measured from the font and wholly inside the area's top and bottom;
  the block of lines is centred on the area's middle y. Size DIAGRAM_BIG_STATEMENT_FONT_SIZE, shrunk
  to fit, never under DIAGRAM_BIG_STATEMENT_MIN_PX, the same for every line. Otherwise the rules of
  statement_events: shown as written, escaped through ass_kit, the last shown word in
  DIAGRAM_ACCENT_RGB, lines break between words, whitespace runs collapse, text that still does not
  fit is cut to the longest run of leading words and ends in "...". Deterministic.
- Labels show as written, never upper-cased (5c: "m a minute" stays lowercase). Values and their
  suffixes show as written too.
"""

import re

import pytest

from pipeline import constants as c
from pipeline.visuals import diagram
from pipeline.visuals.ass_kit import ass_colour
from tests.visuals.ass_parse import Event, drawing, events, shown_text, visible
from tests.visuals.test_diagram import (
    AREA_B,
    AREA_L,
    AREA_R,
    AREA_T,
    CASES,
    DEMO,
    END,
    IDS,
    SETTLED,
    START,
    anchor_at,
    draw,
    font_size,
    items,
    shown,
    text_span,
    texts,
)


def big(text: str) -> list[Event]:
    lines = diagram.big_statement_events(text, START, END)
    assert all(not any(ord(ch) < 0x20 for ch in line) for line in lines), "control byte reaches libass"
    return sorted(events(lines), key=lambda e: anchor_at(e, e.start)[1])


def check_big_lines(evs: list[Event]) -> None:
    assert 1 <= len(evs) <= c.DIAGRAM_BIG_STATEMENT_LINES
    assert len({font_size(e) for e in evs}) == 1, "one size for every line"
    for e in evs:
        assert START - 0.01 <= e.start <= e.end <= END + 0.01
        assert e.layer > diagram.BACKGROUND_LAYER and drawing(e.text) is None
        assert set(re.findall(r"\\an(\d)", e.text)) <= {"5"}, "lines are centred"
        assert c.DIAGRAM_BIG_STATEMENT_MIN_PX <= font_size(e) <= c.DIAGRAM_BIG_STATEMENT_FONT_SIZE
        for t in (e.start, e.end):
            left, right = text_span(e, t)
            assert AREA_L <= left and right <= AREA_R, shown_text(e.text)
            assert left + right == pytest.approx(AREA_L + AREA_R, abs=2), "centred on the area"
            y = anchor_at(e, t)[1]
            assert AREA_T <= y - font_size(e) / 2 and y + font_size(e) / 2 <= AREA_B, "inside the area"
    ys = [anchor_at(e, e.start)[1] for e in evs]
    assert (ys[0] + ys[-1]) / 2 == pytest.approx((AREA_T + AREA_B) / 2, abs=2), "centred in the area"
    for a, b in zip(ys, ys[1:], strict=False):
        assert b - a >= font_size(evs[0]), "lines do not overlap"


@pytest.mark.parametrize("text", ["Racetrack Playa", "Just ice", "Wind? Magnets? Pranks?",
                                  "2013: cameras on the playa", "Éclair à 3 h, naïve café",
                                  "The stones slid on thin sheets of ice"])
def test_big_statement_shows_as_written_in_the_area(text: str) -> None:
    evs = big(text)
    check_big_lines(evs)
    assert " ".join(shown_text(e.text) for e in evs) == text
    assert f"\\1c{ass_colour(c.DIAGRAM_ACCENT_RGB)}" in evs[-1].text, "the last word is in the accent"
    assert all(f"\\1c{ass_colour(c.DIAGRAM_ACCENT_RGB)}" not in e.text for e in evs[:-1])


def test_short_big_statement_keeps_its_size_on_one_line() -> None:
    (e,) = big("Just ice")
    assert font_size(e) == c.DIAGRAM_BIG_STATEMENT_FONT_SIZE


def test_big_statement_is_larger_than_the_top_line() -> None:
    assert c.DIAGRAM_BIG_STATEMENT_MIN_PX >= c.DIAGRAM_STATEMENT_FONT_SIZE
    assert c.DIAGRAM_BIG_STATEMENT_LINES > c.DIAGRAM_STATEMENT_LINES


@pytest.mark.parametrize("text", ["Rocks slid 224 m across the dry lake bed",
                                  "Wandering Mountains Without Wheels Or Me"])
def test_statement_at_the_cap_shows_whole(text: str) -> None:
    assert len(text) <= c.ON_SCREEN_TEXT_MAX_CHARS
    evs = big(text)
    check_big_lines(evs)
    assert " ".join(shown_text(e.text) for e in evs) == text, "nothing cut at the cap"


@pytest.mark.parametrize("text", [" ".join(["Wandering"] * 40), "W" * 90, "Mud " + "W" * 60 + " end"])
def test_too_long_big_statement_is_cut_at_a_word_and_ends_in_dots(text: str) -> None:
    evs = big(text)
    check_big_lines(evs)
    assert all(font_size(e) == c.DIAGRAM_BIG_STATEMENT_MIN_PX for e in evs), "shrinks to the floor first"
    shown_all = " ".join(shown_text(e.text) for e in evs)
    assert shown_all.endswith("...")
    kept = shown_all[:-3].replace(" ", "")
    assert kept and text.replace(" ", "").startswith(kept), "leading words, in order"


def test_big_statement_whitespace_collapses() -> None:
    evs = big("  Thin \t ice\n forms  ")
    check_big_lines(evs)
    assert " ".join(shown_text(e.text) for e in evs) == "Thin ice forms"


@pytest.mark.parametrize("text", ["", "   "])
def test_blank_big_statement_draws_nothing(text: str) -> None:
    assert diagram.big_statement_events(text, START, END) == []


@pytest.mark.parametrize("text", ["a {\\b1} b", "x\\Ny", "50 } {\\fs300}", "brace \\{ test"])
def test_model_text_never_becomes_an_override_tag(text: str) -> None:
    evs = big(text)
    assert " ".join(shown_text(e.text) for e in evs) == " ".join(text.split())
    assert all(font_size(e) <= c.DIAGRAM_BIG_STATEMENT_FONT_SIZE for e in evs)


def test_big_statement_is_deterministic() -> None:
    args = ("Wind? Magnets? Pranks?", START, END)
    assert diagram.big_statement_events(*args) == diagram.big_statement_events(*args)


# --- labels as written -----------------------------------------------------------------------------

@pytest.mark.parametrize(("kind", "its"), CASES, ids=IDS)
def test_labels_show_as_written(kind: str, its: list[dict[str, str]]) -> None:
    now = visible(draw(kind, its), SETTLED)
    for item in its:
        assert shown(now, item["label"]), f"{item['label']!r} as written"
        if item["label"] != item["label"].upper():
            assert not shown(now, item["label"].upper()), "no capitals"


def test_units_keep_their_case() -> None:
    now = visible(draw("compare", items(("Slowest, m a minute", "2 km"), ("Fastest, m a minute", "5 km"))),
                  SETTLED)
    words = " ".join(shown_text(e.text) for e in texts(now))
    assert "m a minute" in words and "M A MINUTE" not in words
    assert "5 km" in words and "KM" not in words


def test_acceptance() -> None:
    """A keyless scene's statement fills the area; diagram-demo's labels keep their written case."""
    check_big_lines(big("Racetrack Playa"))
    test_units_keep_their_case()
    for data in [s["visual"]["data"] for s in DEMO["scenes"] if s["visual"]["data"]]:
        test_labels_show_as_written(data["diagram"], data["items"])
