"""Painted render numbers (task p3c-contracts-render).

Expected values come from .harness/handoffs/p3c-render-spike.md (G2), p3c-motion-spike.md and the
owner's G2b answers of 2026-12-01 in p3c-replan-animation.md, never from code under test.
"""

from pipeline import constants as c


def test_approved_method_g2() -> None:
    assert (c.KB_UPSCALE, c.IMAGE_FIT, c.TRANSITION, c.TRANSITION_S) == (4, "crop", "zoomin", 0.5)
    assert c.SHOT_MIN_S > 2 * c.TRANSITION_S, "a shot must hold its own transition in and out"
    assert c.IMAGES_DIR == "queue/images"


def test_chained_camera_c1() -> None:
    assert (c.CHAIN_OPEN_ZOOM, c.CHAIN_END_ZOOM, c.CHAIN_SURGE) == (1.0, 1.25, 0.6)
    assert 0 < c.CHAIN_SURGE < 1, "the zoom must keep moving forward mid-shot"


def test_motion_layers_m1_to_m3() -> None:
    assert c.MOTION_LAYERS == ("fog", "ripples", *c.PARTICLE_DRIFT_PX)
    assert c.PARTICLE_DRIFT_PX == {"snow": (0.6, 2.0), "dust": (0.8, -0.2), "bubbles": (0.0, -2.0)}
    assert (c.FOG_RGB, c.FOG_DRIFT_PX) == ("C9D3DA", 0.3)
    assert (c.RIPPLE_PX, c.RIPPLE_DRIFT_PX, c.RIPPLE_CALM_TOP) == (3, 1.0, 0.35)
    assert (c.PARTICLE_ALPHA, c.PARTICLE_CELL_PX) == (0.55, 6)


def test_overlay_o1_top_zone_is_clear_of_ui_and_captions() -> None:
    assert (c.OVERLAY_NUM_POS, c.OVERLAY_LABEL_POS) == ((540, 470), (540, 610))
    assert (c.OVERLAY_NUM_FONT_SIZE, c.OVERLAY_LABEL_FONT_SIZE) == (210, 60)
    top = c.OVERLAY_NUM_POS[1] - c.OVERLAY_NUM_FONT_SIZE / 2 - c.OVERLAY_DRIFT_PX
    bottom = c.OVERLAY_LABEL_POS[1] + c.OVERLAY_LABEL_FONT_SIZE / 2 + c.OVERLAY_DRIFT_PX
    assert c.SAFE_TOP_PX <= top and bottom <= c.CAPTION_BAND_TOP_PX
    assert (c.OVERLAY_NUM_RGB, c.OVERLAY_LABEL_RGB, c.OVERLAY_HALO_RGB) == ("E3A332", "F2E6CC", "141418")
    assert (c.OVERLAY_DELAY_S, c.OVERLAY_FADE_S, c.OVERLAY_DRIFT_PX, c.OVERLAY_HALO_BLUR) == (0.3, 0.4, 24, 8)


def test_iris_o2() -> None:
    assert (c.IRIS_RGB, c.IRIS_ALPHA, c.IRIS_EDGE_PX) == ("1C262D", 0.9, 32)


def test_acceptance() -> None:
    test_approved_method_g2()
    test_chained_camera_c1()
    test_motion_layers_m1_to_m3()
    test_overlay_o1_top_zone_is_clear_of_ui_and_captions()
    test_iris_o2()
