"""The format sizes in constants.py follow from the measured speech rate (PLAN.md section 4,
p3c-contracts-voice, p3e-pauses-plan.md revision P1). Owned by no task, so always runs."""

import math

from pipeline import constants

TARGET_S = 65.0  # PLAN.md section 4: every video targets about 65 s
# The longest silence Kokoro left on its own at a sentence end in the pause audition (run
# 47934021942, edge_s in results.json): 1.089 s, where Kokoro splits its output into Results.
KOKORO_EDGE_S = 1.09


def test_word_sizes_are_the_seconds_at_the_speech_rate() -> None:
    low_s, high_s = constants.TIKTOK_SECONDS
    words_per_s = constants.SPEECH_WPM / 60
    assert constants.TIKTOK_WORDS == (math.ceil(low_s * words_per_s), math.floor(high_s * words_per_s))
    assert constants.TARGET_WORDS == round(TARGET_S * words_per_s)


def test_syllable_sizes_are_the_seconds_at_the_fitted_rate() -> None:
    """The rate already holds the pauses (they mostly fall inside Kokoro's own gaps)."""
    low_s, high_s = constants.TIKTOK_SECONDS
    per_syllable_s = 60 / constants.SPEECH_SYLLABLES_PER_MIN
    assert constants.TIKTOK_SYLLABLES == (math.ceil(low_s / per_syllable_s),
                                          math.floor(high_s / per_syllable_s))
    assert constants.TARGET_SYLLABLES == round(TARGET_S / per_syllable_s)


def test_pauses_are_ordered_and_stay_under_the_silence_limit() -> None:
    """A question gets the longer pause. The gap after a sentence is the larger of the pause and
    Kokoro's own gap, never the sum, so neither may reach QA's silence limit."""
    assert 0 < constants.SPEECH_SENTENCE_PAUSE_S < constants.SPEECH_QUESTION_PAUSE_S
    assert max(constants.SPEECH_QUESTION_PAUSE_S, KOKORO_EDGE_S) < constants.MAX_SILENCE_S
