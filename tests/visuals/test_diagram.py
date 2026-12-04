"""Diagram scenes as libass events (task p3c-diagram, contracts in pipeline/visuals/diagram.py).

Behaviour only: timing, placement inside DIAGRAM_AREA, the count-up, lit cells, compare sizes, step
order and slide-in, fit by widths measured from the font, escaping and determinism. Geometry is read
as the module docstring states. The look (fades, arrow draw-in, easing) is for visual QA.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pipeline import constants as c
from pipeline.visuals import diagram, overlays
from pipeline.visuals.ass_kit import ass_colour
from tests.visuals.ass_parse import Event, drawing, events, move, pos, shown_text, visible
from tests.visuals.font_widths import drawn_px

ROOT = Path(__file__).resolve().parent.parent.parent
DEMO = json.loads((ROOT / "tests" / "fixtures" / "scripts" / "diagram-demo.json").read_text(encoding="utf-8"))
START, END = 10.0, 22.0
SETTLED = END - 0.05
COUNT_DONE = START + c.DIAGRAM_DELAY_S + c.COUNTER_STEPS * c.COUNTER_STEP_S
AREA_L, AREA_T, AREA_R, AREA_B = c.DIAGRAM_AREA
SLACK = c.DIAGRAM_OUTLINE_PX
LONG = "W" * c.VISUAL_LABEL_MAX_CHARS  # W is Montserrat Bold's widest capital


def items(*pairs: tuple[str, str]) -> list[dict[str, str]]:
    return [{"label": label, "value": value} for label, value in pairs]


def draw(kind: str, its: list[dict[str, str]], start: float = START, end: float = END) -> list[Event]:
    return events(diagram.diagram_events(kind, its, start, end))


# --- geometry, read as diagram.py's docstring states ----------------------------------------------

def scales(text: str) -> tuple[float, float]:
    sx = [float(v) for v in re.findall(r"\\fscx(-?\d+(?:\.\d+)?)", text)] or [100.0]
    sy = [float(v) for v in re.findall(r"\\fscy(-?\d+(?:\.\d+)?)", text)] or [100.0]
    return max(sx) / 100, max(sy) / 100


def origins(text: str) -> list[tuple[float, float]]:
    path = move(text)
    if path:
        return [(path[0], path[1]), (path[2], path[3])]
    return [pos(text) or (0.0, 0.0)]


def bbox(e: Event, t: float | None = None) -> tuple[float, float, float, float]:
    """(left, top, right, bottom) of a drawing at time t, or over its whole event when t is None."""
    path = drawing(e.text)
    assert path, f"not a drawing: {e.text[:60]!r}"
    numbers = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", path)]
    xs, ys = numbers[0::2], numbers[1::2]
    sx, sy = scales(e.text)
    points = origins(e.text) if t is None else [anchor_at(e, t)]
    ox, oy = [o[0] for o in points], [o[1] for o in points]
    return (min(ox) + min(xs) * sx, min(oy) + min(ys) * sy, max(ox) + max(xs) * sx, max(oy) + max(ys) * sy)


def centre_of(box: tuple[float, float, float, float]) -> tuple[float, float]:
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def area(box: tuple[float, float, float, float]) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])


def is_accent(e: Event) -> bool:
    return (drawing(e.text) is not None and f"\\1c{ass_colour(c.DIAGRAM_ACCENT_RGB)}" in e.text
            and "\\1a&HFF&" not in e.text)


def drawings(evs: list[Event]) -> list[Event]:
    return [e for e in evs if drawing(e.text) is not None]


def texts(evs: list[Event]) -> list[Event]:
    return [e for e in evs if drawing(e.text) is None]


def anchor_at(e: Event, t: float) -> tuple[float, float]:
    """Where an event's `\\pos` point is at time t, following `\\move(x1,y1,x2,y2[,t1,t2])`."""
    found = re.search(r"\\move\(([^)]*)\)", e.text)
    if not found:
        return pos(e.text) or (0.0, 0.0)
    v = [float(x) for x in found.group(1).split(",")]
    t1, t2 = (v[4] / 1000, v[5] / 1000) if len(v) == 6 else (0.0, e.end - e.start)
    u = 1.0 if t2 <= t1 else min(max((t - e.start - t1) / (t2 - t1), 0.0), 1.0)
    return v[0] + (v[2] - v[0]) * u, v[1] + (v[3] - v[1]) * u


def font_size(e: Event) -> int:
    found = re.findall(r"\\fs(\d+)", e.text)
    assert found, f"font size must be set inline: {e.text[:60]!r}"
    return int(found[-1])


def text_span(e: Event, t: float) -> tuple[float, float]:
    """(left, right) of a text event at time t, by its alignment and the measured width."""
    x, _ = anchor_at(e, t)
    an = re.findall(r"\\an(\d)", e.text)
    align = int(an[-1]) if an else 5
    width = drawn_px(shown_text(e.text), font_size(e))
    left = {1: x, 4: x, 7: x, 3: x - width, 6: x - width, 9: x - width}.get(align, x - width / 2)
    return left, left + width


def shown(evs: list[Event], text: str) -> list[Event]:
    return [e for e in texts(evs) if shown_text(e.text) == text]


def labelled(evs: list[Event], label: str) -> list[Event]:
    """Events showing `label` as written or in capitals. The case is pinned in
    tests/visuals/test_diagram_scenes.py (owner 2026-12-03: as written, so units keep their case)."""
    return [e for e in texts(evs) if shown_text(e.text) in (label, label.upper())]


def number_value(text: str) -> float:
    return float(re.sub(r"[^\d.]", "", text))


# --- every kind ------------------------------------------------------------------------------------

CASES = [
    ("counter", items(("Heaviest stone, kg", "300"))),
    ("counter", items(("Miles of trail", "3219"))),
    ("percent", items(("Slowest / fastest speed", "40%"))),
    ("compare", items(("Slowest, m a minute", "2"), ("Fastest, m a minute", "5"))),
    ("steps", items(("Wind?", ""), ("Magnets?", ""), ("Pranks?", ""))),
    ("steps", items(("Thin ice forms", "1938"), ("Sun breaks it", "1945"))),
]
IDS = [f"{k}-{n}" for n, (k, _) in enumerate(CASES)]


@pytest.mark.parametrize(("kind", "its"), CASES, ids=IDS)
def test_events_lie_inside_the_scene_and_the_area(kind: str, its: list[dict[str, str]]) -> None:
    lines = diagram.diagram_events(kind, its, START, END)
    assert all(not any(ord(ch) < 0x20 for ch in line) for line in lines), "control byte reaches libass"
    evs = events(lines)
    assert drawings(evs) and texts(evs)
    for e in evs:
        assert START - 0.01 <= e.start <= e.end <= END + 0.01, e
        assert e.layer > diagram.BACKGROUND_LAYER
    for e in drawings(evs):
        assert "\\org" not in e.text and not re.search(r"\\fr[xyz]?-?\d", e.text)
        assert set(re.findall(r"\\an(\d)", e.text)) <= {"7"}, "drawings use absolute coordinates"
        left, top, right, bottom = bbox(e)
        assert AREA_L - SLACK <= left and right <= AREA_R + SLACK, (kind, e.text[:80])
        assert AREA_T - SLACK <= top and bottom <= AREA_B + SLACK, (kind, e.text[:80])
    for e in texts(evs):
        for t in (e.start, e.end):
            left, right = text_span(e, t)
            assert c.SAFE_LEFT_PX <= left and right <= c.SAFE_RIGHT_PX, shown_text(e.text)
            assert AREA_T <= anchor_at(e, t)[1] <= AREA_B, shown_text(e.text)


@pytest.mark.parametrize(("kind", "its"), CASES, ids=IDS)
def test_settled_diagram_fills_the_area(kind: str, its: list[dict[str, str]]) -> None:
    boxes = [bbox(e, SETTLED) for e in drawings(visible(draw(kind, its), SETTLED))]
    assert boxes
    height = max(b[3] for b in boxes) - min(b[1] for b in boxes)
    assert height >= c.DIAGRAM_FILL_MIN * (AREA_B - AREA_T), f"{kind} uses {height:.0f} px of the area"


@pytest.mark.parametrize(("kind", "its"), CASES, ids=IDS)
def test_labels_and_values_show(kind: str, its: list[dict[str, str]]) -> None:
    evs = draw(kind, its)
    for item in its:
        assert labelled(visible(evs, SETTLED), item["label"]), item["label"]
    if kind == "steps":
        for item in its:
            if item["value"]:
                assert shown(visible(evs, SETTLED), item["value"]), item["value"]


@pytest.mark.parametrize(("kind", "its"), CASES, ids=IDS)
def test_same_input_gives_the_same_events(kind: str, its: list[dict[str, str]]) -> None:
    assert diagram.diagram_events(kind, its, START, END) == diagram.diagram_events(kind, its, START, END)


@pytest.mark.parametrize(("kind", "its"), CASES, ids=IDS)
def test_a_short_scene_stays_inside_its_window(kind: str, its: list[dict[str, str]]) -> None:
    for e in draw(kind, its, START, START + 1.0):
        assert START - 0.01 <= e.start <= e.end <= START + 1.01


@pytest.mark.parametrize(("kind", "its"), [
    ("title", items(("Just ice", ""))),
    ("counter", items(("a", "1"), ("b", "2"))),
    ("compare", items(("a", "1"))),
    ("steps", items(("a", ""))),
    ("steps", items(*[(str(n), "") for n in range(c.VISUAL_ITEMS_MAX + 1)])),
])
def test_unknown_kind_or_wrong_item_count_is_refused(kind: str, its: list[dict[str, str]]) -> None:
    with pytest.raises(ValueError):
        diagram.diagram_events(kind, its, START, END)


def test_background_covers_the_frame_under_everything() -> None:
    evs = events(diagram.background_events(3.0, 40.0))
    assert evs and all(e.layer == diagram.BACKGROUND_LAYER for e in evs)
    assert min(e.start for e in evs) == pytest.approx(3.0, abs=0.01)
    assert max(e.end for e in evs) == pytest.approx(40.0, abs=0.01)
    cover = [e for e in evs if f"\\1c{ass_colour(c.DIAGRAM_BG_RGB)}" in e.text]
    assert cover, "drawn in DIAGRAM_BG_RGB"
    left, top, right, bottom = bbox(cover[0])
    assert left <= 0 and top <= 0 and right >= c.WIDTH and bottom >= c.HEIGHT
    assert not any(is_accent(e) for e in evs)


# --- count-up --------------------------------------------------------------------------------------

def test_numbers_count_up_through_overlays_with_the_diagram_palette(monkeypatch: pytest.MonkeyPatch) -> None:
    real = overlays.count_up_events
    calls: list[tuple[Any, ...]] = []

    def spy(kind: str, value: str, start: float, end: float, **kwargs: Any) -> list[str]:
        calls.append((kind, value, start, end, kwargs.get("palette")))
        return real(kind, value, start, end, **kwargs)

    monkeypatch.setattr(overlays, "count_up_events", spy)
    expected = {"counter": [("counter", "300")], "percent": [("percent", "40%")],
                "compare": [("counter", "2"), ("counter", "5")], "steps": []}
    for kind, its in CASES[0], CASES[2], CASES[3], CASES[4]:
        calls.clear()
        diagram.diagram_events(kind, its, START, END)
        assert [call[:2] for call in calls] == expected[kind], kind
        for _, _, start, end, palette in calls:
            assert start == pytest.approx(START + c.DIAGRAM_DELAY_S, abs=0.02) and end <= END + 0.01
            assert palette == diagram.DIAGRAM_PALETTE
    assert diagram.DIAGRAM_PALETTE == overlays.Palette(c.DIAGRAM_ACCENT_RGB, c.DIAGRAM_TEXT_RGB,
                                                       c.DIAGRAM_BG_RGB)


@pytest.mark.parametrize(("value", "last"), [("300", "300"), ("3219", "3,219"), ("$40", "$40"),
                                             ("224 m", "224 m"), ("1,200 kg", "1,200 kg")])
def test_counter_never_goes_down_and_ends_on_the_value(value: str, last: str) -> None:
    evs = draw("counter", items(("Heaviest stone, kg", value)))
    label = labelled(evs, "Heaviest stone, kg")
    numbers = sorted((e for e in texts(evs) if e not in label), key=lambda e: e.start)
    values = [number_value(shown_text(e.text)) for e in numbers]
    assert values == sorted(values), "shown values never go down"
    assert shown_text(visible(numbers, SETTLED)[-1].text) == last


# --- percent ---------------------------------------------------------------------------------------

def lit_cells(evs: list[Event], t: float) -> int:
    return sum(len(re.findall(r"\bm\b", drawing(e.text) or "")) for e in visible(evs, t) if is_accent(e))


@pytest.mark.parametrize("value", [0, 1, 40, 99, 100])
def test_percent_lights_exactly_round_value_cells_in_order(value: int) -> None:
    evs = draw("percent", items(("Still unexplored", f"{value}%")))
    assert lit_cells(evs, SETTLED) == value
    if value >= 2:
        assert 0 < lit_cells(evs, START + c.DIAGRAM_DELAY_S + c.COUNTER_STEPS * c.COUNTER_STEP_S / 2) < value


# --- compare ---------------------------------------------------------------------------------------

def compare_areas(its: list[dict[str, str]]) -> list[float]:
    """Settled areas of the two accent shapes, item 0's first: top to bottom when stacked, else left
    to right."""
    evs = draw("compare", its)
    now = visible(evs, SETTLED)
    for item in its:
        assert labelled(now, item["label"]), item["label"]
    shapes = [bbox(e, SETTLED) for e in now if is_accent(e)]
    assert len(shapes) == 2, "one accent shape per item"
    (a, b) = shapes
    stacked = a[3] <= b[1] or b[3] <= a[1]
    shapes.sort(key=lambda box: box[1] if stacked else box[0])
    return [area(box) for box in shapes]


@pytest.mark.parametrize(("small", "big", "ratio"), [
    ("2", "5", 2.5), ("5", "2", 2.5), ("1,200 kg", "3,000 kg", 2.5), ("$3.5", "$7", 2.0),
    ("1", "1000", c.DIAGRAM_COMPARE_MAX_RATIO), ("0", "7", c.DIAGRAM_COMPARE_MAX_RATIO),
    ("4", "4", 1.0), ("0", "0", 1.0),
])
def test_compare_areas_follow_the_values_with_a_capped_ratio(small: str, big: str, ratio: float) -> None:
    a, b = compare_areas(items(("First thing", small), ("Second thing", big)))
    larger_first = number_value(small) > number_value(big)
    measured = a / b if larger_first else b / a
    assert measured == pytest.approx(ratio, rel=0.1)
    if ratio > 1:
        assert (a > b) == larger_first, "the larger value gets the larger shape"
    assert min(a, b) > 0, "the small one stays visible"


# --- steps -----------------------------------------------------------------------------------------

def step_labels(evs: list[Event], its: list[dict[str, str]]) -> list[list[Event]]:
    found = [labelled(evs, item["label"]) for item in its]
    assert all(found), "every label shows"
    return found


@pytest.mark.parametrize("count", [2, 3, 4])
def test_steps_appear_in_order_and_slide_in(count: int) -> None:
    its = items(*[(f"Step number {n}", "") for n in range(count)])
    evs = draw("steps", its)
    labels = step_labels(evs, its)
    firsts = [min(group, key=lambda e: e.start) for group in labels]
    starts = [e.start for e in firsts]
    assert starts == sorted(starts) and len(set(starts)) == count, "boxes appear one after another"
    assert starts[0] >= START + c.DIAGRAM_DELAY_S - 0.02
    for k in range(1, count):
        assert starts[k] - starts[k - 1] == pytest.approx(c.DIAGRAM_STEP_S, abs=0.05)
    for first, group in zip(firsts, labels, strict=True):
        settled = visible(group, SETTLED)
        assert settled, "each box holds to the end"
        x0, y0 = anchor_at(first, first.start)
        x1, y1 = anchor_at(settled[-1], SETTLED)
        assert abs(x1 - x0) + abs(y1 - y0) >= 20, "each box slides in"


def boxes_holding(evs: list[Event], its: list[dict[str, str]]) -> list[tuple[float, float, float, float]]:
    """The settled outline drawing that holds each label's anchor, smallest first."""
    now = visible(evs, SETTLED)
    outlines = [bbox(e, SETTLED) for e in drawings(now) if not is_accent(e)]
    result = []
    for item in its:
        (label,) = labelled(now, item["label"])
        x, y = anchor_at(label, SETTLED)
        holding = [b for b in outlines if b[0] <= x <= b[2] and b[1] <= y <= b[3]]
        assert holding, f"no box holds {item['label']!r}"
        result.append(min(holding, key=area))
    return result


@pytest.mark.parametrize("count", [2, 3, 4])
def test_steps_have_an_arrow_between_each_box_and_the_next(count: int) -> None:
    its = items(*[(f"Step number {n}", "") for n in range(count)])
    evs = draw("steps", its)
    boxes = boxes_holding(evs, its)
    assert len(set(boxes)) == count, "one box per step"
    others = [bbox(e, SETTLED) for e in drawings(visible(evs, SETTLED)) if bbox(e, SETTLED) not in boxes]
    for a, b in zip(boxes, boxes[1:], strict=False):
        (ax, ay), (bx, by) = centre_of(a), centre_of(b)
        between = [o for o in others
                   if min(ax, bx) - 1 <= centre_of(o)[0] <= max(ax, bx) + 1
                   and min(ay, by) - 1 <= centre_of(o)[1] <= max(ay, by) + 1
                   and not (a[0] <= centre_of(o)[0] <= a[2] and a[1] <= centre_of(o)[1] <= a[3])
                   and not (b[0] <= centre_of(o)[0] <= b[2] and b[1] <= centre_of(o)[1] <= b[3])]
        assert between, "an arrow joins each box to the next"


# --- fit and escaping ------------------------------------------------------------------------------

FIT_CASES = [
    ("counter", items((LONG, "999,999 kg"))),
    ("percent", items((LONG, "100%"))),
    ("compare", items((LONG, "1,000,000"), (LONG, "$9,999,999"))),
    ("steps", items(*[(LONG, "W" * c.VISUAL_VALUE_MAX_CHARS)] * c.VISUAL_ITEMS_MAX)),
]


@pytest.mark.parametrize(("kind", "its"), FIT_CASES, ids=[k for k, _ in FIT_CASES])
def test_widest_labels_at_the_cap_fit_their_box(kind: str, its: list[dict[str, str]]) -> None:
    evs = draw(kind, its)
    labels = shown(evs, LONG)
    assert labels
    for e in labels:
        assert c.DIAGRAM_LABEL_MIN_PX <= font_size(e) <= c.DIAGRAM_LABEL_FONT_SIZE
        for t in (e.start, e.end):
            left, right = text_span(e, t)
            assert AREA_L <= left and right <= AREA_R, f"{kind} label runs past the area"
    if kind == "steps":
        now = visible(evs, SETTLED)
        outlines = [bbox(o, SETTLED) for o in drawings(now) if not is_accent(o)]
        for e in visible(labels, SETTLED) + shown(now, its[0]["value"]):
            x, y = anchor_at(e, SETTLED)
            holding = [b for b in outlines if b[0] <= x <= b[2] and b[1] <= y <= b[3]]
            assert holding
            box = min(holding, key=area)
            left, right = text_span(e, SETTLED)
            assert box[0] + SLACK <= left and right <= box[2] - SLACK, "text runs past its box"


def test_normal_labels_keep_the_label_size() -> None:
    evs = draw("counter", items(("Heaviest stone, kg", "300")))
    (label, *_) = labelled(evs, "Heaviest stone, kg")
    assert font_size(label) == c.DIAGRAM_LABEL_FONT_SIZE


@pytest.mark.parametrize("label", ["a {\\b1} b", "x\\Ny", "50 } {\\fs300}", "brace \\{ test"])
def test_model_text_never_becomes_an_override_tag(label: str) -> None:
    for kind, its in [("counter", items((label, "60"))), ("steps", items((label, ""), ("next", "")))]:
        lines = diagram.diagram_events(kind, its, START, END)
        assert all(not any(ord(ch) < 0x20 for ch in line) for line in lines)
        labels = labelled(events(lines), label)
        assert labels, f"{kind} shows {label!r} exactly"
        assert all(font_size(e) <= c.DIAGRAM_LABEL_FONT_SIZE for e in labels)


# --- statement line --------------------------------------------------------------------------------

ZONE_T, ZONE_B = c.DIAGRAM_STATEMENT_ZONE


def statement(text: str) -> list[Event]:
    lines = diagram.statement_events(text, START, END)
    assert all(not any(ord(ch) < 0x20 for ch in line) for line in lines), "control byte reaches libass"
    return sorted(events(lines), key=lambda e: anchor_at(e, e.start)[1])


def check_statement_lines(evs: list[Event]) -> None:
    assert 1 <= len(evs) <= c.DIAGRAM_STATEMENT_LINES
    assert len({font_size(e) for e in evs}) == 1, "one size for every line"
    for e in evs:
        assert START - 0.01 <= e.start <= e.end <= END + 0.01
        assert e.layer > diagram.BACKGROUND_LAYER and drawing(e.text) is None
        assert set(re.findall(r"\\an(\d)", e.text)) <= {"5"}, "lines are centred"
        assert c.DIAGRAM_STATEMENT_MIN_PX <= font_size(e) <= c.DIAGRAM_STATEMENT_FONT_SIZE
        for t in (e.start, e.end):
            left, right = text_span(e, t)
            assert AREA_L <= left and right <= AREA_R, shown_text(e.text)
            assert left + right == pytest.approx(AREA_L + AREA_R, abs=2), "centred on the area"
            y = anchor_at(e, t)[1]
            assert ZONE_T <= y - font_size(e) / 2 and y + font_size(e) / 2 <= ZONE_B
    tops = [anchor_at(e, e.start)[1] for e in evs]
    for a, b in zip(tops, tops[1:], strict=False):
        assert b - a >= font_size(evs[0]), "lines do not overlap"


@pytest.mark.parametrize("text", ["Racetrack Playa", "2013: cameras on the playa", "Just ice",
                                  "Wind? Magnets? Pranks?", "The stones moved 224 m across the flat lake bed",
                                  "Éclair à 3 h, naïve café"])
def test_statement_shows_as_written_inside_its_zone(text: str) -> None:
    evs = statement(text)
    check_statement_lines(evs)
    assert " ".join(shown_text(e.text) for e in evs) == text
    assert f"\\1c{ass_colour(c.DIAGRAM_ACCENT_RGB)}" in evs[-1].text, "the last word is in the accent"


def test_short_statement_keeps_its_size_on_one_line() -> None:
    (e,) = statement("Over 300 kg")
    assert font_size(e) == c.DIAGRAM_STATEMENT_FONT_SIZE


def test_statement_shrinks_before_it_is_cut() -> None:
    text = "Mysterious wandering stones of the Racetrack Playa in Death Valley"
    evs = statement(text)
    check_statement_lines(evs)
    assert " ".join(shown_text(e.text) for e in evs) == text, "fits above the floor, so nothing is cut"
    assert font_size(evs[0]) < c.DIAGRAM_STATEMENT_FONT_SIZE


def test_statement_whitespace_collapses() -> None:
    evs = statement("  Thin \t ice\n forms  ")
    check_statement_lines(evs)
    assert " ".join(shown_text(e.text) for e in evs) == "Thin ice forms"


@pytest.mark.parametrize("text", [" ".join(["Wandering"] * 40), "W" * 90, "Mud " + "W" * 60 + " end"])
def test_too_long_statement_is_cut_at_a_word_and_ends_in_dots(text: str) -> None:
    evs = statement(text)
    check_statement_lines(evs)
    assert len(evs) <= c.DIAGRAM_STATEMENT_LINES
    assert all(font_size(e) == c.DIAGRAM_STATEMENT_MIN_PX for e in evs), "shrinks to the floor first"
    shown_all = " ".join(shown_text(e.text) for e in evs)
    assert shown_all.endswith("...")
    kept = shown_all[:-3].replace(" ", "")
    assert kept and text.replace(" ", "").startswith(kept), "leading words, in order"


@pytest.mark.parametrize("text", ["", "   "])
def test_blank_statement_draws_nothing(text: str) -> None:
    assert diagram.statement_events(text, START, END) == []


@pytest.mark.parametrize("text", ["a {\\b1} b", "x\\Ny", "50 } {\\fs300}", "brace \\{ test",
                                  "a {\\b1} b and the brace } {\\fs300} stones slid across the dry lake bed"])
def test_statement_model_text_never_becomes_an_override_tag(text: str) -> None:
    evs = statement(text)
    check_statement_lines(evs)
    assert " ".join(shown_text(e.text) for e in evs) == text


def test_statement_is_deterministic() -> None:
    args = ("2013: cameras on the playa", START, END)
    assert diagram.statement_events(*args) == diagram.statement_events(*args)


def test_acceptance() -> None:
    """diagram-demo's five diagrams: inside their window and the area, counted to the value, 40 cells,
    a 2.5 ratio and three steps in order."""
    scenes = [s["visual"]["data"] for s in DEMO["scenes"] if s["visual"]["data"]]
    assert [d["diagram"] for d in scenes] == ["counter", "steps", "percent", "steps", "compare"]
    for d in scenes:
        test_events_lie_inside_the_scene_and_the_area(d["diagram"], d["items"])
        test_settled_diagram_fills_the_area(d["diagram"], d["items"])
        test_labels_and_values_show(d["diagram"], d["items"])
    test_counter_never_goes_down_and_ends_on_the_value("300", "300")
    assert lit_cells(draw("percent", scenes[2]["items"]), SETTLED) == 40
    a, b = compare_areas(scenes[4]["items"])
    assert b / a == pytest.approx(2.5, rel=0.1)
    test_steps_appear_in_order_and_slide_in(3)
    test_steps_have_an_arrow_between_each_box_and_the_next(3)
    for kind, its in FIT_CASES:
        test_widest_labels_at_the_cap_fit_their_box(kind, its)
    for scene in DEMO["scenes"]:
        test_statement_shows_as_written_inside_its_zone(scene["on_screen_text"])
    test_too_long_statement_is_cut_at_a_word_and_ends_in_dots(" ".join(["Wandering"] * 40))
