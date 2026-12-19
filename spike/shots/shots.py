"""The three spike shots: hero, xray and locate (task p3h-spike-shots). `frame` is the one entry
point: a pure function of its arguments that returns the finished uint8 frame `t` seconds after the
shot's cut. Sprites come from the script's cast; every colour comes from look.PALETTE."""

from collections.abc import Callable
from functools import cache

import numpy as np

from pipeline import constants as c
from pipeline.visuals.toon import globe
from pipeline.visuals.toon.sprites import Sprite
from pipeline.visuals.toon.types import ToonError, ease
from spike.shots import draw, look

Params = dict[str, str]
FOCUS = look.FOCUS
SUBJECT_BOX = (780.0, 940.0)  # largest a subject draws, before the push
MARK_AT = (FOCUS[0] + 290, FOCUS[1] - 470)
MARK_SIZE = 170.0  # px per glyph unit
MARK_DELAY_S, MARK_ENTER_S = 0.8, 0.45
MARK_OUTLINE = 0.07
XRAY_INNER_SHARE = 0.45  # the hidden subject, as a share of the shell's width
XRAY_CLOSE_S = (0.7, 1.4)
XRAY_SCAN_S = (1.9, 3.0)
SCAN_BAR_PX = 10
SCAN_OVERHANG_PX = 30
GLOBE_LAND_LINE_PX, GLOBE_LIT_LINE_PX, GLOBE_DISC_LINE_PX = 2, 4, 12
GLOBE_CAP_ALPHA = 0.28

QUESTION = np.vstack([draw.arc((0, -0.45), 0.5, 190, -70), [[0.0, 0.32], [0.0, 0.42]]])
MARKS: dict[str, tuple[str, list[np.ndarray]]] = {
    "question": ("hot", [QUESTION]),
    "check": ("scan", [np.array([[-0.55, 0.0], [-0.15, 0.45], [0.6, -0.5]])]),
    "cross": ("alert", [np.array([[-0.5, -0.5], [0.5, 0.5]]), np.array([[0.5, -0.5], [-0.5, 0.5]])]),
}
DOT = (0.0, 0.98, 0.15)  # the question mark's dot: x, y, radius in glyph units


def sprite_of(sprites: dict[str, Sprite], cast_id: str) -> Sprite:
    if cast_id not in sprites:
        raise ToonError(f"shot: no sprite for cast id {cast_id!r}")
    return sprites[cast_id]


def draw_mark(layer: look.Layer, kind: str, t: float) -> None:
    """The mark pops in at MARK_DELAY_S: an outline in the stroke colour, then the glyph."""
    s = look.pop((t - MARK_DELAY_S) / MARK_ENTER_S)
    if kind == "none" or s <= 0:
        return
    if kind not in MARKS:
        raise ToonError(f"hero: unknown mark {kind!r}")
    colour, strokes = MARKS[kind]
    size = MARK_SIZE * s
    origin = np.array(MARK_AT)
    for name, extra in (("stroke", 2 * MARK_OUTLINE), (colour, 0.0)):
        for points in strokes:
            alpha, x0, y0 = draw.capsules(points * size + origin, size * (0.27 + extra))
            look.over(layer, look.rgb(name), alpha, x0, y0)
        if kind == "question":
            dot = (origin[0] + DOT[0] * size, origin[1] + DOT[1] * size)
            alpha, x0, y0 = draw.disc(dot, size * (DOT[2] + extra / 2))
            look.over(layer, look.rgb(name), alpha, x0, y0)


def hero(t: float, sprites: dict[str, Sprite], params: Params) -> look.Layer:
    """One subject drops in with a pop, the camera pushes slowly, then the mark pops beside it."""
    sprite = sprite_of(sprites, params["subject"])
    e = look.pop(t / look.TUNE["enter_s"])
    width = look.fit(sprite, *SUBJECT_BOX) * look.push(t) * (0.6 + 0.4 * e)
    layer = look.new_layer()
    look.put(layer, sprite, params.get("tint", "gold"), (FOCUS[0], FOCUS[1] - (1 - e) * 220), width)
    draw_mark(layer, params.get("mark", "none"), t)
    return layer


def xray(t: float, sprites: dict[str, Sprite], params: Params) -> look.Layer:
    """The inner subject shows, the shell (two halves) closes over it, then a scan line sweeps down
    and the shell turns to an x-ray of what is inside."""
    shell, inner = sprite_of(sprites, params["shell"]), sprite_of(sprites, params["inner"])
    z = look.push(t)
    shell_w = look.fit(shell, *SUBJECT_BOX) * z
    close = ease((t - XRAY_CLOSE_S[0]) / (XRAY_CLOSE_S[1] - XRAY_CLOSE_S[0]))
    big, small = look.fit(inner, 560, 640), shell_w * XRAY_INNER_SHARE
    inner_w = (big + (small - big) * close) * look.pop(t / look.TUNE["enter_s"])
    layer = look.new_layer()
    look.put(layer, inner, "gold", FOCUS, inner_w)
    reach = (1 - close) * c.WIDTH * 0.7
    if close > 0:
        look.put(layer, shell, "rock", (FOCUS[0] - reach, FOCUS[1]), shell_w, part="main")
        look.put(layer, shell, "rock", (FOCUS[0] + reach, FOCUS[1]), shell_w, part="piece")
    scan = ease((t - XRAY_SCAN_S[0]) / (XRAY_SCAN_S[1] - XRAY_SCAN_S[0]))
    if scan > 0:
        top = FOCUS[1] - shell_w * shell.h / shell.w / 2
        y = round(top + shell_w * shell.h / shell.w * scan)
        see_through(layer, shell, inner, inner_w, shell_w, y)
        if scan < 1:
            half = shell_w / 2 + SCAN_OVERHANG_PX
            bar = np.ones((SCAN_BAR_PX, round(2 * half)), np.float32)
            look.over(layer, look.rgb("scan"), bar, round(FOCUS[0] - half), y - SCAN_BAR_PX // 2)
    return layer


def see_through(
    layer: look.Layer, shell: Sprite, inner: Sprite, inner_w: float, shell_w: float, y: int
) -> None:
    """Replace the rows of `layer` above `y` with the shell drawn as flat x-ray colour with the inner
    subject shown inside its silhouette."""
    flat = look.new_layer()
    look.put(flat, shell, "xray", FOCUS, shell_w)
    seen = look.new_layer()
    look.put(seen, inner, "gold", FOCUS, inner_w)
    seen *= flat[..., 3:] / 255
    flat *= 1 - seen[..., 3:] / 255
    flat += seen
    layer[:y] = flat[:y]


@cache
def place_of(name: str) -> globe.Place:
    return globe.find(name)


def tinted(
    layer: look.Layer, mask: np.ndarray, a: str, b: str, rows: tuple[float, float], opacity: float = 1.0
) -> None:
    """Fill `mask` with a vertical two-stop gradient over `rows` (the globe's top and bottom)."""
    y = np.arange(c.HEIGHT, dtype=np.float32)[:, None, None]
    k = np.clip((y - rows[0]) / max(rows[1] - rows[0], 1), 0, 1)
    look.over(layer, look.rgb(a) + (look.rgb(b) - look.rgb(a)) * k, mask * opacity, 0, 0)


def locate(t: float, sprites: dict[str, Sprite], params: Params) -> look.Layer:
    """The toon globe's own drawings (globe.find and globe.paths), filled and stroked in numpy with
    palette colours, so the globe gets the same shadow, glow and grain as the sprites."""
    place = place_of(params["place"])
    r0 = c.GLOBE_R0 * look.pop(t / look.TUNE["enter_s"])
    g = globe.paths(place, t, c.TOON_FOCUS, r0)
    layer = look.new_layer()
    rows = (c.TOON_FOCUS[1] - g.r, c.TOON_FOCUS[1] + g.r)
    alpha, x0, y0 = draw.disc(c.TOON_FOCUS, g.r)
    look.over(layer, look.rgb("xray"), alpha, x0, y0)
    land = draw.parse(g.land)
    tinted(layer, draw.fill(land), "land_a", "land_b", rows)
    look.over(layer, look.rgb("line"), draw.outline(land, GLOBE_LAND_LINE_PX), 0, 0)
    for cap in g.marine:
        tinted(layer, draw.fill(draw.parse(cap)), "gold_a", "gold_b", rows, GLOBE_CAP_ALPHA)
    lit = look.new_layer()
    for drawing, opacity in ((g.country, 1 - g.country_alpha / 255), (g.state, 1.0)):
        rings = draw.parse(drawing)
        if rings:
            tinted(lit, draw.fill(rings), "gold_a", "gold_b", rows, opacity)
            look.over(lit, look.rgb("text"), draw.outline(rings, GLOBE_LIT_LINE_PX), 0, 0)
    look.add_glowing(layer, lit)
    alpha, x0, y0 = draw.ring_alpha(c.TOON_FOCUS, g.r, GLOBE_DISC_LINE_PX)
    look.over(layer, look.rgb("line"), alpha, x0, y0)
    return layer


SHOTS: dict[str, Callable[[float, dict[str, Sprite], Params], look.Layer]] = {
    "hero": hero,
    "xray": xray,
    "locate": locate,
}


DUSTY = ("hero", "xray")  # the plain backgrounds; dust is off unless a shot's params say dust "on"


def frame(kind: str, t: float, sprites: dict[str, Sprite], params: Params) -> np.ndarray:
    """The finished frame of shot `kind`, `t` seconds after its cut. Raises ToonError for an unknown
    kind, cast id, mark or place.
    Params: `dust` "on" (hero and xray only), `tint` (hero, a look.TINTS key)."""
    if kind not in SHOTS:
        raise ToonError(f"unknown shot {kind!r}")
    return look.compose(SHOTS[kind](t, sprites, params), t, kind in DUSTY and params.get("dust") == "on")
