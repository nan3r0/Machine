"""Art overlays: a counter, timer or percent as large type, no box and no ring (task p3c-overlays).

The look is O1 from p3c-motion-spike, approved at G2b: the number counts up in OVERLAY_NUM_RGB with a
soft dark halo, the label sits below it, both fade in, drift up OVERLAY_DRIFT_PX over the scene and
fade out. The O2 fog reveal for a percent is drawn by compose, not here. Events are ass_kit Dialogue
lines for scenes.ass; colours and sizes are set inline in each event, because the header is shared.
The halo is each event's own border (`\\3c` halo colour, `\\bord`, `\\blur` OVERLAY_HALO_BLUR), never a
second event, so one number shows at a time and the label is one event.
"""

from typing import NamedTuple

from pipeline import constants as c


class Palette(NamedTuple):
    """RRGGBB colours of an overlay: the number, the label and the halo behind both."""

    number: str
    label: str
    halo: str


PAINT_PALETTE = Palette(c.OVERLAY_NUM_RGB, c.OVERLAY_LABEL_RGB, c.OVERLAY_HALO_RGB)


def count_up_events(kind: str, value: str, start: float, end: float, *, pos: tuple[float, float],
                    font_size: int, palette: Palette = PAINT_PALETTE) -> list[str]:
    """The number of an overlay counting up, as Dialogue lines centred on `pos`.

    `kind` is in OVERLAY_KINDS and `value` is valid for it (validate.py). The count runs
    COUNTER_STEPS steps of COUNTER_STEP_S from `start` with a cubic ease-out; the last step holds to
    `end`. Shown text: a counter keeps the value's `$` and unit and groups digits with commas
    ("3219" shows "3,219"), a timer shows m:ss ("72" shows "1:12"), a percent ends in `%`. Shown
    numbers never go down and the last one is the value. The font size is `font_size`, or smaller
    so the widest shown text fits between SAFE_LEFT_PX and SAFE_RIGHT_PX. Deterministic. p3c-diagram
    reuses this with its own palette.
    """
    raise NotImplementedError("p3c-overlays")


def overlay_events(kind: str, label: str, value: str, start: float, end: float, *,
                   palette: Palette = PAINT_PALETTE) -> list[str]:
    """Number and label of one scene's overlay, as Dialogue lines inside [start, end].

    The number is count_up_events from start + OVERLAY_DELAY_S at OVERLAY_NUM_POS and
    OVERLAY_NUM_FONT_SIZE; the label is one event at OVERLAY_LABEL_POS and OVERLAY_LABEL_FONT_SIZE,
    shrunk to fit the safe width, its text escaped with ass_kit so model text never becomes an
    override tag. Both fade in and out over OVERLAY_FADE_S and drift up by at most
    OVERLAY_DRIFT_PX. Raises ValueError for an unknown kind.
    """
    raise NotImplementedError("p3c-overlays")
