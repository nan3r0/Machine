"""Art overlays as libass events (task p3c-overlays).

Behaviour only: timing, count-up, shown text, placement, fit by widths measured from the font,
escaping and the palette argument. The look (halo, fades) is for visual QA.
"""

import re

import pytest

from pipeline import constants as c
from pipeline.visuals import overlays
from pipeline.visuals.ass_kit import ass_colour
from tests.visuals.ass_parse import Event, events, move, pos, shown_text
from tests.visuals.font_widths import drawn_px

START, END = 10.0, 16.0


def number_value(kind: str, text: str) -> int:
    """The number a shown text stands for: "3,219" -> 3219, "$40" -> 40, "1:12" -> 72, "95%" -> 95."""
    if kind == "timer":
        minutes, seconds = text.split(":")
        return int(minutes) * 60 + int(seconds)
    return int(re.sub(r"\D", "", text))


def font_size(e: Event) -> int:
    found = re.findall(r"\\fs(\d+)", e.text)
    assert found, f"font size must be set inline: {e.text[:60]!r}"
    return int(found[-1])


def centre(e: Event) -> tuple[float, float]:
    found = pos(e.text)
    assert found, f"no \\pos or \\move: {e.text[:60]!r}"
    return found


def count(kind: str, value: str, size: int = c.OVERLAY_NUM_FONT_SIZE) -> list[Event]:
    return events(overlays.count_up_events(kind, value, START, END, pos=c.OVERLAY_NUM_POS,
                                           font_size=size))


def split(evs: list[Event], label: str) -> tuple[list[Event], list[Event]]:
    labels = [e for e in evs if shown_text(e.text) == label]
    return [e for e in evs if e not in labels], labels


def fits_safe_width(text: str, x: float, size: int) -> bool:
    half = drawn_px(text, size) / 2
    return c.SAFE_LEFT_PX <= x - half and x + half <= c.SAFE_RIGHT_PX


@pytest.mark.parametrize(("kind", "value", "last", "pattern"), [
    ("counter", "3219", "3,219", r"[\d,]+"),
    ("counter", "$40", "$40", r"\$[\d,]+"),
    ("counter", "224 m", "224 m", r"[\d,]+ m"),
    ("timer", "72", "1:12", r"\d+:\d\d"),
    ("percent", "95%", "95%", r"\d+%"),
])
def test_count_up_never_goes_down_and_ends_on_the_value(kind: str, value: str, last: str,
                                                        pattern: str) -> None:
    evs = sorted(count(kind, value), key=lambda e: e.start)
    shown = [shown_text(e.text) for e in evs]
    assert all(re.fullmatch(pattern, s) for s in shown), shown
    numbers = [number_value(kind, s) for s in shown]
    assert numbers == sorted(numbers), "shown numbers never go down"
    assert shown[-1] == last and numbers[0] < numbers[-1]
    assert 2 <= len(evs) <= c.COUNTER_STEPS
    assert evs[-1].end == pytest.approx(END, abs=0.02), "the last step holds to the end"


def test_count_up_steps_do_not_overlap_and_take_the_counter_time() -> None:
    evs = sorted(count("counter", "500"), key=lambda e: e.start)
    assert evs[0].start == pytest.approx(START, abs=0.02)
    for a, b in zip(evs, evs[1:], strict=False):
        assert a.end <= b.start + 0.011, "one number on screen at a time"
    assert evs[-1].start <= START + c.COUNTER_STEPS * c.COUNTER_STEP_S + 0.02


def test_count_up_uses_the_palette_and_position() -> None:
    palette = overlays.Palette(number="112233", label="445566", halo="778899")
    evs = events(overlays.count_up_events("percent", "40%", START, END, pos=(300, 900), font_size=120,
                                          palette=palette))
    for e in evs:
        assert ass_colour("112233") in e.text
        x, y = centre(e)
        assert x == pytest.approx(300, abs=1) and abs(y - 900) <= c.OVERLAY_DRIFT_PX
        assert font_size(e) == 120


def test_number_keeps_its_size_when_it_fits_and_shrinks_when_it_does_not() -> None:
    assert {font_size(e) for e in count("counter", "3219")} == {c.OVERLAY_NUM_FONT_SIZE}
    for e in count("counter", "999999999"):
        assert font_size(e) < c.OVERLAY_NUM_FONT_SIZE
        assert fits_safe_width(shown_text(e.text), centre(e)[0], font_size(e))


@pytest.mark.parametrize("kind,value", [("counter", "3219"), ("timer", "72"), ("percent", "95%")])
def test_overlay_inside_the_scene_at_the_top_zone(kind: str, value: str) -> None:
    label = "kilometres apart"
    numbers, labels = split(events(overlays.overlay_events(kind, label, value, START, END)), label)
    assert len(labels) == 1 and numbers
    for e in numbers + labels:
        assert START <= e.start < e.end <= END + 0.01
    assert min(e.start for e in numbers) == pytest.approx(START + c.OVERLAY_DELAY_S, abs=0.02)
    for e, (x0, y0) in [(n, c.OVERLAY_NUM_POS) for n in numbers] + [(labels[0], c.OVERLAY_LABEL_POS)]:
        x, y = centre(e)
        assert x == pytest.approx(x0, abs=1)
        assert abs(y - y0) <= c.OVERLAY_DRIFT_PX
        path = move(e.text)
        if path:
            assert path[3] <= path[1], "drifts up, never down"
            assert abs(path[3] - y0) <= c.OVERLAY_DRIFT_PX
    assert font_size(labels[0]) == c.OVERLAY_LABEL_FONT_SIZE
    assert ass_colour(c.OVERLAY_NUM_RGB) in numbers[0].text
    assert ass_colour(c.OVERLAY_LABEL_RGB) in labels[0].text


def test_widest_label_at_the_cap_fits_the_safe_width() -> None:
    label = "W" * c.VISUAL_LABEL_MAX_CHARS  # W is Montserrat Bold's widest capital
    _, labels = split(events(overlays.overlay_events("counter", label, "60", START, END)), label)
    (e,) = labels
    assert fits_safe_width(label, centre(e)[0], font_size(e))


@pytest.mark.parametrize("label", ["a {\\b1} b", "x\\Ny", "50 } {\\fs300}", "brace \\{ test"])
def test_model_text_never_becomes_an_override_tag(label: str) -> None:
    evs = events(overlays.overlay_events("counter", label, "60", START, END))
    _, labels = split(evs, label)
    assert len(labels) == 1, "the label shows exactly as given"
    assert font_size(labels[0]) <= c.OVERLAY_LABEL_FONT_SIZE


def test_unknown_kind_is_refused() -> None:
    with pytest.raises(ValueError):
        overlays.overlay_events("ring", "x", "50%", START, END)


def test_same_input_gives_the_same_events() -> None:
    args = ("percent", "still unexplored", "95%", START, END)
    assert overlays.overlay_events(*args) == overlays.overlay_events(*args)


def test_acceptance() -> None:
    """Each kind of sample-65s and paint-demo draws a counted number and one label in its scene."""
    for kind, label, value, last in [("counter", "kilometres apart", "3219", "3,219"),
                                     ("percent", "still unexplored", "95%", "95%"),
                                     ("counter", "the longest trail", "224 m", "224 m"),
                                     ("timer", "how long it lasted", "72", "1:12")]:
        numbers, labels = split(events(overlays.overlay_events(kind, label, value, START, END)), label)
        assert len(labels) == 1
        final = max(numbers, key=lambda e: e.start)
        assert shown_text(final.text) == last
        assert all(START <= e.start and e.end <= END + 0.01 for e in numbers + labels)
