"""Two flat cartoon stages in the look's palette. Layers scroll at different rates for depth."""

from collections.abc import Callable

from spike.act.figure import GROUND
from spike.act.look import rgb
from spike.act.raster import Canvas

H = 1920
W = 1080


def rect(
    c: Canvas, x0: float, y0: float, x1: float, y1: float, fill: tuple[float, float, float], ol: float = 6
) -> None:
    c.polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill, ol, rgb("line"))


def tiled(
    c: Canvas,
    period: int,
    par: float,
    scroll: float,
    draw: Callable[[Canvas, float, int], None],
    pad: int = 1,
) -> None:
    """Draw `draw(c, x, i)` at every repeat of a layer that scrolls at `par` times the ground speed."""
    shift = (scroll * par) % period
    first = int(scroll * par // period)
    for k in range(-pad, W // period + 2 + pad):
        draw(c, k * period - shift, first + k)


SKYLINE = ((0, 120, 460), (150, 90, 620), (260, 130, 380), (420, 80, 700), (520, 140, 520), (690, 100, 430))
SHOPS = ("cloth", "rock_lo", "gold_lo")


def _skyline(c: Canvas, x: float, i: int) -> None:
    for dx, w, h in SKYLINE:
        rect(c, x + dx, GROUND - 60 - h, x + dx + w, GROUND, rgb("xray", 1.5), 0)
        for wy in range(GROUND - 100 - h, GROUND - 100, 90):
            c.disc((x + dx + w / 2, wy), 6, rgb("hot"), 0.6)


def _shop(c: Canvas, x: float, i: int) -> None:
    h = 520 + 80 * (i % 3)
    body = rgb(SHOPS[i % 3], 0.9)
    rect(c, x, GROUND - h, x + 700, GROUND, body)
    rect(c, x - 14, GROUND - h - 40, x + 714, GROUND - h, rgb("rock_hi"))
    for k in range(7):
        xk = x + 20 + k * 94
        c.polygon(
            [(xk, GROUND - 370), (xk + 94, GROUND - 370), (xk + 100, GROUND - 300), (xk - 6, GROUND - 300)],
            rgb("hot" if k % 2 else "text"),
            5,
            rgb("line"),
        )
    rect(c, x + 50, GROUND - 270, x + 330, GROUND - 90, rgb("scan", 0.7))
    rect(c, x + 400, GROUND - 270, x + 520, GROUND, rgb("rock_hi", 0.8))
    rect(c, x + 80, GROUND - h + 16, x + 620, GROUND - h + 100, rgb("text", 0.92))


def _lamp(c: Canvas, x: float, i: int) -> None:
    c.capsule((x, GROUND - 10), (x, GROUND - 640), 8, rgb("line"))
    c.polygon(
        [(x - 36, GROUND - 640), (x + 36, GROUND - 640), (x + 46, GROUND - 720), (x - 46, GROUND - 720)],
        rgb("gold_hi"),
        5,
        rgb("line"),
    )


def street(c: Canvas, scroll: float) -> None:
    tiled(c, 780, 0.25, scroll, _skyline)
    tiled(c, 760, 0.6, scroll, _shop)
    rect(c, -20, GROUND, W + 20, GROUND + 70, rgb("rock_hi"))
    rect(c, -20, GROUND + 70, W + 20, H + 20, rgb("rock_lo", 0.7), 0)
    tiled(
        c,
        260,
        1.0,
        scroll,
        lambda cc, x, i: rect(cc, x, GROUND + 190, x + 130, GROUND + 214, rgb("gold_hi"), 0),
    )
    tiled(c, 900, 1.0, scroll, _lamp)


def _wall(c: Canvas, x: float, i: int) -> None:
    c.capsule((x, GROUND - 1400), (x, GROUND), 4, rgb("line"), 0.5)


def _window(c: Canvas, x: float, i: int) -> None:
    rect(c, x, GROUND - 980, x + 420, GROUND - 480, rgb("cloth", 1.3))
    rect(c, x + 20, GROUND - 960, x + 400, GROUND - 500, rgb("scan", 0.85), 4)
    c.capsule((x + 210, GROUND - 960), (x + 210, GROUND - 500), 5, rgb("line"))
    c.disc((x + 320, GROUND - 860), 36, rgb("hot"))


def _shelf(c: Canvas, x: float, i: int) -> None:
    rect(c, x, GROUND - 520, x + 560, GROUND - 496, rgb("gold_lo", 0.9))
    for k, col in enumerate(("gold_hi", "scan", "hot", "text")):
        jx = x + 30 + k * 128
        rect(c, jx, GROUND - 610, jx + 76, GROUND - 520, rgb("text", 0.85))
        rect(c, jx + 4, GROUND - 580, jx + 72, GROUND - 524, rgb(col), 0)


def _table(c: Canvas, x: float, i: int) -> None:
    rect(c, x, GROUND - 190, x + 460, GROUND - 160, rgb("rock_hi"))
    for lx in (x + 20, x + 410):
        rect(c, lx, GROUND - 160, lx + 30, GROUND, rgb("rock_lo"), 5)
    c.polygon(
        [(x + 90, GROUND - 190), (x + 170, GROUND - 190), (x + 150, GROUND - 330), (x + 110, GROUND - 330)],
        rgb("text", 0.85),
        5,
        rgb("line"),
    )
    c.polygon(
        [(x + 96, GROUND - 194), (x + 164, GROUND - 194), (x + 154, GROUND - 270), (x + 106, GROUND - 270)],
        rgb("scan"),
        0,
    )
    c.disc((x + 320, GROUND - 235), 46, rgb("scan", 0.9))
    c.disc((x + 320, GROUND - 235), 36, rgb("hot"))


def lab(c: Canvas, scroll: float) -> None:
    rect(c, -20, -20, W + 20, GROUND, rgb("cloth", 0.55), 0)
    tiled(c, 300, 0.3, scroll, _wall)
    tiled(c, 1100, 0.4, scroll, _window)
    tiled(c, 700, 0.6, scroll, _shelf)
    rect(c, -20, GROUND - 4, W + 20, H + 20, rgb("rock_lo", 0.8), 0)
    c.capsule((-20, GROUND), (W + 20, GROUND), 5, rgb("line"))
    tiled(c, 1200, 1.0, scroll, _table)
