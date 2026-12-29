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

    Stations: one box a plan beat, WIDTH x HEIGHT world px, with no gaps, laid out in two rows: the first
    ceil(n / 2) beats left to right, the rest right to left in the row below, ending under station 0, so
    the loop's return is one short move. With an odd count the cell under the last upper station holds
    no beat; the set of the first lower beat also covers it (one more column, its free box empty, counted
    as a station of that set), so the diagonal move there shows no bare paper. Neighbouring beats in a
    row with the same set share one scenery Thing over their stations (at most BOARD_SET_STATIONS_MAX a
    set; a longer run starts a new set), its `free` box i holding beat i's things. The camera's zoom is
    never under 1, so screen(view) always lies inside the sets' boxes: no bare paper at any edge. Every
    scenery Thing is cued at 0, its `length` the end of its first beat, so a set is drawn before the
    camera reaches it.

    Things: every thing but a figure lies inside its station's free box. A date, place or count is cued
    on the start time of the word it is spoken on
    (validate.spoken_at; a place on its `said` when set); other things in order through the beat, the
    first when the camera has arrived at the beat's station (not before the beat starts). A beat is
    revisited, not drawn again, only when every thing it names equals one already drawn (same kind and
    fields; a figure never does), all in one earlier station, and the camera can get there within the
    step limits; then Scene.shows lists those things for it and the beat adds no Thing. Otherwise all its
    things are drawn in its own station. A date is one calendar of
    validate.timeline_years(start, end), start above end. Objects and copies are ink.draw_object of the
    traced drawing in the plan's tint. A count with a subject is props.copies of its traced drawing, all
    copies inside the station, `count` from the plan's number; when the copies would hold over
    BOARD_POINTS_MAX points the drawing's rings are thinned with trace.thin at a rising tolerance, rings
    left with under 3 points dropped, until they fit (not trace.simplify, which cuts the corners of a
    traced ring). The traced bronze-gear (730 px wide, 2,408 points) fits 35 copies at a tolerance of
    about 24 px; raises ToonError when a tolerance of the drawing's width / 20 still does not fit. The
    count's number is the n whose validate.number_words(str(n)) equals number_words of the plan's
    number. A count over SHOT_MANY_MAX or with no subject is props.numeral
    (validate.board_problems refuses a director plan with a subject over SHOT_MANY_MAX; lettering it
    is the fallback for a plan that never went through board_problems, such as a fixture). A figure
    is figure.figure with its x inside the free box, standing on the set's
    ground (sky: on the free box's bottom, since the sky's ground is its box's bottom edge, which the
    picture area never shows without bare paper). When a place is its beat's only thing, its focus is at
    least BOARD_PLACE_MIN_PX across on screen at types.judged_at where the step limits allow that zoom
    after the reveal (the focus exists only from `done`, so the whole globe is framed until then), else
    as large as they allow.

    Channel name: on at most BOARD_NAME_MAX_SURFACES sets of the video, each in PRINTABLE, lettered by
    the set (print_name), and the camera frames it for at least BOARD_NAME_HOLD_S at a zoom where its
    letters are at least BOARD_NAME_MIN_PX high on screen. A set carries it only where that hold fits
    its beats within the step limits and every other rule here (a one-station set at a row's end needs
    a zoom of about 3.4 to show its right margin); none when no set allows it.

    Camera: a key at every cue, arriving at the cue, so that the thing's `focus` when set, else its box,
    lies inside seen(view) from its cue to its cue + done (when the next cue comes sooner, the view
    frames both). At types.judged_at(scene, i) every thing of Scene.shows[i] (its focus when set, else
    its box) lies inside seen(view), so the critic's frame of a beat shows what it names. Travel between
    stations takes the end of the beat before and, when the next beat's first thing is not spoken (so it is
    cued on the camera's arrival), may run into that beat; between keys the camera
    drifts, so no two consecutive keys are the same view. From frame to frame the centre moves at most
    BOARD_STEP_MAX of seen(view)'s width and the zoom changes by at most a factor BOARD_ZOOM_STEP_MAX.
    The loop beat goes back to beat 0's first view and ends on exactly the view of the first frame.

    Raises toon.types.ToonError when the script has no board, a drawing is missing, or the timings are
    not the script's words."""
    raise NotImplementedError("p3i-layout")
