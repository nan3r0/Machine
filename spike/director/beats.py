"""Beat split for the director spike: whole sentences of the voice's own pause rule, merged while short."""

from pipeline import constants as c
from pipeline.script.validate import sentence_pauses

BEAT_MIN_S = 2.0  # about five words at TOON_DRY_WORD_S, so "They were wrong." joins the next sentence


def split(text: str) -> list[str]:
    """Sentences joined by one space until a beat reaches BEAT_MIN_S dry; only the last may stay short."""
    beats: list[str] = []
    pending: list[str] = []
    for sentence, _ in sentence_pauses(text, 0.0, 0.0):
        pending.append(sentence)
        if len(" ".join(pending).split()) * c.TOON_DRY_WORD_S >= BEAT_MIN_S:
            beats.append(" ".join(pending))
            pending = []
    if pending:
        beats.append(" ".join(pending))
    return beats
