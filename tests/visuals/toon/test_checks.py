"""Toon checks contract (p3g-checks): the parity fixtures pass every check, and each check catches the
fault it exists for. The spike's "check catches" cases of test_overlays.py, plus the new rules: lines
against the full-width headline band (owner T3) and the target shown in every targeted shot (M3 bar 2).
Builds through toon_kit (dry timings, blob sprites); faults are made by editing the built documents or
a copy of one scene. Locked.
"""

import copy
import dataclasses
import re

import pytest

from pipeline import constants as c
from pipeline.visuals import diagram
from pipeline.visuals.ass_kit import ass_time
from pipeline.visuals.toon import checks as K
from pipeline.visuals.toon import effects as E
from pipeline.visuals.toon import layout as L
from pipeline.visuals.toon import scene as S
from pipeline.visuals.toon.types import Cam, ToonError
from tests.visuals.toon.toon_kit import built, captions

NAMES = ["sample-65s", "paint-demo"]
GROUND = c.TOON_UNDER_LAYER["ground"]
POS = re.compile(r"\\pos\([\d.]+,[\d.]+\)")


def events(ass: str) -> list[str]:
    return [ln for ln in ass.splitlines() if ln.startswith("Dialogue:")]


def with_scene(name: str, i: int, scene: S.Scene) -> S.Build:
    b = built(name)
    return dataclasses.replace(b, scenes=[*b.scenes[:i], scene, *b.scenes[i + 1:]])


def moved_to(event: str, x: float, y: float) -> str:
    return POS.sub(f"\\\\pos({x:.0f},{y:.0f})", event, count=1)


def centre(r: tuple[float, float, float, float]) -> tuple[float, float]:
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2


def body_at(scene: S.Scene, t: float, member: str | None = None) -> tuple[float, float, float, float]:
    m, inst, s = next(x for x in S.shown_subjects(scene, t) if member in (None, x[0].id))
    return L.body_rect(m, inst, s, scene.cams[round(t * c.FPS)])


# Parity fixtures ---------------------------------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
def test_acceptance(name: str) -> None:
    K.check(built(name), captions(name))


# Small helpers -----------------------------------------------------------------------------------

def test_secs_reads_ass_time() -> None:
    assert K.secs("0:01:02.50") == pytest.approx(62.5)


def test_caption_rects_measure_and_wrap() -> None:
    def cap(text: str) -> str:
        return f"Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{{\\pos(540,1500)}}{text}"

    line = c.CAPTION_FONT_SIZE * c.TOON_CAP_LINE
    (a, b, r), = K.caption_rects(cap("Hi there"))
    assert (a, b) == (1.0, 2.0) and centre(r) == pytest.approx((540, 1500))
    assert r[2] - r[0] == pytest.approx(diagram._px("Hi there", c.CAPTION_FONT_SIZE))
    assert r[3] - r[1] == pytest.approx(line)
    (_, _, wide), = K.caption_rects(cap(" ".join(["Extraordinarily"] * 6)))
    assert wide[2] - wide[0] == pytest.approx(c.SAFE_RIGHT_PX - c.SAFE_LEFT_PX)
    assert wide[3] - wide[1] == pytest.approx(2 * line)
    with pytest.raises(ToonError, match="no position"):
        K.caption_rects("Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Hi")


# Events ------------------------------------------------------------------------------------------

def test_check_catches_an_event_outside_the_scenes() -> None:
    b = built("paint-demo")
    end = b.scenes[-1].b
    late = E.shape(end + 1, end + 2, GROUND, E.poly([(0, 0), (9, 0), (9, 9)]), "000000")
    with pytest.raises(ToonError, match="event outside"):
        K.check_events(dataclasses.replace(b, under=b.under + late + "\n"))
    bell = E.shape(0, 1, GROUND, E.poly([(0, 0), (9, 0), (9, 9)]), "000000").replace("{\\p0}", "\x07")
    with pytest.raises(ToonError, match="control character"):
        K.check_events(dataclasses.replace(b, under=b.under + bell + "\n"))


def test_check_catches_a_counter_going_down() -> None:
    i, scene = next((i, s) for i, s in enumerate(built("paint-demo").scenes) if s.counter)
    numbers = [e for e in scene.counter_events if S.text_of(e) != scene.label]
    assert len(numbers) > 1
    head, _, _ = numbers[-1].rpartition("}")
    down = copy.copy(scene)
    down.counter_events = [head + "}0" if e == numbers[-1] else e for e in scene.counter_events]
    with pytest.raises(ToonError, match="counter goes down"):
        K.check_events(with_scene("paint-demo", i, down))


# Camera, cues and the shown subject --------------------------------------------------------------

def test_check_catches_a_long_shot() -> None:
    scene = copy.copy(built("paint-demo").scenes[0])
    sh = scene.shots[0]
    scene.shots = [dataclasses.replace(sh, t1=sh.t0 + c.TOON_SHOT_MAX_S + 0.5), *scene.shots[1:]]
    with pytest.raises(ToonError, match="shot"):
        K.check_camera(scene, "long")


def test_check_catches_a_pull_out_on_a_still_subject() -> None:
    for name in NAMES:
        for scene in built(name).scenes:
            for j, sh in enumerate(scene.shots):
                if sh.kind == "wide" and not sh.auto and sh.target is not None and \
                        not L.moving(sh.target, sh.t0, c.TOON_STILL_LOOKBACK_S):
                    bad = copy.copy(scene)
                    bad.shots = [*scene.shots[:j], dataclasses.replace(sh, kind="pull_out"),
                                 *scene.shots[j + 1:]]
                    with pytest.raises(ToonError, match="on a still subject"):
                        K.check_camera(bad, "still")
                    return
    pytest.fail("no wide shot on a still subject in the fixtures")


def test_check_catches_a_camera_move_with_nothing_moving() -> None:
    for name in NAMES:
        for scene in built(name).scenes:
            cuts = [round(sh.t0 * c.FPS) for sh in scene.shots]
            for k in sorted(scene.cams)[1:-1]:
                t = k / c.FPS
                lb = max(scene.a, t - c.TOON_STILL_LOOKBACK_S)
                if k in cuts or k + 1 in cuts or any(L.moving(m, lb, t - lb + 1e-3) for m in scene.members):
                    continue
                cam = scene.cams[k]
                bad = copy.copy(scene)
                bad.cams = {**scene.cams, k: Cam(cam.z, cam.cx + 5, cam.cy)}
                with pytest.raises(ToonError, match="no subject moving"):
                    K.check_camera(bad, "drift")
                return
    pytest.fail("no still frame in the fixtures")


def test_check_catches_a_beat_without_its_cut() -> None:
    scene = copy.copy(built("paint-demo").scenes[1])
    scene.beat_times = [scene.beat_times[0] + 0.5, *scene.beat_times[1:]]
    with pytest.raises(ToonError, match="gets no shot of its own"):
        K.check_cues(scene, "late")


def test_check_catches_a_late_globe_and_a_late_calendar() -> None:
    scene = copy.copy(built("sample-65s").scenes[0])
    assert scene.locate_t is not None and scene.dates and scene.calendars[0] is not None
    late = copy.copy(scene)
    late.locate_t = scene.locate_t + 0.5
    with pytest.raises(ToonError, match="globe lights"):
        K.check_cues(late, "late")
    scene.dates = [(y, m, t + 0.5) for y, m, t in scene.dates]
    with pytest.raises(ToonError, match="calendar lands off"):
        K.check_cues(scene, "late")


def test_check_catches_a_shot_that_shows_no_subject() -> None:
    """M3 bar 2: the gen-check's empty detail and pull-out shots. A detail shot whose target is still
    hidden shows nothing."""
    for name in NAMES:
        for i, scene in enumerate(built(name).scenes):
            j = next((j for j, sh in enumerate(scene.shots) if sh.kind == "detail" and not sh.auto), None)
            if j is None:
                continue
            bad = copy.deepcopy(scene)
            target = bad.shots[j].target
            assert target is not None
            target.hidden_until = bad.shots[j].t1
            with pytest.raises(ToonError, match=f"shows no {target.id}"):
                K.check_shown(bad, f"scene {i + 1}")
            return
    pytest.fail("no detail shot in the fixtures")


# Text over the art -------------------------------------------------------------------------------

def test_check_catches_a_caption_on_a_subject() -> None:
    caps = captions("paint-demo")
    raised = re.sub(r"\\pos\(([\d.]+),[\d.]+\)", r"\\pos(\1,950)", caps)
    with pytest.raises(ToonError, match="caption .* covers"):
        K.check_overlays(built("paint-demo"), raised)


def test_check_catches_a_caption_below_the_safe_zone() -> None:
    caps = captions("paint-demo")
    low = re.sub(r"\\pos\(([\d.]+),[\d.]+\)", rf"\\pos(\1,{c.SAFE_BOTTOM_PX})", caps)
    with pytest.raises(ToonError, match="below the safe zone"):
        K.check_overlays(built("paint-demo"), low)


def test_check_catches_a_caption_on_a_moving_edge() -> None:
    """In a wide shot a caption on the bottom edge of a moving subject fails, though it misses the
    subject's centre box (owner round 7: the ice shard fell onto a caption)."""
    b = built("sample-65s")
    scene = next(s for s in b.scenes if any(m.id == "iceberg" for m in s.members))
    ice = next(m for m in scene.members if m.id == "iceberg")
    t, cam = next(
        (k / c.FPS, cam) for k, cam in sorted(scene.cams.items())
        if scene.shot_at(k).kind == "wide" and L.state(ice, 0, k / c.FPS) is not None
        and (seg := ice.seg_at(k / c.FPS)) is not None and seg[1] != "still"
    )
    state = L.state(ice, 0, t)
    assert state is not None
    x0, y0, x1, y1 = L.body_rect(ice, ice.insts[0], state, cam)
    half = c.CAPTION_FONT_SIZE * c.TOON_CAP_LINE / 2
    caps = captions("sample-65s")
    first = events(caps)[0].split(",", 3)
    text = moved_to(first[3], (x0 + x1) / 2, y1 + half - 10)
    one = "\n".join(ln for ln in caps.splitlines() if not ln.startswith("Dialogue:"))
    one += f"\n{first[0]},{ass_time(t - 0.1)},{ass_time(t + 0.1)},{text}\n"
    (_, _, cap), = K.caption_rects(one)
    assert cap[1] > y1 - (y1 - y0) / 4  # under the centre box (the middle half each way)
    with pytest.raises(ToonError, match="caption .* covers iceberg"):
        K.check_overlays(b, one)


def test_check_catches_a_subject_behind_the_headline() -> None:
    b = built("sample-65s")
    scene = b.scenes[0]
    line = scene.headline[0]
    moved = moved_to(line, *centre(body_at(scene, scene.a + 0.5)))
    assert line in b.over and moved != line
    with pytest.raises(ToonError, match="headline .* hides behind"):
        K.check_overlays(dataclasses.replace(b, over=b.over.replace(line, moved)), captions("sample-65s"))


def test_check_catches_a_subject_behind_the_theory_tag() -> None:
    b = built("paint-demo")
    scene = b.scenes[2]
    tag = next(e for e in events(b.over) if S.text_of(e) == "THEORY")
    t = (K.secs(tag.split(",")[1]) + K.secs(tag.split(",")[2])) / 2
    moved = moved_to(tag, *centre(body_at(scene, t, "rock")))
    with pytest.raises(ToonError, match="THEORY .* hides behind"):
        K.check_overlays(dataclasses.replace(b, over=b.over.replace(tag, moved)), captions("paint-demo"))


def test_check_catches_a_counter_label_on_a_subject_or_the_number() -> None:
    b = built("paint-demo")
    label = next(e for e in events(b.over) if S.text_of(e) == "TRAVELED AS FAR AS")
    x = centre(S.text_rects(label)[0])[0]
    for y, match in ((1000, "TRAVELED AS FAR AS .* hides behind"), (600, "number .* meets its label")):
        over = b.over.replace(label, moved_to(label, x, y))
        with pytest.raises(ToonError, match=match):
            K.check_overlays(dataclasses.replace(b, over=over), captions("paint-demo"))


def test_check_catches_a_subject_cut_by_the_frame_edge() -> None:
    scene = copy.copy(built("paint-demo").scenes[5])
    scene.cams = {k: Cam(cam.z, cam.cx - 300, cam.cy) for k, cam in scene.cams.items()}
    with pytest.raises(ToonError, match="safe frame"):
        K.check_overlays(with_scene("paint-demo", 5, scene), captions("paint-demo"))


def test_check_catches_a_clip() -> None:
    b = built("paint-demo")
    clipped = E.shape(0, 1, GROUND, E.poly([(0, 0), (9, 0), (9, 9)]), "000000").replace(
        "\\p1}", "\\clip(0,0,5,5)\\p1}")
    with pytest.raises(ToonError, match="a clip cuts"):
        K.check_overlays(dataclasses.replace(b, under=b.under + clipped + "\n"), captions("paint-demo"))


# Lines -------------------------------------------------------------------------------------------

def test_check_catches_a_line_through_a_caption() -> None:
    b = built("sample-65s")
    caps = captions("sample-65s")
    start, end, (_, y0, _, y1) = K.caption_rects(caps)[3]
    y = (y0 + y1) / 2
    wave = E.shape(start, end, GROUND, E.stroke([(0, y), (c.WIDTH, y + 4)], 3), "000000")
    with pytest.raises(ToonError, match="line crosses caption"):
        K.check_overlays(dataclasses.replace(b, under=b.under + wave + "\n"), caps)
    ring = E.outline(start, end, c.TOON_OVER_LAYER["ring"], E.smooth(E.circle_pts(540, y, 60)), "000000", 3)
    with pytest.raises(ToonError, match="line crosses caption"):
        K.check_overlays(dataclasses.replace(b, over=b.over + ring + "\n"), caps)


def test_check_catches_a_line_beside_the_headline() -> None:
    """Owner T3: a line beside the headline, clear of its text boxes but inside the full-width band down
    to its lowest box, fails. A check against the text boxes alone passes it."""
    b = built("paint-demo")
    scene = b.scenes[1]
    rects = [r for e in scene.headline for r in S.text_rects(e)]
    left = min(r[0] for r in rects)
    y = max(r[3] for r in rects) - 2 * c.TOON_LINE_ALLOW
    assert left > 80
    mark = E.shape(scene.a, scene.b, GROUND, E.stroke([(10, y), (left - 30, y)], 3), "000000")
    with pytest.raises(ToonError, match="line crosses headline"):
        K.check_overlays(dataclasses.replace(b, under=b.under + mark + "\n"), captions("paint-demo"))


def test_a_line_meets_only_boxes_live_over_half_a_frame() -> None:
    """ASS times are centiseconds and scene windows are floats: paint-demo's scene 1 ends at
    13.440000000000001 and scene 2's events start at "0:00:13.44", so without slack scene 1's headline
    box was live with every line of scene 2 (it hid the band case above)."""
    b = built("paint-demo")
    first, second = b.scenes[:2]
    r = first.head_rects[0]
    y = (r[1] + r[3]) / 2
    mark = E.shape(second.a, second.a + 1, GROUND, E.stroke([(0, y), (c.WIDTH, y)], 3), "000000")
    marked = dataclasses.replace(b, under=b.under + mark + "\n")
    K.check_lines(marked, [(first.a, second.a + 0.004, r, "headline")], "slack")
    with pytest.raises(ToonError, match="line crosses headline"):
        K.check_lines(marked, [(first.a, second.a + 0.1, r, "headline")], "slack")


def test_filled_dots_are_not_lines() -> None:
    b = built("sample-65s")
    caps = captions("sample-65s")
    start, end, r = K.caption_rects(caps)[3]
    dot = E.shape(start, end, c.TOON_OVER_LAYER["part"], E.smooth(E.circle_pts(*centre(r), 8)), "000000")
    K.check_overlays(dataclasses.replace(b, over=b.over + dot + "\n"), caps)


# Globe and calendars -----------------------------------------------------------------------------

def test_check_catches_a_globe_over_the_headline() -> None:
    b = built("sample-65s")
    mask = f"Dialogue: {c.TOON_OVER_LAYER['globe_mask']},"
    bare = "\n".join(ln for ln in b.over.splitlines() if not ln.startswith(mask))
    with pytest.raises(ToonError, match="globe"):
        K.check_overlays(dataclasses.replace(b, over=bare), captions("sample-65s"))


def test_check_catches_a_blank_calendar_frame() -> None:
    b = built("sample-65s")
    flip = f"Dialogue: {c.TOON_OVER_LAYER['cal_flip_text']},"
    blank = "\n".join(ln for ln in b.over.splitlines() if not ln.startswith(flip))
    with pytest.raises(ToonError, match="calendar .* shows"):
        K.check_overlays(dataclasses.replace(b, over=blank), captions("sample-65s"))


def test_check_catches_a_calendar_on_a_subject() -> None:
    b = built("sample-65s")
    i, j, cal = next((i, j, cal) for i, s in enumerate(b.scenes)
                     for j, cal in enumerate(s.calendars) if cal is not None)
    scene = copy.copy(b.scenes[i])
    body = body_at(scene, cal.end - 0.1)
    scene.calendars = [*scene.calendars[:j], dataclasses.replace(cal, rect=body), *scene.calendars[j + 1:]]
    with pytest.raises(ToonError, match="calendar"):
        K.check_overlays(with_scene("sample-65s", i, scene), captions("sample-65s"))
