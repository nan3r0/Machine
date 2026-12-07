"""The format sizes in constants.py follow from the measured speech rate and the inserted pauses
(PLAN.md section 4, p3c-contracts-voice, p3e-pauses-plan.md revision P1). Owned by no task, so
always runs."""

import math

from pipeline import constants

TARGET_S = 65.0  # PLAN.md section 4: every video targets about 65 s
# The seven texts the pause audition voiced (run 47934021942): 2052 syllables, 129 sentence pauses
# and 6 question pauses.
REAL_SYLLABLES = 2052
REAL_SENTENCE_PAUSES = 129
REAL_QUESTION_PAUSES = 6
# The longest silence Kokoro left on its own at a sentence end in the audition (edge_s in
# results.json): 1.089 s, where Kokoro splits its output into Results.
KOKORO_EDGE_S = 1.09


def test_word_sizes_are_the_seconds_at_the_speech_rate() -> None:
    low_s, high_s = constants.TIKTOK_SECONDS
    words_per_s = constants.SPEECH_WPM / 60
    assert constants.TIKTOK_WORDS == (math.ceil(low_s * words_per_s), math.floor(high_s * words_per_s))
    assert constants.TARGET_WORDS == round(TARGET_S * words_per_s)


def test_syllable_sizes_are_the_seconds_at_the_fitted_rate() -> None:
    low_s, high_s = constants.TIKTOK_SECONDS
    pauses_s = (REAL_SENTENCE_PAUSES * constants.SPEECH_SENTENCE_PAUSE_S
                + REAL_QUESTION_PAUSES * constants.SPEECH_QUESTION_PAUSE_S)
    per_syllable_s = 60 / constants.SPEECH_SYLLABLES_PER_MIN + pauses_s / REAL_SYLLABLES
    assert constants.TIKTOK_SYLLABLES == (math.ceil(low_s / per_syllable_s),
                                          math.floor(high_s / per_syllable_s))
    assert constants.TARGET_SYLLABLES == round(TARGET_S / per_syllable_s)


def test_pauses_are_ordered_and_the_gap_cap_stays_under_the_silence_limit() -> None:
    """A question gets the longer pause. The voice cuts a sentence-end gap back to GAP_CAP_S, which
    sits above Kokoro's own longest gap (so the cap only trims inserted silence) and below QA's
    silence limit."""
    assert 0 < constants.SPEECH_SENTENCE_PAUSE_S < constants.SPEECH_QUESTION_PAUSE_S < constants.GAP_CAP_S
    assert KOKORO_EDGE_S < constants.GAP_CAP_S < constants.MAX_SILENCE_S
