"""Pool worker for the preview: a module of its own so spawned workers can import it."""

import numpy as np

from spike.act.act import frame

_state: dict = {}


def init_worker(outfit: str, stage: str, cues: list, timings: list) -> None:
    _state.update(outfit=outfit, stage=stage, cues=cues, timings=timings)


def render_at(t: float) -> np.ndarray:
    return frame(_state["outfit"], _state["stage"], _state["cues"], _state["timings"], t)
