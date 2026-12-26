"""Locked tests of pipeline/visuals/shots/moving.py (task p3h-shots-b): locate, timeline, xray, crack
and travel, with blob sprites and the real assets/geo/world.json.
"""

import re

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import CrackShot, LocateShot, TimelineShot, TravelShot, XrayShot
from pipeline.visuals.shots import look, moving
from pipeline.visuals.shots.types import Ctx, Layer
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import ToonError
from tests.visuals.font_widths import drawn_px
from tests.visuals.shots.kit import LONG, area, blob, centroid, ctx, has_rgb, opaque


def test_locate_turns_and_lights_the_place_in_the_map_colours() -> None:
    shot = LocateShot(kind="locate", place="Greece")
    k = ctx([])
    start, end = moving.locate(shot, 0.3, k).front, moving.locate(shot, 3.2, k).front
    assert not np.array_equal(start, end)
    assert has_rgb(end, c.LOOK_RGB["xray"], tol=20), "dark sea"
    assert has_rgb(end, c.LOOK_RGB["text"], tol=20), "the lit place's light outline"
    light, dark = np.array(c.LOOK_TINTS["gold"])
    px = end[end[..., 3] > 254][:, :3]
    gold = ((px >= np.minimum(light, dark) - 6) & (px <= np.maximum(light, dark) + 6)).all(axis=1)
    assert gold.any(), "the lit place in gold"


def test_locate_rejects_an_unknown_place() -> None:
    with pytest.raises(ToonError):
        moving.locate(LocateShot(kind="locate", place="Atlantis"), 1.0, ctx([]))


def test_timeline_texts_show_start_then_end_inside_the_window() -> None:
    events = moving.timeline_texts(TimelineShot(kind="timeline", start="1998", end="2015"), 2.0, 6.0)
    assert any("1998" in e for e in events) and any("2015" in e for e in events)
    assert all(e.startswith("Dialogue:") for e in events)
    starts = [e.split(",")[1] for e in events]
    ends = [e.split(",")[2] for e in events]
    assert min(starts) >= "0:00:02.00" and max(ends) <= "0:00:06.00"
    first_1998 = min(s for e, s in zip(events, starts, strict=True) if "1998" in e)
    first_2015 = min(s for e, s in zip(events, starts, strict=True) if "2015" in e)
    assert first_1998 < first_2015
    single = moving.timeline_texts(TimelineShot(kind="timeline", start="1911"), 0.0, 3.0)
    assert single and all("1911" in e for e in single)


def test_timeline_draws_a_page_that_flips_only_with_an_end() -> None:
    k = ctx([])
    one = TimelineShot(kind="timeline", start="1911")
    two = TimelineShot(kind="timeline", start="1998", end="2015")
    assert area(moving.timeline(one, 1.0, k).front) > 0
    assert not np.array_equal(moving.timeline(two, 0.6, k).front, moving.timeline(two, 2.5, k).front)


def test_xray_scans_the_shell_to_the_xray_colour_with_the_inner_inside() -> None:
    k = ctx(["shell", "core"], tint="rock")
    shot = XrayShot(kind="xray", shell="shell", inner="core")
    before = moving.xray(shot, c.SHOT_XRAY_SCAN_S[0] - 0.1, k).front
    after = moving.xray(shot, c.SHOT_XRAY_SCAN_S[1] + 0.3, k).front
    assert not has_rgb(before, c.LOOK_RGB["xray"], tol=6) and has_rgb(after, c.LOOK_RGB["xray"], tol=6)
    mid = (c.SHOT_XRAY_SCAN_S[0] + c.SHOT_XRAY_SCAN_S[1]) / 2
    assert has_rgb(moving.xray(shot, mid, k).front, c.LOOK_RGB["scan"], tol=20)
    rock_light = c.LOOK_TINTS["rock"][0]
    assert has_rgb(after, rock_light, tol=40), "the inner subject still shows inside"


def test_a_short_beat_still_finishes_the_scan_by_its_critic_frame() -> None:
    k = ctx(["shell", "core"], tint="rock", length=2.1)
    shot = XrayShot(kind="xray", shell="shell", inner="core")
    assert has_rgb(moving.xray(shot, c.CRITIC_FRAME_AT * 2.1, k).front, c.LOOK_RGB["xray"], tol=6)


def test_crack_opens_a_gap() -> None:
    k = ctx(["rock"])
    shot = CrackShot(kind="crack", subject="rock")
    closed = moving.crack(shot, c.SHOT_CRACK_S[0] - 0.1, k).front
    opened = moving.crack(shot, c.SHOT_CRACK_S[1] + 0.3, k).front

    def gaps(front: np.ndarray) -> int:
        cols = front[..., 3].max(axis=0) > 0
        xs = np.nonzero(cols)[0]
        return int((~cols[xs.min() : xs.max() + 1]).sum())

    assert gaps(closed) == 0 and gaps(opened) > 0
    with_inner = moving.crack(CrackShot(kind="crack", subject="rock", inner="gem"), c.SHOT_CRACK_S[1] + 0.3,
                              ctx(["rock", "gem"]))
    assert area(with_inner.front) > area(opened)


def _pair(outer: Sprite, inner: Sprite) -> Ctx:
    """A context of an `outer` and an `inner` sprite in tints that share no colour."""
    return Ctx({"outer": outer, "inner": inner}, {"outer": "rock", "inner": INNER_TINT}, LONG, [])


def _extent(layer: Layer) -> tuple[int, int]:
    """(width, height) in px of the box around everything drawn, ignoring the faint edge fringe."""
    drawn = layer[..., 3] > 127
    xs, ys = np.nonzero(drawn.any(axis=0))[0], np.nonzero(drawn.any(axis=1))[0]
    return int(xs[-1] - xs[0]) + 1, int(ys[-1] - ys[0]) + 1


def _shows_inner(layer: Layer) -> bool:
    """Some opaque pixel lies on the line between the two colours of INNER_TINT."""
    light, dark = (np.array(v, np.float32) for v in c.LOOK_TINTS[INNER_TINT])
    px, axis = layer[opaque(layer)][:, :3] - light, dark - light
    k = np.clip(px @ axis / (axis @ axis), 0, 1)[:, None]
    return bool((np.abs(px - axis * k) <= 4).all(axis=1).any())


INNER_TINT = "red"
CRACK_OPEN = c.SHOT_CRACK_S[1] + 0.3
# (outer aspect, inner aspect): the inner's own shape must never decide whether it stays hidden.
MISMATCHED = [(3.0, 0.4), (3.0, 1.0), (1.0, 0.4), (0.4, 3.0)]


@pytest.mark.parametrize(("outer", "inner"), MISMATCHED)
def test_xray_keeps_an_inner_of_any_shape_inside_the_shell(outer: float, inner: float) -> None:
    k = _pair(blob("outer", aspect=outer), blob("inner", aspect=inner))
    shot = XrayShot(kind="xray", shell="outer", inner="inner")
    closed_t, scanned_t = (c.SHOT_XRAY_CLOSE_S[1] + c.SHOT_XRAY_SCAN_S[0]) / 2, c.SHOT_XRAY_SCAN_S[1] + 0.3
    closed, scanned = moving.xray(shot, closed_t, k).front, moving.xray(shot, scanned_t, k).front
    assert not _shows_inner(closed), "the closed shell hides the inner"
    assert _shows_inner(scanned), "the scan shows the inner"
    for front, t in ((closed, closed_t), (scanned, scanned_t)):
        width, height = _extent(front)
        shell_w = min(c.SHOT_SUBJECT_BOX[0], c.SHOT_SUBJECT_BOX[1] * outer) * look.push(t)
        assert width <= shell_w + 3 and height <= shell_w / outer + 3, "nothing hangs out of the shell"


@pytest.mark.parametrize("seed", ["rock", "ice", "pipe"])  # each seed cracks along its own jagged line
@pytest.mark.parametrize("t", [CRACK_OPEN, 6.0])
def test_an_opened_crack_fits_the_subject_box_before_the_push(seed: str, t: float) -> None:
    k = Ctx({"rock": blob(seed, aspect=1.6)}, {"rock": "rock"}, 7.0, [])
    front = moving.crack(CrackShot(kind="crack", subject="rock"), t, k).front
    assert _extent(front)[0] <= c.SHOT_SUBJECT_BOX[0] * look.push(t) + 3
    assert not (front[:, [0, -1], 3] > 127).any(), "both parts stay on the frame"


@pytest.mark.parametrize("seed", ["rock", "ice", "pipe"])
def test_the_crack_inner_sits_in_the_middle_of_the_gap(seed: str) -> None:
    k = _pair(blob(seed), blob("inner"))
    bare = moving.crack(CrackShot(kind="crack", subject="outer"), CRACK_OPEN, k).front
    held = moving.crack(CrackShot(kind="crack", subject="outer", inner="inner"), CRACK_OPEN, k).front
    drawn = (bare[..., 3] > 0).any(axis=0)
    first = np.nonzero(drawn)[0][0]
    gap = first + np.nonzero(~drawn[first : np.nonzero(drawn)[0][-1]])[0]
    # the inner is a symmetric blob: centred on the gap, it is as tall at the gap's left end as at its right
    left, right = (int((held[:, x, 3] > 127).sum()) for x in (gap[0], gap[-1]))
    assert left > 0 and right > 0, "the inner fills the gap"
    assert abs(left - right) <= 8, (left, right)


@pytest.mark.parametrize(("outer", "inner"), MISMATCHED)
def test_crack_hides_an_inner_of_any_shape_until_it_opens(outer: float, inner: float) -> None:
    k = _pair(blob("outer", aspect=outer), blob("inner", aspect=inner))
    bare_shot = CrackShot(kind="crack", subject="outer")
    shot = CrackShot(kind="crack", subject="outer", inner="inner")
    before = c.SHOT_CRACK_S[0] - 0.02
    assert np.array_equal(moving.crack(shot, before, k).front, moving.crack(bare_shot, before, k).front)
    for t in (c.SHOT_CRACK_S[0] + 0.2, CRACK_OPEN):
        held, bare = moving.crack(shot, t, k).front, moving.crack(bare_shot, t, k).front
        assert abs(_extent(held)[1] - _extent(bare)[1]) <= 3, "never above or below the subject"
    assert _shows_inner(held)


def test_an_unopened_crack_shows_no_seam() -> None:
    k = ctx(["rock"], tint="rock")
    front = moving.crack(CrackShot(kind="crack", subject="rock"), c.SHOT_CRACK_S[0] - 0.02, k).front
    solid = opaque(front)
    inside = np.maximum.accumulate(solid, axis=1) & np.maximum.accumulate(solid[:, ::-1], axis=1)[:, ::-1]
    assert solid.any() and not (inside & ~solid).any()


def _seconds(stamp: str) -> float:
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def _date_box(event: str, at: float) -> tuple[float, float, float, float] | None:
    """(x0, y0, x1, y1) of an event's text at the time `at`, None while it is off. Reads \\pos or \\move,
    \\fs, and \\fscy with \\t, for centred text (CARD_STYLE); a line is as tall as its font size."""
    fields = event.split(",", 9)
    start, end = _seconds(fields[1]), _seconds(fields[2])
    if not start <= at < end:
        return None
    ms = (at - start) * 1000

    def part(a: float, b: float) -> float:
        return min(1.0, max(0.0, (ms - a) / max(b - a, 1)))

    tags, body = fields[9][1:].split("}", 1)
    place = re.search(r"\\(?:pos|move)\(([^)]*)\)", tags)
    still = re.sub(r"\\t\([^)]*\)", "", tags)
    size = re.search(r"\\fs(\d+)", still)
    assert place and size, "the date sets its place and size"
    at_px = [float(v) for v in place[1].split(",")]
    x, y = at_px[:2]
    if len(at_px) > 2:
        k = part(*(at_px[4:] or [0, (end - start) * 1000]))
        x, y = x + (at_px[2] - x) * k, y + (at_px[3] - y) * k
    squash = re.search(r"\\fscy([\d.]+)", still)
    scale = float(squash[1]) if squash else 100.0
    for a, b, to in re.findall(r"\\t\(([\d.]+),([\d.]+),\\fscy([\d.]+)\)", tags):
        scale += (float(to) - scale) * part(float(a), float(b))
    lines = body.split("\\N")
    half_w = max(drawn_px(line, float(size[1])) for line in lines) / 2
    half_h = len(lines) * float(size[1]) * scale / 100 / 2
    return x - half_w, y - half_h, x + half_w, y + half_h


@pytest.mark.parametrize("length", [LONG, 2.1])
def test_the_date_stays_on_the_page_while_it_flips(length: float) -> None:
    shot, k = TimelineShot(kind="timeline", start="1998", end="2015"), ctx([], length=length)
    events = moving.timeline_texts(shot, 2.0, 2.0 + length)
    flip_from, flip_to = c.SHOT_FLIP_S
    for share in (0.05, 0.25, 0.4, 0.45, 0.48, 0.52, 0.55, 0.6, 0.75, 0.95):
        t = (flip_from + (flip_to - flip_from) * share) / look.shot_time(1.0, length)
        rows = np.nonzero(opaque(moving.timeline(shot, t, k).front).any(axis=1))[0]
        for box in filter(None, (_date_box(e, 2.0 + t) for e in events)):
            assert rows[0] - 3 <= box[1] and box[3] <= rows[-1] + 4, (share, box, rows[0], rows[-1])


@pytest.mark.parametrize("date", ["1998", "24 September 1998, night", "W" * c.SHOT_TEXT_MAX_CHARS])
def test_a_date_of_any_valid_length_sits_on_the_blank_of_the_page(date: str) -> None:
    assert len(date) <= c.SHOT_TEXT_MAX_CHARS
    shot, k = TimelineShot(kind="timeline", start=date, end=date), ctx([])
    events = moving.timeline_texts(shot, 2.0, 2.0 + LONG)
    for t in (c.SHOT_FLIP_S[0] - 0.2, c.SHOT_FLIP_S[1] + 0.2):
        boxes = [b for b in (_date_box(e, 2.0 + t) for e in events) if b]
        assert boxes, "a date shows on the resting page"
        front = moving.timeline(shot, t, k).front
        for x0, y0, x1, y1 in boxes:
            under = front[int(y0) : int(y1) + 1, int(x0) : int(x1) + 1]
            assert (np.abs(under[..., :3] - np.array(c.LOOK_RGB["text"])) <= 1).all()


def test_a_short_date_keeps_the_full_text_size() -> None:
    (event,) = moving.timeline_texts(TimelineShot(kind="timeline", start="1911"), 0.0, 3.0)
    assert f"\\fs{c.SHOT_TEXT_SIZE}" in event


@pytest.mark.parametrize(("direction", "axis", "sign"), [
    ("down", 1, 1), ("up", 1, -1), ("left", 0, -1), ("right", 0, 1),
])
def test_travel_moves_the_subject_its_way(direction: str, axis: int, sign: int) -> None:
    k = ctx(["diver"])
    shot = TravelShot(kind="travel", subject="diver", direction=direction)  # type: ignore[arg-type]
    a, b = centroid(moving.travel(shot, 1.0, k).front), centroid(moving.travel(shot, 2.0, k).front)
    assert (b[axis] - a[axis]) * sign > c.SHOT_TRAVEL_PX_S * 0.3


def test_a_missing_sprite_raises_toon_error() -> None:
    with pytest.raises(ToonError):
        moving.xray(XrayShot(kind="xray", shell="shell", inner="core"), 1.0, ctx(["shell"]))
