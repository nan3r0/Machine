"""Round 5 and 6 regression: full-frame art under plain text, water, calendar, globe, grid, counter, lines
kept out of the captions, subjects filling the frame, and the sprite key.
Run: pytest spike/toon/test_overlays.py"""

import re
from functools import cache
from pathlib import Path

import pytest

from pipeline import constants
from pipeline.constants import FPS, HEIGHT, WIDTH
from pipeline.render.captions_ass import build_ass
from spike.toon import globe, key_check, render, sprites

# the CI run of round 4 lost these two sprites to the key check, so the ship became scene 2's hero
CI_GONE = ("hydrophone", "submarine")
CASES = [("paint-demo.spec.json", ()), ("sample-65s.spec.json", ()), ("sample-65s.spec.json", CI_GONE)]


@cache
def built(spec_name: str, gone: tuple[str, ...] = ()) -> tuple:
    spec, script = render.load_spec(spec_name)
    sprites.use_palette(spec.get("palette", "A"))
    timings, voice_s = render.voice_for(script, Path("."), True)
    starts = render.scene_starts(script, timings)
    windows = list(zip(starts, [*starts[1:], voice_s], strict=True))
    sprite_of = render.sprite_loader(spec["cast"], None, None, [])
    scenes, under, over, _ = render.build(spec, script, timings, windows, sprite_of, set(gone))
    return scenes, under, over, render.plain_captions(build_ass(timings)), timings


def events(ass: str) -> list[str]:
    return [ln for ln in ass.splitlines() if ln.startswith("Dialogue:")]


def shown_text(e: str) -> str:
    return re.sub(r"\{[^}]*\}", "", e.split(",", 9)[9])


def spoken_at(timings: list, word: str) -> float:
    return next(t.start for t in timings if render.norm(t.word) == render.norm(word))


@pytest.mark.parametrize(("spec_name", "gone"), CASES)
def test_text_never_hides_a_subject(spec_name: str, gone: tuple[str, ...]) -> None:
    scenes, under, over, captions, _ = built(spec_name, gone)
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
    label = next(e for e in events(over) if shown_text(e) == "UP TO")
    for y, match in ((950, "UP TO .* hides behind"), (600, "number .* meets its label")):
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


def test_calendar_flips_to_each_spoken_year() -> None:
    for spec_name, years in (("sample-65s.spec.json", ("1997", "2005")), ("paint-demo.spec.json", ("2013",))):
        _, _, over, _, timings = built(spec_name)
        texts = [e for e in events(over) if "\\p1" not in e]
        for year in years:
            cue = spoken_at(timings, year)
            page = [e for e in texts if shown_text(e) == year]
            assert any(abs(render.secs(e.split(",")[1]) - cue) <= 1 / FPS for e in page), f"no {year} page"
            flips = [
                e
                for e in events(over)
                if e.startswith(f"Dialogue: {render.O_CAL_FLIP},")
                and cue - 1.0 <= render.secs(e.split(",")[1]) < cue
            ]
            assert len(flips) >= 3, f"{year}: the page does not flip"
        pages = {shown_text(e) for e in texts if f"\\fs{render.CAL_YEAR_SIZE}\\" in e}
        assert pages == set(years), f"calendar pages {pages}: only spoken years, not 3,219 or 224"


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
    for sc in (s for s in scenes if s.counter):
        mine = [e for e in texts if sc.counter_t - 1 / FPS <= render.secs(e.split(",")[1]) < sc.b]
        label = next(e for e in mine if shown_text(e) == sc.spec["counter_label"].upper())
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


@pytest.mark.parametrize(("spec_name", "gone"), CASES)
def test_subjects_fill_the_space_between_headline_and_captions(spec_name: str, gone: tuple[str, ...]) -> None:
    """Round 6: no empty lower half. At the home camera the subjects sit centred between the scene's top
    line and the captions, a clear gap over the captions, and fill the height or the frame width."""
    scenes = built(spec_name, gone)[0]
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
