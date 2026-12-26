"""Locked tests of pipeline/visuals/shots/moving.py (task p3h-shots-b): locate, timeline, xray, crack
and travel, with blob sprites and the real assets/geo/world.json.
"""

import numpy as np
import pytest

from pipeline import constants as c
from pipeline.schema import CrackShot, LocateShot, TimelineShot, TravelShot, XrayShot
from pipeline.visuals.shots import moving
from pipeline.visuals.toon.types import ToonError
from tests.visuals.shots.kit import area, centroid, ctx, has_rgb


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
