"""The act spike's look: cartoon base with cinematic dust and glow (owner, 2026-12-18, style 4a).

Every colour lives in PALETTE and is read when a frame renders. LOOK holds the non-colour knobs.
"""

PALETTE: dict[str, tuple[int, int, int]] = {
    "bg_top": (24, 92, 124),
    "bg_bottom": (6, 24, 52),
    "line": (14, 16, 30),
    "gold_hi": (255, 214, 84),
    "gold_lo": (214, 112, 20),
    "rock_hi": (168, 158, 176),
    "rock_lo": (70, 62, 92),
    "xray": (8, 22, 48),
    "scan": (90, 250, 220),
    "text": (255, 255, 255),
    "hot": (255, 200, 70),
    "stroke": (10, 12, 24),
    "cloth": (40, 128, 176),
}

LOOK = {"grain": 8.0, "glow": 0.55, "shadow": 22, "dust": 70, "vignette": 0.22}


def rgb(name: str, k: float = 1.0) -> tuple[float, float, float]:
    """A palette colour, read now, optionally scaled darker (k < 1) or lighter (k > 1)."""
    r, g, b = PALETTE[name]
    return (min(255.0, r * k), min(255.0, g * k), min(255.0, b * k))
