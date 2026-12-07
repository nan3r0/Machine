"""Round 5 and 6 regression: full-frame art under plain text, water, calendar, globe, grid, counter, lines
kept out of the captions, subjects filling the frame, and the sprite key.
Run: pytest spike/toon/test_overlays.py"""

import copy
import math
import re
from functools import cache
from pathlib import Path

import numpy as np
import pytest

from pipeline import constants
from pipeline.constants import FPS, HEIGHT, WIDTH
from pipeline.render.captions_ass import build_ass
from spike.toon import globe, key_check, render, sprites

# the CI run of round 4 lost these two sprites to the key check, so the ship became scene 2's hero
CI_GONE = ("hydrophone", "submarine")
# round 7: the round 1 glyphs are far off the real sprites' shapes (the glyph iceberg is 7 wide per unit
# of height, the keyed one 1.6), so these ids get blobs of the keyed sprites' width per unit of height
REAL_ASPECT = (("iceberg", 1.6), ("hydrophone", 1.26), ("ship", 2.5))
CASES = [
    ("paint-demo.spec.json", (), ()),
    ("sample-65s.spec.json", (), ()),
    ("sample-65s.spec.json", CI_GONE, ()),
    ("sample-65s.spec.json", (), REAL_ASPECT),
]


def blob(cast_id: str, aspect: float) -> sprites.Sprite:
    h = 300
    w = round(h * aspect)
    yy, xx = np.mgrid[0:h, 0:w]
    inside = ((xx + 0.5 - w / 2) / (w / 2)) ** 2 + ((yy + 0.5 - h / 2) / (h / 2)) ** 2 <= 1
    return sprites.Sprite(inside.astype(np.float32), inside & ~sprites.erode(inside, 4), cast_id, True)


@cache
def built(spec_name: str, gone: tuple[str, ...] = (), shapes: tuple = ()) -> tuple:
    spec, script = render.load_spec(spec_name)
    sprites.use_palette(spec.get("palette", "A"))
    timings, voice_s = render.voice_for(script, Path("."), True)
    starts = render.scene_starts(script, timings)
    windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
    glyphs = render.sprite_loader(spec["cast"], None, None, [])
    blobs = {cast_id: blob(cast_id, aspect) for cast_id, aspect in shapes}

    def sprite_of(cast_id: str) -> sprites.Sprite:
        return blobs.get(cast_id) or glyphs(cast_id)

    scenes, under, over, _ = render.build(spec, script, timings, windows, sprite_of, set(gone))
    return scenes, under, over, render.plain_captions(build_ass(timings)), timings


def events(ass: str) -> list[str]:
    return [ln for ln in ass.splitlines() if ln.startswith("Dialogue:")]


def shown_text(e: str) -> str:
    return re.sub(r"\{[^}]*\}", "", e.split(",", 9)[9])


def spoken_at(timings: list, word: str) -> float:
    return next(t.start for t in timings if render.norm(t.word) == render.norm(word))


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_text_never_hides_a_subject(spec_name: str, gone: tuple[str, ...], shapes: tuple) -> None:
    scenes, under, over, captions, _ = built(spec_name, gone, shapes)
    render.check_overlays(scenes, under, over, captions, spec_name)


def test_check_catches_a_caption_on_a_subject() -> None:
    scenes, under, over, captions, _ = built("paint-demo.spec.json")
    raised = re.sub(r"\\pos\(([\d.]+),[\d.]+\)", r"\\pos(\1,950)", captions)
    assert raised != captions
    with pytest.raises(AssertionError, match="caption .* covers"):
        render.check_overlays(scenes, under, over, raised, "raised")


def test_check_catches_a_line_through_a_caption() -> None:
    scenes, under, over, captions, _ = built("sample-65s.spec.json")
    start, end, (_, y0, _, y1) = render.caption_rects(captions)[3]
    y = (y0 + y1) / 2
    wave = render.shape(start, end, render.U_GROUND, sprites.stroke([(0, y), (WIDTH, y + 4)], 3), "000000")
    with pytest.raises(AssertionError, match="line crosses caption"):
        render.check_overlays(scenes, under + wave + "\n", over, captions, "wave")
    ring = render.outline(
        start, end, render.O_RING, sprites.smooth(sprites.circle_pts(540, y, 60)), "000000", 3
    )
    with pytest.raises(AssertionError, match="line crosses caption"):
        render.check_overlays(scenes, under, over + ring + "\n", captions, "ring")


def test_check_catches_a_counter_label_on_a_subject_or_the_number() -> None:
    scenes, under, over, captions, _ = built("paint-demo.spec.json")
    label = next(e for e in events(over) if shown_text(e) == "TRAVELED AS FAR AS")
    for y, match in ((1000, "TRAVELED AS FAR AS .* hides behind"), (600, "number .* meets its label")):
        moved = re.sub(r"\\pos\((\d+),[\d.]+\)", rf"\\pos(\1,{y})", label)
        with pytest.raises(AssertionError, match=match):
            render.check_overlays(scenes, under, over.replace(label, moved), captions, "moved")


def test_art_fills_the_whole_frame() -> None:
    scenes, under, over, _, _ = built("sample-65s.spec.json")
    assert "\\clip(" not in under + over, "a clip cuts the art at a hard edge inside the frame"
    _, layer = next(render.layer_frames(scenes, 1))
    assert layer.shape[:2] == (HEIGHT // render.LAYER_DIV, WIDTH // render.LAYER_DIV)
    args = render.render_args(Path("u"), Path("o"), Path("c"), Path("v"), Path("x.mp4"), {}, 10)
    assert args[args.index("-s") + 1] == f"{WIDTH // render.LAYER_DIV}x{HEIGHT // render.LAYER_DIV}"
    assert "overlay=0:0:" in args[args.index("-filter_complex") + 1]


def test_captions_are_plain_low_and_outlined() -> None:
    _, _, _, captions, _ = built("sample-65s.spec.json")
    assert "\\p1" not in captions
    style = next(ln for ln in captions.splitlines() if ln.startswith("Style:")).split(",")
    assert style[5] == f"&H00{render.PAL['bg'][4:6]}{render.PAL['bg'][2:4]}{render.PAL['bg'][0:2]}"
    assert 0 < float(style[16]) <= 6  # a thin outline in the background colour, no box
    for _, _, (_, y0, _, y1) in render.caption_rects(captions):
        assert (y0 + y1) / 2 > constants.CAPTION_POS_Y
        assert y1 <= constants.SAFE_BOTTOM_PX


@pytest.mark.parametrize("gone", [(), CI_GONE])
def test_water_subjects_sit_in_and_on_the_water(gone: tuple[str, ...]) -> None:
    scenes, _, _, _, _ = built("sample-65s.spec.json", gone)
    seen = set()
    for sc in (s for s in scenes if s.water):
        for m in sc.members:
            for inst in m.insts:
                top, bottom = inst.y - inst.height, inst.y
                if m.place == "in_water":
                    assert top > render.WATER_Y, f"{m.id} pokes above the surface"
                if m.place == "on_water":
                    assert render.WATER_Y < bottom < render.WATER_Y + 0.3 * inst.height, f"{m.id} floats"
                seen.add((m.id, m.place))
    assert {("whale", "in_water"), ("squid", "in_water")} <= seen


def test_waves_run_to_the_frame_bottom_in_every_shot() -> None:
    scenes, under, _, _, _ = built("sample-65s.spec.json")
    a, b = scenes[0].a, scenes[0].b
    ground = [e for e in events(under) if e.startswith(f"Dialogue: {render.U_GROUND},")]
    shown = [e for e in ground if a <= render.secs(e.split(",")[1]) < b]
    covered = sum(render.secs(e.split(",")[2]) - render.secs(e.split(",")[1]) for e in shown)
    globe_s = sum(1 for k in scenes[0].cams if scenes[0].globe_on(k / FPS)) / FPS
    assert covered >= b - a - globe_s - 0.1, "a shot outside the globe lost its water"
    for e in shown:
        ys = [float(v) for v in re.findall(r"-?[\d.]+", e.split("\\p1}", 1)[1])[1::2]]
        assert max(ys) >= HEIGHT - 120, f"waves stop at y {max(ys):.0f}"


def test_globe_is_large_and_zooms_in_on_its_cue() -> None:
    scenes, _, _, _, timings = built("sample-65s.spec.json")
    sc = scenes[0]
    assert sc.globe_on(spoken_at(timings, "southern"))
    info = sc.locate[0]

    def radius(u: float) -> float:
        xs = [float(v) for v in globe.paths(info, u, render.FOCUS)["disc"].split()[1::3]]
        return (max(xs) - min(xs)) / 2

    assert radius(0.0) >= 340
    assert radius(globe.GLOBE_S) >= 1.3 * radius(0.0)


SPOKEN_DATES = {"sample-65s.spec.json": (("1997", ""),), "paint-demo.spec.json": (("2013", "december"),)}
SPOKEN_DATES["sample-65s.spec.json"] += (("2005", ""),)


def path_box(e: str) -> render.Rect:
    nums = [float(v) for v in re.findall(r"-?[\d.]+", e.split("\\p1}", 1)[1].split("{")[0])]
    return min(nums[0::2]), min(nums[1::2]), max(nums[0::2]), max(nums[1::2])


def inside_box(r: render.Rect, box: render.Rect) -> bool:
    return box[0] <= r[0] and box[1] <= r[1] and r[2] <= box[2] and r[3] <= box[3]


def calendar_frames(over: str, c: dict) -> list[tuple[float, tuple[str, ...]]]:
    """What calendar `c` shows in each frame it is on, read from the drawn events: (time, the texts no
    drawing on a higher layer meets). Round 9: a text half covered by a page above it fails, since half a
    date is not a date. Text boxes are trimmed by LINE_ALLOW (their line height pads them)."""
    region = render.pad(c["rect"], 20)
    mine = []
    for e in events(over):
        s, t = render.secs(e.split(",")[1]), render.secs(e.split(",")[2])
        if t <= c["start"] or s >= c["end"]:
            continue
        layer = int(e.split(",")[0].split()[1])
        if "\\p1}" in e:
            if inside_box(path_box(e), region):
                mine.append((s, t, layer, "", path_box(e)))
        elif "\\pos(" in e and inside_box(render.text_rects(e)[0], region):
            mine.append((s, t, layer, shown_text(e), render.pad(render.text_rects(e)[0], -render.LINE_ALLOW)))
    out = []
    for k, _, _ in render.frame_spans(c["start"], c["end"]):
        t = k / FPS
        live = [x for x in mine if x[0] <= t < x[1]]
        shown = []
        for _, _, layer, text, r in (x for x in live if x[3]):
            above = [b for _, _, up, kind, b in live if not kind and up > layer and render.overlaps(b, r)]
            assert all(inside_box(r, b) for b in above), f"{c['year']}: {text} half covered at {t:.2f}s"
            if not above:
                shown.append(text)
        out.append((t, tuple(shown)))
    return out


def shown_date(texts: tuple[str, ...], month: str) -> tuple[str, str]:
    """The one date a frame shows: one year, and with a month, one month."""
    years = [x for x in texts if re.fullmatch(r"\d{4}", x)]
    months = [x for x in texts if x.lower() in render.MONTHS]
    assert len(years) == 1 and len(months) == (1 if month else 0), f"shows {texts}"
    return years[0], months[0] if months else ""


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_calendar_counts_up_to_each_spoken_date(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Owner, round 8: the calendar flips through the years like a flip calendar, from 6 to 10 years
    before (months, for a month and year), and lands on the spoken date on its word, then holds. Only
    spoken dates, never a counter's number. Round 9: read from what each frame shows."""
    scenes, _, over, _, timings = built(spec_name, gone, shapes)
    placed = {(c["year"], c["month"]) for sc in scenes for c in sc.calendars if c["rect"]}
    assert placed == set(SPOKEN_DATES[spec_name]), f"calendars {placed}"
    for year, month in SPOKEN_DATES[spec_name]:
        cue = spoken_at(timings, year)
        c = next(c for sc in scenes for c in sc.calendars if c["rect"] and c["year"] == year)
        shown = [(t, shown_date(texts, month)) for t, texts in calendar_frames(over, c)]
        pages = [(t, d) for j, (t, d) in enumerate(shown) if not j or d != shown[j - 1][1]]
        land = next(t for t, d in pages if d == (year, month.upper()))
        assert abs(land - cue) <= 1 / FPS, f"{year}: lands at {land:.2f}s, word at {cue:.2f}s"
        assert shown[-1][1] == (year, month.upper()), f"{year}: ends on {shown[-1][1]}"
        assert 7 <= len(pages) <= 11, f"{year}: {len(pages)} pages"
        if month:
            order = [int(y) * 12 + render.MONTHS.index(m.lower()) for _, (y, m) in pages]
        else:
            order = [int(y) for _, (y, _) in pages]
        assert order == list(range(order[-1] - len(order) + 1, order[-1] + 1)), f"{year}: {pages}"
        starts = [t for t, _ in pages]
        assert max(b - a for a, b in zip(starts, starts[1:], strict=False)) <= 4 / FPS + 1e-6, "flips slowly"


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_calendar_shows_a_readable_date_in_every_frame(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Orchestrator, round 8 (run 47745773251): each page's text showed for one frame, then the falling
    page left it blank for one or two (1995, blank, 1996, blank). In every frame of the flip one whole
    date shows: the outgoing page's on the falling page, the incoming page's under it, never half of
    either; and the page does move."""
    scenes, _, over, _, _ = built(spec_name, gone, shapes)
    for c in (c for sc in scenes for c in sc.calendars if c["rect"]):
        frames_ = calendar_frames(over, c)
        for t, texts in frames_:
            assert shown_date(texts, c["month"]), f"{c['year']} at {t:.2f}s"
        flips = {
            render.secs(e.split(",")[1])
            for e in events(over)
            if e.startswith(f"Dialogue: {render.O_CAL_FLIP},")
            and c["start"] <= render.secs(e.split(",")[1]) < c["t"]
        }
        assert len(flips) >= 6, f"{c['year']}: the page does not flip"


def test_check_catches_a_blank_calendar_frame() -> None:
    scenes, under, over, captions, _ = built("sample-65s.spec.json")
    blank = "\n".join(
        ln for ln in over.splitlines() if not ln.startswith(f"Dialogue: {render.O_CAL_FLIP_TEXT},")
    )
    with pytest.raises(AssertionError, match="calendar .* shows"):
        render.check_overlays(scenes, under, blank, captions, "blank")


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_calendar_sits_in_free_space(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Owner, round 8: the calendar covered the iceberg's top, and sat where lines were cut. It goes only
    in free space beside the subjects, sized to fit, in the safe zone under the headline and over the
    captions: no subject silhouette, no text box and no line-cut box meets it in any frame it shows."""
    scenes = built(spec_name, gone, shapes)[0]
    for i, sc in enumerate(scenes):
        head = max(r[3] for r in headline_rects(sc))
        for c in (c for c in sc.calendars if c["rect"]):
            r, where = c["rect"], f"{spec_name} scene {i + 1} {c['year']}"
            assert constants.SAFE_LEFT_PX <= r[0] and r[2] <= constants.SAFE_RIGHT_PX, f"{where}: {r}"
            assert head < r[1] and r[3] <= render.FIT_BOTTOM, f"{where}: {r}"
            for t, cam, _ in frames(sc):
                if not c["start"] <= t < c["end"]:
                    continue
                for m, inst, s in render.shown_subjects(sc, t):
                    for body in render.silhouette(m, inst, s, cam):
                        assert not render.overlaps(body, r), f"{where}: on {m.id} at {t:.2f}s"
                cut = next((b for b in sc.cuts_at(t) if render.overlaps(b, r)), None)
                assert cut is None, f"{where}: on a line gap {cut} at {t:.2f}s"
                assert not sc.globe_on(t), f"{where}: over the globe at {t:.2f}s"


def test_check_catches_a_calendar_on_a_subject() -> None:
    scenes, under, over, captions, _ = built("sample-65s.spec.json")
    i, c = next((i, c) for i, sc in enumerate(scenes) for c in sc.calendars if c["rect"])
    sc = copy.copy(scenes[i])
    t = c["end"] - 0.1
    m, inst, s = render.shown_subjects(sc, t)[0]
    body = render.body_rect(m, inst, s, sc.cams[round(t * FPS)])
    sc.calendars = [{**c, "rect": body}]
    with pytest.raises(AssertionError, match="calendar"):
        render.check_overlays([*scenes[:i], sc, *scenes[i + 1 :]], under, over, captions, "moved")


def test_grid_is_large_centred_and_whole_in_every_frame() -> None:
    scenes, _, _, _, _ = built("sample-65s.spec.json")
    sc = scenes[-1]
    for cam in sc.cams.values():
        pts = [cam(x + dx, y + dy) for x, y, c in sc.cells for dx in (0, c) for dy in (0, c)]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        assert min(xs) >= 0 and max(xs) <= WIDTH and min(ys) >= 0 and max(ys) <= HEIGHT
        assert abs((min(xs) + max(xs)) / 2 - WIDTH / 2) <= 2
        assert max(xs) - min(xs) >= 490, f"grid only {max(xs) - min(xs):.0f} px wide (446 before round 6b)"
    m, side = sc.members[0], sc.cells[0][2]
    for inst in m.insts:  # round 6: each droplet fills its cell, not 0.78 of it
        x0, y0, x1, y1 = render.body_rect(
            m, inst, render.State(inst.x, inst.y, 1, 0, "plain", 0, None), sc.home
        )
        assert max(x1 - x0, y1 - y0) >= 0.85 * side, "droplet small in its cell"
        assert x1 - x0 <= side and y1 - y0 <= side, "droplet spills out of its cell"


def test_grid_counter_label_sits_beside_the_number() -> None:
    """Owner decision (round 6): in a grid scene the label shares the number's row, so the grid gets the
    label's old row. Other counter scenes keep the label under the number."""
    scenes, _, over, _, _ = built("sample-65s.spec.json")
    texts = [e for e in events(over) if "\\p1" not in e]
    for sc in (s for s in scenes if s.counter and s.label):
        mine = [e for e in texts if sc.counter_t - 1 / FPS <= render.secs(e.split(",")[1]) < sc.b]
        label = next(e for e in mine if shown_text(e) == sc.label)
        (lx0, ly0, lx1, ly1) = render.text_rects(label)[0]
        numbers = [r for e in mine if "\\move(" in e for r in render.text_rects(e)]
        if not sc.grid:
            assert f"\\pos({render.COUNTER_LABEL_POS[0]},{render.COUNTER_LABEL_POS[1]})" in label
            continue
        assert constants.SAFE_LEFT_PX <= lx0 and lx1 <= constants.SAFE_RIGHT_PX, "label leaves the safe zone"
        for n in numbers:
            assert n[1] < (ly0 + ly1) / 2 < n[3], "label not on the number's row"
            assert not render.overlaps(n, (lx0, ly0, lx1, ly1)), "label meets the number"
            assert constants.SAFE_LEFT_PX <= n[0] and n[2] <= constants.SAFE_RIGHT_PX, (
                "number leaves the safe zone"
            )
        top = min(y for _, y, _ in sc.cells)
        assert max(r[3] for r in [*numbers, (lx0, ly0, lx1, ly1)]) <= top, "the grid runs under the counter"


# not the REAL_ASPECT case: a lone iceberg 1.6 wide per unit of height stops at FIT_SIZE_MAX, 0.53 of the
# height and 640 px wide, as it was in round 6's render; the owner did not ask for it larger
@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES[:3])
def test_subjects_fill_the_space_between_headline_and_captions(
    spec_name: str, gone: tuple[str, ...], shapes: tuple
) -> None:
    """Round 6: no empty lower half. At the home camera the subjects sit centred between the scene's top
    line and the captions, a clear gap over the captions, and fill the height or the frame width."""
    scenes = built(spec_name, gone, shapes)[0]
    for i, sc in enumerate(scenes):
        if sc.grid:
            continue
        rects = [  # at rest, and where a slider ends up: its slide room is part of the layout
            render.body_rect(m, inst, render.State(inst.x + dx, inst.y, 1, 0, "plain", 0, None), sc.home)
            for m in sc.members
            for inst in m.insts
            for dx in (0.0, render.slide_dx(m, sc.b))
        ]
        top, bottom = min(r[1] for r in rects), max(r[3] for r in rects)
        width = max(r[2] for r in rects) - min(r[0] for r in rects)
        lo, hi = sc.top_line, render.CAPTION_TOP
        where = f"{spec_name} scene {i + 1}"
        assert bottom <= hi - 30, f"{where}: subjects end at {bottom:.0f}, on the captions"
        assert top >= lo, f"{where}: subjects start at {top:.0f}, over the top line"
        assert abs((top + bottom) / 2 - (lo + hi) / 2) <= 45, f"{where}: off centre {top:.0f}..{bottom:.0f}"
        fill = (bottom - top) / (hi - lo)
        assert fill >= 0.7 or width >= 0.75 * WIDTH, f"{where}: fills {fill:.2f} high, {width:.0f} px wide"


def test_counter_scene_ship_is_larger() -> None:
    """The owner's case: the ship alone under "APART" (hydrophones dropped) was 200 px tall in round 5."""
    sc = built("sample-65s.spec.json", CI_GONE)[0][1]
    ship = next(m for m in sc.members if m.id == "ship")
    assert ship.insts[0].height >= 1.3 * 200


@pytest.mark.parametrize("name", list(key_check.cases()))
def test_key_check(name: str) -> None:
    """Round 6: a JPEG chroma fringe on the edges keys; a tinted pocket, a card or a cut subject do not."""
    img, want_ok = key_check.cases()[name]
    assert sprites.key(img)[2]["ok"] == want_ok


# ---------- round 7: headline, oversized subjects, moving edges, lines through labels ----------


def headline_rects(sc: render.Scene) -> list[render.Rect]:
    return [r for e in render.statement(sc.text, sc.a, sc.b) for r in render.text_rects(e)]


def label_boxes(sc: render.Scene, over: str) -> list[tuple[float, float, render.Rect, str]]:
    label = sc.label
    return [
        (sc.counter_t, sc.b, r, "label")
        for e in events(over)
        if label and shown_text(e) == label and sc.counter_t - 1 / FPS <= render.secs(e.split(",")[1]) < sc.b
        for r in render.text_rects(e)
    ]


def frames(sc: render.Scene):  # noqa: ANN201
    """(t, camera, shot) for every frame the scene draws its subjects (not under the globe)."""
    for k, cam in sorted(sc.cams.items()):
        t = k / FPS
        if not sc.globe_on(t):
            yield t, cam, sc.shot_at(k)


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_subjects_never_meet_the_headline(spec_name: str, gone: tuple[str, ...], shapes: tuple) -> None:
    """Owner, round 7: B scenes 1, 4 and 5 zoomed on the hydrophone and pushed the ship up under the
    headline. The subject zone starts under the real headline box, and no subject (crack piece included)
    meets that box in any frame, through every camera."""
    scenes = built(spec_name, gone, shapes)[0]
    for i, sc in enumerate(scenes):
        head = headline_rects(sc)
        where = f"{spec_name} scene {i + 1}"
        assert sc.region[0] >= max(r[3] for r in head) + 20, f"{where}: zone starts on the headline"
        for t, cam, _ in frames(sc):
            for m, inst, s in render.shown_subjects(sc, t):
                for body in render.silhouette(m, inst, s, cam):
                    hit = next((r for r in head if render.overlaps(body, r)), None)
                    assert hit is None, f"{where}: {m.id} {body} meets the headline {hit} at {t:.2f}s"


def test_check_catches_a_subject_behind_the_headline() -> None:
    scenes, under, over, captions, _ = built("sample-65s.spec.json")
    sc = scenes[0]
    line = render.statement(sc.text, sc.a, sc.b)[0]
    _, _, s = render.shown_subjects(sc, sc.a + 0.5)[0]
    m, inst = render.shown_subjects(sc, sc.a + 0.5)[0][:2]
    x0, y0, x1, y1 = render.body_rect(m, inst, s, sc.cams[round((sc.a + 0.5) * FPS)])
    moved = re.sub(r"\\pos\(([\d.]+),[\d.]+\)", rf"\\pos({(x0 + x1) / 2:.0f},{(y0 + y1) / 2:.0f})", line)
    assert line in over and moved != line
    with pytest.raises(AssertionError, match="headline .* hides behind"):
        render.check_overlays(scenes, under, over.replace(line, moved), captions, "moved")


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_lines_stay_out_of_the_headline_and_counter_labels(
    spec_name: str, gone: tuple[str, ...], shapes: tuple
) -> None:
    """Owner, round 7: in paint-demo the wind and ground lines cut through 'ROCKS MOVING AT ONCE' and
    'STRONG WINDS?'. Backdrop lines (and the waterline) stop at the headline and label boxes too."""
    scenes, under, over, _, _ = built(spec_name, gone, shapes)
    boxes = [(sc.a, sc.b, r, "headline") for sc in scenes for r in headline_rects(sc)]
    boxes += [b for sc in scenes if sc.counter for b in label_boxes(sc, over)]
    assert any(name == "label" for *_, name in boxes)
    render.check_lines(scenes, under, over, boxes, spec_name)


def test_ice_edges_are_cut_lines_not_outlines() -> None:
    """Round 7: the ice sheet's border redrew the horizon through PA scene 6's label. Its fills have no
    border; edges, cracks and glints are lines on U_ICE_LINE, which check_lines reads."""
    _, under, _, _, _ = built("paint-demo.spec.json")
    ice = [
        e
        for e in events(under)
        if e.startswith((f"Dialogue: {render.U_ICE},", f"Dialogue: {render.U_ICE_MOVING},"))
    ]
    assert ice and all("\\bord0" in e for e in ice), "an ice fill draws its own border"
    assert any(e.startswith(f"Dialogue: {render.U_ICE_LINE},") for e in events(under))


def test_check_catches_a_line_through_the_headline() -> None:
    scenes, under, over, captions, _ = built("paint-demo.spec.json")
    sc = scenes[1]
    _, y0, _, y1 = headline_rects(sc)[0]
    y = (y0 + y1) / 2
    wave = render.shape(sc.a, sc.b, render.U_GROUND, sprites.stroke([(0, y), (WIDTH, y + 4)], 3), "000000")
    with pytest.raises(AssertionError, match="line crosses headline"):
        render.check_overlays(scenes, under + wave + "\n", over, captions, "wave")


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_group_subjects_are_capped_and_side_by_side(
    spec_name: str, gone: tuple[str, ...], shapes: tuple
) -> None:
    """Owner, round 7: in B scenes 1 and 4 the hydrophone (one big cylinder) dominated the frame, stacked
    under the ship. In a scene of two or more cast ids no subject is laid out over SUBJECT_MAX_H x
    SUBJECT_MAX_W px. Round 8 (owner: 1.4 to 1.6 times larger): the caps grew, and two ids never stack in
    one column; one over the ground or waterline and one under it may share x (staggered), their boxes
    apart. Round 10 (owner: the camera must move): the caps bind the layout, not a close-up, which held
    every group member at zoom 1.0; a zoomed target fits the safe width and the subject zone instead."""
    scenes = built(spec_name, gone, shapes)[0]
    assert render.SUBJECT_MAX_H <= 0.5 * (render.FIT_BOTTOM - render.HEADLINE_BOTTOM)
    assert render.SUBJECT_MAX_W <= 0.8 * WIDTH
    for i, sc in enumerate(scenes):
        if len(sc.members) < 2:
            continue
        where = f"{spec_name} scene {i + 1}"
        for m in sc.members:
            for inst in m.insts:
                assert inst.height <= render.SUBJECT_MAX_H + 0.5, f"{where}: {m.id} {inst.height:.0f} px tall"
                assert m.width(inst) <= render.SUBJECT_MAX_W + 0.5, (
                    f"{where}: {m.id} {m.width(inst):.0f} wide"
                )
        for t, cam, sh in frames(sc):
            if sh.target is None or cam.z <= 1.0:
                continue
            for k, inst in enumerate(sh.target.insts):
                if render.state(sh.target, k, t) is None:
                    continue
                assert inst.height * cam.z <= sc.region[1] - sc.region[0] + 1, (
                    f"{where}: zoom on {sh.target.id} at {t:.2f}s"
                )
                safe_w = render.X_RANGE[1] - render.X_RANGE[0]
                assert sh.target.width(inst) * cam.z <= safe_w + 1, f"{where}: {t:.2f}s"
        if len(sc.members) == 2:
            boxes = []
            for m in sc.members:
                rects = [
                    render.body_rect(
                        m, inst, render.State(inst.x + dx, inst.y, 1, 0, "plain", 0, None), sc.home
                    )
                    for inst in m.insts
                    for dx in (0.0, render.slide_dx(m, sc.b))
                ]
                boxes.append(tuple(f(r[j] for r in rects) for j, f in enumerate((min, min, max, max))))
            a, b = boxes
            assert not render.overlaps(a, b), f"{where}: {sc.members[0].id} and {sc.members[1].id} meet"
            gap = abs((a[0] + a[2]) / 2 - (b[0] + b[2]) / 2)
            if all(m.count == 1 for m in sc.members):  # a row of instances spans the width anyway
                assert gap >= 0.2 * (render.X_RANGE[1] - render.X_RANGE[0]), f"{where}: one column {boxes}"


def test_group_subjects_are_larger_than_round_7() -> None:
    """Owner, round 8: after round 7 the art was too small. With the keyed sprites' shapes, B scenes 1, 4
    and 5 had a 210 px ship and a 210 px hydrophone; PA scene 3's ghost rock was 210 px."""
    sample = built("sample-65s.spec.json", (), REAL_ASPECT)[0]
    for i in (0, 3, 4):
        for m in sample[i].members:
            assert m.insts[0].height >= 1.4 * 210, f"B scene {i + 1}: {m.id} {m.insts[0].height:.0f} px"
    rock = next(m for m in built("paint-demo.spec.json")[0][2].members if m.id == "rock")
    assert rock.insts[0].height >= 1.4 * 210, f"ghost rock {rock.insts[0].height:.0f} px"


def theory_boxes(over: str) -> list[tuple[float, float, render.Rect, str]]:
    return [
        (render.secs(e.split(",")[1]), render.secs(e.split(",")[2]), r, "theory")
        for e in events(over)
        if "\\p1" not in e and shown_text(e) == "THEORY"
        for r in render.text_rects(e)
    ]


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_subjects_and_lines_stay_off_the_theory_tag(
    spec_name: str, gone: tuple[str, ...], shapes: tuple
) -> None:
    """Owner, round 8: in paint-demo scene 3 the ghost UFO sat on 'THEORY'. The tag gets the counter
    label's rule: no subject behind it while it shows, and backdrop lines stop at it."""
    scenes, under, over, _, _ = built(spec_name, gone, shapes)
    tags = theory_boxes(over)
    assert tags
    for i, sc in enumerate(scenes):
        for t, cam, _ in frames(sc):
            live = [r for a, b, r, _ in tags if a <= t < b]
            for m, inst, s in render.shown_subjects(sc, t):
                for body in render.silhouette(m, inst, s, cam):
                    hit = next((r for r in live if render.overlaps(body, r)), None)
                    assert hit is None, f"{spec_name} scene {i + 1}: {m.id} on THEORY at {t:.2f}s"
    render.check_lines(scenes, under, over, tags, spec_name)


def test_text_rects_count_letter_spacing() -> None:
    tag = render.theory_tag(0, 1)
    x0, _, x1, _ = render.text_rects(tag)[0]
    plain = render.text_rects(tag.replace("\\fsp8", ""))[0]
    assert (x1 - x0) - (plain[2] - plain[0]) == pytest.approx(8 * len("THEORY"))


def test_check_catches_a_subject_behind_the_theory_tag() -> None:
    scenes, under, over, captions, _ = built("paint-demo.spec.json")
    sc = scenes[2]
    tag = next(e for e in events(over) if shown_text(e) == "THEORY")
    t = (render.secs(tag.split(",")[1]) + render.secs(tag.split(",")[2])) / 2
    m, inst, s = next(x for x in render.shown_subjects(sc, t) if x[0].id == "rock")
    x0, y0, x1, y1 = render.body_rect(m, inst, s, sc.cams[round(t * FPS)])
    moved = re.sub(r"\\pos\([\d.]+,[\d.]+\)", f"\\\\pos({(x0 + x1) / 2:.0f},{(y0 + y1) / 2:.0f})", tag)
    with pytest.raises(AssertionError, match="THEORY .* hides behind"):
        render.check_overlays(scenes, under, over.replace(tag, moved), captions, "moved")


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_moving_subjects_clear_the_captions_whole_in_wide_shots(
    spec_name: str, gone: tuple[str, ...], shapes: tuple
) -> None:
    """Owner, round 7: B scene 6's ice shard (the crack piece) fell onto the caption 'No'. In a wide shot a
    subject that can move during its beat keeps its whole silhouette, crack piece included, off every
    caption shown with it."""
    scenes, _, _, captions, _ = built(spec_name, gone, shapes)
    caps = render.caption_rects(captions)
    for i, sc in enumerate(scenes):
        for t, cam, sh in frames(sc):
            live = [c for a, b, c in caps if a <= t < b]
            if sh.kind != "wide" or not live:
                continue
            for m, inst, s in render.shown_subjects(sc, t):
                if not render.can_move(m, t):
                    continue
                for body in render.silhouette(m, inst, s, cam):
                    hit = next((c for c in live if render.overlaps(body, c)), None)
                    assert hit is None, (
                        f"{spec_name} scene {i + 1}: {m.id} {body} on caption {hit} at {t:.2f}s"
                    )


def test_check_catches_a_caption_on_a_moving_edge() -> None:
    """A caption on the bottom edge of a moving subject in a wide shot fails, though it misses the centre."""
    scenes, under, over, captions, _ = built("sample-65s.spec.json", (), REAL_ASPECT)
    sc = next(s for s in scenes if any(m.id == "iceberg" for m in s.members))
    ice = next(m for m in sc.members if m.id == "iceberg")
    t, cam = next(
        (t, cam)
        for t, cam, sh in frames(sc)
        if sh.kind == "wide" and render.can_move(ice, t) and render.state(ice, 0, t) is not None
    )
    x0, y0, x1, y1 = render.body_rect(ice, ice.insts[0], render.state(ice, 0, t), cam)
    line = next(e for e in events(captions))
    head, rest = line.split(",", 3)[0], line.split(",", 3)[3]
    stamp = [f"0:{int(v // 60):02d}:{v % 60:05.2f}" for v in (t - 0.1, t + 0.1)]
    half = constants.CAPTION_FONT_SIZE * render.CAP_LINE / 2
    rest = re.sub(r"\\pos\(([\d.]+),[\d.]+\)", rf"\\pos({(x0 + x1) / 2:.0f},{y1 + half - 10:.0f})", rest)
    one = "\n".join(ln for ln in captions.splitlines() if not ln.startswith("Dialogue:"))
    one += f"\n{head},{stamp[0]},{stamp[1]},{rest}\n"
    cap = render.caption_rects(one)[0][2]
    assert not render.overlaps(render.centre_box((x0, y0, x1, y1)), cap)
    with pytest.raises(AssertionError, match="caption .* covers iceberg"):
        render.check_overlays(scenes, under, over, one, "edge")


# ---------- round 8: rings, calendar, larger subjects, theory tag, globe, repeated label ----------


def test_counter_label_never_repeats_the_headline() -> None:
    """Owner, round 8: 'HEARD 3,219+ KM APART' and then 'APART' under the number. A label whose whole
    phrase the headline already shows is dropped; any other label stays."""
    for spec_name in ("sample-65s.spec.json", "paint-demo.spec.json"):
        scenes, _, over, _, _ = built(spec_name)
        shown = {shown_text(e) for e in events(over) if "\\p1" not in e}
        for sc in (s for s in scenes if s.counter):
            words = sc.spec["counter_label"].upper()
            heads = re.sub(r"[^\w ]", "", " ".join(shown_text(e) for e in sc.headline))
            repeated = f" {words} " in f" {heads} "
            assert sc.label == ("" if repeated else words), f"{spec_name}: label {sc.label!r}"
            assert repeated or words in shown, f"{spec_name}: {words} not shown"
    assert built("sample-65s.spec.json")[0][1].label == ""  # APART
    paint = built("paint-demo.spec.json")[0]
    assert paint[1].label == "" and paint[4].label == "ROCKS MOVING AT ONCE"  # UP TO is dropped


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES[1:])
def test_ripples_show_beside_floating_subjects(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Round 8: the rings sit under the sprites, so a ripple centred under the larger ship's hull would
    never show. Ripples start at the ends of whatever floats, and fade almost out before they vanish."""
    assert int(render.RING_FADES[-1], 16) >= 0xD0
    for sc in (s for s in built(spec_name, gone, shapes)[0] if s.spec["particles"] == "ripples"):
        for k in sorted(sc.cams)[::5]:
            cam = sc.cams[k]
            hulls = [
                render.body_rect(m, i, s, cam)
                for m in sc.members
                if m.place == "on_water"
                for n, i in enumerate(m.insts)
                if (s := render.state(m, n, k / FPS))
            ]
            for cx, _, _, _, _ in sc._ripples(k):
                assert not any(h[0] + 1 < cx < h[2] - 1 for h in hulls), f"a ripple under a hull at {k}"


def straight_runs(path: str) -> list[float]:
    """Lengths of the straight runs (direction within 3 degrees) along every subpath of a drawing."""
    runs = []
    for sub in path.split("m ")[1:]:
        nums = [float(v) for v in re.findall(r"-?[\d.]+", sub)]
        pts = np.array(nums).reshape(-1, 2)
        pts = np.vstack([pts, pts[:1]])
        seg = np.diff(pts, axis=0)
        seg = seg[np.hypot(*seg.T) > 0.5]
        ang, length, run = np.degrees(np.arctan2(seg[:, 1], seg[:, 0])), np.hypot(*seg.T), 0.0
        for j in range(len(seg)):
            turn = abs((ang[j] - ang[j - 1] + 180) % 360 - 180) if j else 0.0
            run = run + length[j] if turn <= 3 else length[j]
            runs.append(run)
    return runs


def test_globe_ocean_highlight_has_no_straight_cut_edge() -> None:
    """Owner, round 8: the South Pacific lit up as a flat-topped blob with a hard straight edge. Natural
    Earth bounds an ocean with straight lines (the equator, 60.5 S, the 180 meridian seam). The highlight
    is a soft cap round the ocean's middle, the land drawn over it, with no border and no straight run."""
    info = globe.find("South Pacific Ocean")
    lon, lat, _ = info["target"]
    assert -170 <= lon <= -100 and -45 <= lat <= -15, f"centred on {lon:.0f}, {lat:.0f}"
    places = [
        s["locate"]["place"]
        for name in ("sample-65s.spec.json", "paint-demo.spec.json")
        for s in render.load_spec(name)[0]["scenes"]
        if "locate" in s
    ]
    # every lit country: Antarctica's pole seam drew a spoke from the pole. States and a country lit
    # under its state keep their real straight borders (California and Nevada, the 49th parallel)
    for place in places:
        p_info = globe.find(place)
        for u in (globe.COUNTRY_AT, globe.ZOOM_AT, globe.GLOBE_S):
            p = globe.paths(p_info, u, render.FOCUS)
            if p_info["kind"] == "country":
                assert max(straight_runs(p["country"])) <= 60, f"{place}: a straight edge at {u}"
    for u in (globe.COUNTRY_AT, globe.ZOOM_AT, globe.GLOBE_S):
        caps = globe.paths(info, u, render.FOCUS)["marine"]
        assert caps, f"no highlight at {u}"
        for path, _ in caps:
            assert max(straight_runs(path)) <= 60, f"a straight edge {max(straight_runs(path)):.0f} px at {u}"
    _, _, over, _, _ = built("sample-65s.spec.json")
    accent = f"\\1c{render.ass_colour(render.PAL['accent'])}"
    lit = [
        e
        for e in events(over)
        if e.startswith(f"Dialogue: {render.O_GLOBE},") and accent in e and "\\bord1.5" not in e
    ]
    assert lit and all("\\bord0" in e for e in lit), "the ocean highlight has a border"
    stamp = lit[0].split(",")[1]
    frame = [e for e in events(over) if e.startswith(f"Dialogue: {render.O_GLOBE},{stamp},")]
    land = next(i for i, e in enumerate(frame) if "\\bord1.5" in e)
    assert frame.index(lit[0]) < land, "the land is not drawn over the ocean highlight"


def layer_events(ass: str, layer: int, a: float, b: float) -> list[str]:
    return [
        e
        for e in events(ass)
        if e.startswith(f"Dialogue: {layer},") and a <= render.secs(e.split(",")[1]) < b
    ]


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_rings_are_thin_fading_spaced_and_whole(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Owner, round 8: the ripples by the ship were thick black overlapping ellipses like ink blobs, and the
    hydrophones' spread rings thick orange arcs cut off by the frame, over the subjects. Every expanding
    ring is now thin, under the sprites, fades as it grows, stays whole inside the frame and off the
    text boxes, and rings of different sources never overlap."""
    scenes, under, over, _, _ = built(spec_name, gone, shapes)
    assert render.RING_W < render.LINE_PX
    seen = 0
    for i, sc in enumerate(scenes):
        where = f"{spec_name} scene {i + 1}"
        for k in sorted(sc.cams)[::3]:
            rings = sc.rings_at(k)
            seen += len(rings)
            groups: dict[tuple[float, float], list] = {}
            for cx, cy, rx, ry, fade in rings:
                box = (
                    cx - rx - render.RING_W,
                    cy - ry - render.RING_W,
                    cx + rx + render.RING_W,
                    cy + ry + render.RING_W,
                )
                assert 0 <= box[0] and box[2] <= WIDTH and 0 <= box[1] and box[3] <= HEIGHT, f"{where}: {box}"
                hit = next((c for c in sc.cuts_at(k / FPS) if render.overlaps(box, c)), None)
                assert hit is None, f"{where}: ring {box} meets {hit} at {k / FPS:.2f}s"
                groups.setdefault((cx, cy), []).append((rx, ry, fade))
            for rs in groups.values():
                fades = [f for _, _, f in sorted(rs)]
                assert fades == sorted(fades), f"{where}: a larger ring is less faded"
            outer = [(c, max(rx for rx, _, _ in rs), max(ry for _, ry, _ in rs)) for c, rs in groups.items()]
            for j, (c, rx, ry) in enumerate(outer):
                for d, sx, sy in outer[j + 1 :]:
                    assert abs(c[0] - d[0]) >= rx + sx or abs(c[1] - d[1]) >= ry + sy, (
                        f"{where}: rings overlap"
                    )
        if sc.spec["particles"] == "ripples" or any(s[1] == "spread" for m in sc.members for s in m.segs):
            assert layer_events(under, render.U_RING, sc.a, sc.b), f"{where}: no rings under the sprites"
            assert not layer_events(over, render.O_RING, sc.a, sc.b), f"{where}: rings over the sprites"
            fades = {e.split("\\1a&H")[1][:2] for e in layer_events(under, render.U_RING, sc.a, sc.b)}
            assert len(fades) >= 2, f"{where}: the rings do not fade"
    assert seen or spec_name == "paint-demo.spec.json"


# ---------- round 9: globe clear of the text, ocean fade, counter number, safe frame, cut timing ----------


def subpaths(e: str) -> list[np.ndarray]:
    path = e.split("\\p1}", 1)[1].split("{")[0]
    return [
        np.array([float(v) for v in re.findall(r"-?[\d.]+", s)]).reshape(-1, 2) for s in path.split("m ")[1:]
    ]


def globe_extent(live: list[str]) -> render.Rect:
    """The box the globe can show in, read from one frame's drawings: everything on O_GLOBE, trimmed to the
    hole of any drawing above it that covers the whole frame (a mask), the hole's border included."""
    boxes = [path_box(e) for e in live if e.startswith(f"Dialogue: {render.O_GLOBE},")]
    x0, y0 = min(b[0] for b in boxes) - 2, min(b[1] for b in boxes) - 2
    x1, y1 = max(b[2] for b in boxes) + 2, max(b[3] for b in boxes) + 2
    for e in live:
        if int(e.split(",")[0].split()[1]) <= render.O_GLOBE:
            continue
        outer, *holes = subpaths(e)
        covers = outer[:, 0].min() <= 0 and outer[:, 1].min() <= 0
        covers = covers and outer[:, 0].max() >= WIDTH and outer[:, 1].max() >= HEIGHT
        if holes and covers:
            bord = float(re.search(r"\\bord([\d.]+)", e).group(1))
            pts = np.concatenate(holes)
            x0, y0 = max(x0, pts[:, 0].min() - bord), max(y0, pts[:, 1].min() - bord)
            x1, y1 = min(x1, pts[:, 0].max() + bord), min(y1, pts[:, 1].max() + bord)
    return x0, y0, x1, y1


def globe_drawings(over: str, sc: render.Scene) -> dict[int, list[str]]:
    """Each globe frame's drawings over the globe's background, below the calendar and text."""
    out: dict[int, list[str]] = {}
    for e in events(over):
        layer = int(e.split(",")[0].split()[1])
        if "\\p1}" not in e or not render.O_GLOBE <= layer < render.O_CAL:
            continue
        s, t = render.secs(e.split(",")[1]), render.secs(e.split(",")[2])
        for k in range(math.ceil(s * FPS - 1e-9), math.ceil(t * FPS - 1e-9)):
            if sc.globe_on(k / FPS):
                out.setdefault(k, []).append(e)
    return out


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_globe_stays_clear_of_the_headline_and_captions(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Orchestrator, round 8 (run 47745773251): the zoom drew coastlines and fills over '1997: THE SOUTHERN
    PACIFIC' and 'RACETRACK PLAYA'. In every globe frame, at every zoom step, the globe shows only clear
    of the headline and every caption shown with it; and it still zooms in on its place."""
    scenes, _, over, captions, _ = built(spec_name, gone, shapes)
    caps = render.caption_rects(captions)
    globes = [sc for sc in scenes if sc.locate]
    assert globes
    for sc in globes:
        drawn = globe_drawings(over, sc)
        assert len(drawn) >= globe.GLOBE_S * FPS - 2
        for k, live in sorted(drawn.items()):
            box, t = globe_extent(live), k / FPS
            assert min(box[2] - box[0], box[3] - box[1]) >= 680, f"{spec_name}: the globe shrank to {box}"
            texts = headline_rects(sc) + [c for a, b, c in caps if a <= t < b]
            hit = next((r for r in texts if render.overlaps(box, r)), None)
            assert hit is None, f"{spec_name}: the globe {box} meets text {hit} at {t:.2f}s"
        land = [next(path_box(e) for e in drawn[k] if "\\bord1.5" in e) for k in (min(drawn), max(drawn))]
        assert land[1][2] - land[1][0] >= 1.3 * (land[0][2] - land[0][0]), "the globe does not zoom in"


def test_check_catches_a_globe_over_the_headline() -> None:
    scenes, under, over, captions, _ = built("sample-65s.spec.json")
    bare = "\n".join(ln for ln in over.splitlines() if not ln.startswith(f"Dialogue: {render.O_GLOBE_MASK},"))
    with pytest.raises(AssertionError, match="globe"):
        render.check_overlays(scenes, under, bare, captions, "bare")


def test_ocean_highlight_fades_out_toward_its_edge() -> None:
    """Orchestrator, round 8: the South Pacific's highlight read as a flat stamped disc. It is strongest
    at the ocean's middle and fades to almost clear at its edge, with soft (blurred) edges, so it reads
    as the ocean's area, not a pasted circle."""
    scenes, _, over, _, _ = built("sample-65s.spec.json")
    drawn = globe_drawings(over, scenes[0])
    for k in (min(drawn) + round(globe.ZOOM_AT * FPS), max(drawn)):
        lit = [e for e in drawn[k] if e.startswith(f"Dialogue: {render.O_GLOBE},") and "\\bord0" in e]
        assert lit and all("\\blur" in e for e in lit), f"no soft highlight at frame {k}"
        rings = [subpaths(e) for e in lit]
        alphas = [1 - int(re.search(r"\\1a&H(..)&", e).group(1), 16) / 255 for e in lit]
        outer = max((r for rs in rings for r in rs), key=lambda r: np.ptp(r[:, 0]))
        cx, cy, rad = outer[:, 0].mean(), outer[:, 1].mean(), np.ptp(outer[:, 0]) / 2

        def opacity(x: float, y: float, rings: list = rings, alphas: list = alphas) -> float:
            clear = 1.0
            for rs, a in zip(rings, alphas, strict=True):
                if globe._inside(np.array([x]), np.array([y]), rs)[0]:
                    clear *= 1 - a
            return 1 - clear

        edge = [(cx + 0.9 * rad * math.cos(v), cy + 0.9 * rad * math.sin(v)) for v in np.linspace(0, 6, 8)]
        middle = opacity(cx, cy)
        assert middle >= 0.45, f"the middle is faint: {middle:.2f}"
        assert max(opacity(x, y) for x, y in edge) <= 0.5 * middle, "the highlight does not fade out"


def number_boxes(sc: render.Scene, over: str) -> list[tuple[float, float, render.Rect, str]]:
    return [
        (sc.counter_t, sc.b, r, "number")
        for e in events(over)
        if "\\move(" in e and "\\p1" not in e and sc.a <= render.secs(e.split(",")[1]) < sc.b
        for r in render.text_rects(e)
    ]


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_lines_stay_out_of_the_counter_number(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Orchestrator, round 8: in paint-demo scene 6 the ice panel lines crossed '224 m'. Backdrop lines stop
    at the counter's number while it shows, as at its label."""
    scenes, under, over, _, _ = built(spec_name, gone, shapes)
    boxes = [b for sc in scenes if sc.counter for b in number_boxes(sc, over)]
    assert boxes
    render.check_lines(scenes, under, over, boxes, spec_name)


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_counter_cuts_apply_only_while_the_counter_shows(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Round 8, owed: a static label cut box showed its line gap seconds before the label. A counter's
    cut boxes (label and number) are in Scene.cuts_at only from when the counter shows."""
    scenes, _, over, _, _ = built(spec_name, gone, shapes)
    seen = 0
    for sc in (s for s in scenes if s.counter):
        texts = [r for _, _, r, _ in label_boxes(sc, over) + number_boxes(sc, over)]
        for t in (sc.a, sc.counter_t - 2 / FPS):
            if t >= sc.a:  # the headline's cut may meet the number's box; it never holds it
                hit = any(inside_box(r, c) for c in sc.cuts_at(t) for r in texts)
                assert not hit, f"{spec_name}: a counter cut at {t:.2f}s"
        for r in texts:
            assert any(inside_box(r, c) for c in sc.cuts_at(sc.counter_t + 1 / FPS)), f"no cut at {r}"
            seen += 1
    assert seen


def trail_boxes(under: str, sc: render.Scene) -> list[tuple[float, render.Rect]]:
    return [
        (render.secs(e.split(",")[1]), (p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max()))
        for e in layer_events(under, render.U_TRAIL, sc.a, sc.b)
        for p in subpaths(e)
    ]


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_subjects_and_trails_stay_inside_the_safe_frame(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Orchestrator, round 8: in paint-demo scene 6 the right edge cut the second rock, and in scene 5 the
    rock rows' trails ran off the right edge. Through every camera each shown subject and each trail sits
    inside the safe x range, X_RANGE."""
    scenes, under, _, _, _ = built(spec_name, gone, shapes)
    lo, hi = render.X_RANGE[0] - 1, render.X_RANGE[1] + 1
    for i, sc in enumerate(scenes):
        where = f"{spec_name} scene {i + 1}"
        for t, cam, _ in frames(sc):
            for m, inst, s in render.shown_subjects(sc, t):
                for body in render.silhouette(m, inst, s, cam):
                    assert lo <= body[0] and body[2] <= hi, f"{where}: {m.id} {body} at {t:.2f}s"
        for t, box in trail_boxes(under, sc):
            assert lo <= box[0] and box[2] <= hi, f"{where}: a trail {box} at {t:.2f}s"


def test_check_catches_a_subject_cut_by_the_frame_edge() -> None:
    scenes, under, over, captions, _ = built("paint-demo.spec.json")
    sc = copy.copy(scenes[5])
    sc.cams = {k: render.Cam(c.z, c.cx - 300, c.cy) for k, c in sc.cams.items()}
    with pytest.raises(AssertionError, match="safe frame"):
        render.check_overlays([*scenes[:5], sc], under, over, captions, "panned")


DETAIL_FLOOR = 1.35  # round 10: a detail shot is a real close-up, not round 9's 1.03 to 1.08


def shot_frames(sc: render.Scene, sh: render.Shot) -> list[tuple[float, render.Cam]]:
    return [
        (k / FPS, c) for k, c in sorted(sc.cams.items()) if sc.shot_at(k) is sh and not sc.globe_on(k / FPS)
    ]


def home_box(sc: render.Scene, m: render.Member, k: int, ts: list[float]) -> render.Rect:
    """The instance's silhouette and trail over `ts`, through the home camera (screen px at zoom 1)."""
    inst, boxes = m.insts[k], []
    for t in ts:
        s = render.state(m, k, t)
        if s is None or render.entering(m, t):
            continue
        boxes += render.silhouette(m, inst, s, sc.home)
        boxes += [(x, y, x, y) for x, y in (sc.home(*p) for p in render.trail_pts(m, inst, t))]
    return render.union(boxes)


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_detail_shots_zoom_in_on_a_whole_subject(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Owner, round 9: the safe frame cut most detail zooms to about 1.0, and M1 was already too static.
    Every detail shot holds at least DETAIL_FLOOR zoom in every frame, its subject (the first instance
    shown at the cut) shown in each. Lower floors are geometry: a subject that with its trail already
    fills most of the safe width or the subject zone at home holds the zoom that fills it, and a shot
    framed clear of a calendar that had no other room (Scene.keep_out) may stay wide. A grid scene stays
    on its home camera (the grid is one picture)."""
    scenes = built(spec_name, gone, shapes)[0]
    short, seen = [], 0
    for i, sc in enumerate(scenes):
        if sc.grid:
            continue
        for sh in sc.shots:
            fr = shot_frames(sc, sh)
            if sh.kind != "detail" or not fr:
                continue
            m, where = sh.target, f"{spec_name} scene {i + 1} detail {sh.t0:.2f}s"
            k = next((k for k in range(len(m.insts)) if render.state(m, k, fr[0][0]) is not None), None)
            if k is None:
                short.append(f"{where}: {m.id} not shown at the cut")
                continue
            for t, _ in fr:
                assert render.state(m, k, t) is not None, f"{where}: {m.id} not shown at {t:.2f}s"
            x0, y0, x1, y1 = home_box(sc, m, k, [t for t, _ in fr])
            fill = min(
                (render.X_RANGE[1] - render.X_RANGE[0]) / (x1 - x0), (sc.region[1] - sc.region[0]) / (y1 - y0)
            )
            floor = min(DETAIL_FLOOR, fill)
            if any(a < sh.t1 and sh.t0 < b for a, b, _ in sc.keep_out):
                floor = 1.0  # a calendar shown in the shot needs the room the zoom would fill
            low = min(c.z for _, c in fr)
            if low < floor - 0.02:
                short.append(f"{where}: {m.id} zoom {low:.2f}, floor {floor:.2f}")
            seen += 1
    assert seen
    assert not short, "\n".join(short)


@pytest.mark.parametrize(("spec_name", "gone", "shapes"), CASES)
def test_subjects_show_or_hide_only_at_cuts(spec_name: str, gone: tuple, shapes: tuple) -> None:
    """Round 10: a close-up may leave out a subject the frame would cut, but only for its whole shot, so no
    subject pops in or out mid-shot; a subject's own appear or exit (hidden_until, gone_at) is its cue."""
    scenes = built(spec_name, gone, shapes)[0]
    for i, sc in enumerate(scenes):
        for sh in sc.shots:
            ts = [t for t, _ in shot_frames(sc, sh)]
            for m in sc.members:
                cues = (m.hidden_until, m.gone_at)
                for k in range(len(m.insts)):
                    shown = [render.state(m, k, t) is not None for t in ts]
                    for j in range(1, len(ts)):
                        if shown[j] != shown[j - 1]:
                            assert any(abs(ts[j] - c) <= 1 / FPS for c in cues), (
                                f"{spec_name} scene {i + 1}: {m.id} {k} pops at {ts[j]:.2f}s mid-shot"
                            )


def test_ocean_highlight_has_no_visible_steps() -> None:
    """Orchestrator, round 9 CI (run 47847569925): the three blurred caps showed as concentric bands, a
    bullseye. Each step between nested caps adds little opacity, and each cap's blur is at least the gap
    to the next cap on screen, so no step shows."""
    scenes, _, over, _, _ = built("sample-65s.spec.json")
    drawn = globe_drawings(over, scenes[0])
    for k in (min(drawn) + round(globe.ZOOM_AT * FPS), max(drawn)):
        lit = [e for e in drawn[k] if e.startswith(f"Dialogue: {render.O_GLOBE},") and "\\bord0" in e]
        alphas = [1 - int(re.search(r"\\1a&H(..)&", e).group(1), 16) / 255 for e in lit]
        assert max(alphas) <= 0.12, f"a step of {max(alphas):.2f} opacity at frame {k}"
        radii = sorted(np.ptp(subpaths(e)[0][:, 0]) / 2 for e in lit)
        gap = max(b - a for a, b in zip([0.0, *radii], radii, strict=False))
        blur = min(float(re.search(r"\\blur([\d.]+)", e).group(1)) for e in lit)
        assert blur >= gap, f"blur {blur} under a {gap:.0f} px step at frame {k}"


def test_ocean_zoom_keeps_a_coast_in_view() -> None:
    """Orchestrator, round 9 CI: at full zoom the South Pacific cap filled the whole globe window, with no
    coastline in view. At every frame of the globe some land shows inside the window."""
    scenes, _, over, _, _ = built("sample-65s.spec.json")
    sc = scenes[0]
    cx, cy, r0 = sc.globe_view
    for k, live in sorted(globe_drawings(over, sc).items()):
        land = next(e for e in live if "\\bord1.5" in e)
        pts = np.concatenate(subpaths(land))
        inside = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) < 0.95 * r0
        assert inside.sum() >= 20, f"no coast in the window at {k / FPS:.2f}s"
