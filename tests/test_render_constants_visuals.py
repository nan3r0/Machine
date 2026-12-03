"""Phase 3 slice 1 numbers (task p3-contracts); host rows removed by p3c-contracts-render.

Expected values come from .harness/handoffs/p3-plan.md, p3-spike.md, the owner's decisions of
2026-11-25 and 2026-11-26, never from code under test.
"""

from pathlib import Path
from typing import get_args

from pipeline import constants as c
from pipeline.schema import Template

ROOT = Path(__file__).resolve().parent.parent
def test_ids_are_the_approved_lists() -> None:
    assert c.SET_IDS == ("night_street", "desert_rail", "lamp_room", "shore_night", "forest", "archive")
    assert c.CAMERA_MOVES == ("push_in", "pan_left", "pan_right", "still")
    assert c.DEFAULT_CAMERA == "push_in"
    assert set(c.DEFAULT_SET) == set(get_args(Template))
    assert set(c.DEFAULT_SET.values()) <= set(c.SET_IDS)


def test_scene_timing() -> None:
    assert c.SCENE_FADE_S == 0.3
    assert c.SCENE_TAIL_S >= c.MAX_SILENCE_S


def test_camera_numbers_from_the_spike() -> None:
    assert c.SET_DEPTHS == ("far", "mid", "near")
    assert c.DRIFT_PX_PER_S == {"far": 6.0, "mid": 14.0, "near": 30.0}
    for speeds in (c.DRIFT_PX_PER_S, c.PAN_PX_PER_S):
        assert speeds["far"] < speeds["mid"] < speeds["near"], "deeper layers drift less"
    assert all(c.PAN_PX_PER_S[d] > c.DRIFT_PX_PER_S[d] for d in c.SET_DEPTHS)
    assert c.SET_LAYER_MARGIN_PX == 120
    assert c.PUSH_IN_SCALE == 1.08
    assert c.SET_LAYERS == (2, 4) and c.SET_SHAPES_MAX == 25


def test_ass_layers_go_back_to_front() -> None:
    order = [c.ASS_LAYER_SET, c.ASS_LAYER_DIM, c.ASS_LAYER_CARD, c.ASS_LAYER_FADE]
    assert order == sorted(set(order))
    assert c.ASS_LAYER_SET + c.SET_LAYERS[1] <= c.ASS_LAYER_DIM


def test_captions_in_the_lower_half_inside_the_locked_range() -> None:
    assert c.HEIGHT / 2 < c.CAPTION_POS_Y <= c.SAFE_BOTTOM_PX - 2 * c.CAPTION_FONT_SIZE
    assert c.CAPTION_BAND_TOP_PX == c.CAPTION_POS_Y - 2 * c.CAPTION_FONT_SIZE


def test_item_caps_fit_one_full_scene() -> None:
    per_item = c.VISUAL_LABEL_MAX_CHARS + c.VISUAL_VALUE_MAX_CHARS
    assert c.VISUAL_ITEMS_MAX == 4
    assert c.VISUAL_ITEMS_MAX * per_item <= c.VISUAL_TEXT_MAX_CHARS
    assert c.VISUAL_VALUE_MAX_CHARS >= len("1,000,000")


def test_seven_scripts_at_every_cap_fit_the_pr_body() -> None:
    """Extends tests/script/test_batch.py::test_body_at_every_cap_fits. Phase 2 worst case: 6920
    characters of fields a script (titles 200, narration 1500, facts 2600, description 1000, tags
    300, 11 flags 1320), and the body built from them measured 51441 for 7 scripts on 2026-11-26
    (re-measured 2026-12-01: the same). Phase 3c (p3c-contracts-script) adds per scene a camera and
    a motion code span, per overlay its kind, label and value spans and one exact-check flag, and per
    script a fewer-paintings flag and the hook or loop line flag Phase 2b added. Image prompts are
    not in the body: 7 * IMAGES_PER_VIDEO[1] * IMAGE_PROMPT_MAX_CHARS alone is over the room left.
    The real body at every cap is built in tests/script/test_batch_visuals.py, and for diagram
    scripts in tests/script/test_batch_diagram.py."""
    span = 4  # "` " and " `" around a span with no backtick in it
    measured_phase2 = 51_441
    room = c.PR_BODY_MAX_CHARS - measured_phase2
    assert c.SCRIPTS_PER_BATCH * c.IMAGES_PER_VIDEO[1] * c.IMAGE_PROMPT_MAX_CHARS > room
    longest_camera = max(len(m) for m in c.CAMERA_MOVES)
    longest_motion = max(len(m) for m in c.MOTION_LAYERS)
    longest_kind = max(len(k) for k in c.OVERLAY_KINDS)
    per_scene = 3 + 2 * span + longest_camera + longest_motion
    per_overlay = 3 + 3 * span + longest_kind + c.VISUAL_LABEL_MAX_CHARS + c.VISUAL_VALUE_MAX_CHARS
    flag = c.REASON_MAX_CHARS + 20  # "- Scene n: " and a span
    flags = c.VISUAL_DATA_SCENES_MAX + 2  # one per overlay, fewer paintings, the second spoken-extra
    per_script = c.SCENES_MAX * per_scene + c.VISUAL_DATA_SCENES_MAX * per_overlay + flags * flag
    total = measured_phase2 + c.SCRIPTS_PER_BATCH * max(per_script, diagram_script(span, flag))
    assert total <= c.PR_BODY_MAX_CHARS, f"{total} characters"


def diagram_script(span: int, flag: int) -> int:
    """A diagram script (p3c-contracts-diagram-script) instead of a painted one, counted as batch.py
    writes it: per scene a "Diagram: " line with its kind span and a "Text: " line with its
    statement span (p3c-statement-check, 2026-12-03), per item a label and a value span joined by
    "; ", the summed text cap (labels, values and statements), and two flags, the second
    spoken-extra and the one diagram flag (one per script, not per scene, or ten would not fit;
    statement misses join it). These spans are compact: 2 ticks when the text has no backtick at
    its edge, not `span`. Painted and diagram data never share a script, so the larger counts."""
    compact = 2
    longest_kind = max(len(k) for k in c.DIAGRAM_KINDS)
    items = c.SCENES_MAX * max(high for _, high in c.DIAGRAM_ITEMS.values())
    kind_line = len("\nDiagram: ") + compact + longest_kind
    text_line = len("\nText: ") + compact
    per_item = compact + len(" ") + compact + len("; ")
    return (c.SCENES_MAX * (kind_line + text_line) + items * per_item
            + c.DIAGRAM_TEXT_MAX_CHARS + 2 * flag)


def test_render_budget_and_strip() -> None:
    assert c.RENDER_BUDGET_S == c.COMPOSE_TIMEOUT_S / 2
    assert (c.GOLDEN_STRIP_FRAMES, c.GOLDEN_STRIP_STEP_S) == (8, 0.25)


def test_acceptance() -> None:
    test_ids_are_the_approved_lists()
    test_scene_timing()
    test_camera_numbers_from_the_spike()
    test_ass_layers_go_back_to_front()
    test_captions_in_the_lower_half_inside_the_locked_range()
    test_item_caps_fit_one_full_scene()
    test_seven_scripts_at_every_cap_fit_the_pr_body()
    test_render_budget_and_strip()
