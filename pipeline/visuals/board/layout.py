"""Stations and the camera path from a board plan (Phase 3i, task p3i-layout). The director names things;
this module places them (.harness/handoffs/p3i-plan.md, "Canvas and camera"; docs/DESIGN.md). Contract:
signatures and docstrings are the Architect's.
"""

from collections.abc import Mapping, Sequence

from pipeline.schema import Script, WordTiming
from pipeline.visuals.board.types import Scene, Traced


def layout(script: Script, timings: Sequence[WordTiming], drawings: Mapping[str, Traced],
           duration: float) -> Scene:
    """The built scene of `script`, which has a `board`, voiced with `timings` (one a narration word) and
    `duration` seconds long. `drawings` holds the traced painting of every cast id the plan draws.

    Beats: plan beat i runs from the start of its first word (0 for beat 0) to the start of the next
    beat's first word; the last plan beat ends where the loop line's first word starts, and the loop
    beat runs from there to `duration`.

    Stations: one box a plan beat, the picture area's size at zoom 1 (SAFE_RIGHT_PX - SAFE_LEFT_PX by
    BOARD_CAPTION_TOP - SAFE_TOP_PX), side by side with no gap. Neighbouring beats with the same set
    share one scenery Thing over their stations (at most 3 stations a set; a longer run starts a new
    set), its `free` box i holding beat i's things.

    Things: a date, place or count is cued on the start time of the word it is spoken on
    (validate.spoken_at); other things in order through the beat. A thing named again in a later beat
    is not drawn again: the camera goes back to it. Two dates in one beat share a calendar, earlier year
    first. A count with a subject is props.copies of its traced drawing, all copies inside the
    station, `count` from the plan's number; a count over SHOT_MANY_MAX or with no subject is
    props.numeral. A figure is figure.figure on the set's ground. A city on the globe is drawn at least
    BOARD_PLACE_MIN_PX across on screen when the camera frames it.

    Channel name: on at most BOARD_NAME_MAX_SURFACES sets of the video, each in PRINTABLE, lettered by
    the set (print_name), and the camera frames it for at least BOARD_NAME_HOLD_S at a zoom where its
    letters are at least BOARD_NAME_MIN_PX high on screen; none when no set has a surface.

    Camera: a key at every cue, framing the thing's box inside the picture area (seen(view) holds it)
    and arriving at the cue; travel between stations takes the end of the beat before; between keys
    the camera drifts, so no two keys are the same view. The step from frame to frame is at most
    BOARD_STEP_MAX of the view's width and the zoom changes at most BOARD_ZOOM_STEP_MAX a frame. The
    loop beat goes back to beat 0's first view and ends on exactly the view of the first frame.

    Raises toon.types.ToonError when the script has no board, a drawing is missing, or the timings are
    not the script's words."""
    raise NotImplementedError("p3i-layout")
