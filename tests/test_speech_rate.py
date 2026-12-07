"""The format sizes in constants.py follow from the measured speech rate and the inserted pauses
(PLAN.md section 4, p3c-contracts-voice, p3e-pauses-plan.md). Owned by no task, so always runs."""

import math

from pipeline import constants

TARGET_S = 65.0  # PLAN.md section 4: every video targets about 65 s
# The two real scripts the spike voiced: sample-65s (315 syllables, 31 sentences, so 30 pauses) and
# demo-data (292, 21, so 20). Neither has a question or an exclamation.
REAL_SYLLABLES = 315 + 292
REAL_SENTENCE_PAUSES = 30 + 20
# Kokoro's own silence at a sentence edge, on top of the inserted pause. Unmeasured until
# p3e-pause-audition; this keeps the longest pause clear of QA's silence limit.
KOKORO_EDGE_S = 0.4


def test_word_sizes_are_the_seconds_at_the_speech_rate() -> None:
    low_s, high_s = constants.TIKTOK_SECONDS
    words_per_s = constants.SPEECH_WPM / 60
    assert constants.TIKTOK_WORDS == (math.ceil(low_s * words_per_s), math.floor(high_s * words_per_s))
    assert constants.TARGET_WORDS == round(TARGET_S * words_per_s)


def test_syllable_sizes_are_the_seconds_at_the_fitted_rate() -> None:
    low_s, high_s = constants.TIKTOK_SECONDS
    per_syllable_s = (60 / constants.SPEECH_SYLLABLES_PER_MIN
                      + REAL_SENTENCE_PAUSES * constants.SPEECH_SENTENCE_PAUSE_S / REAL_SYLLABLES)
    assert constants.TIKTOK_SYLLABLES == (math.ceil(low_s / per_syllable_s),
                                          math.floor(high_s / per_syllable_s))
    assert constants.TARGET_SYLLABLES == round(TARGET_S / per_syllable_s)


def test_pauses_are_ordered_and_stay_under_the_silence_limit() -> None:
    """A question gets the longer pause, and no inserted pause trips QA's silence check."""
    assert 0 < constants.SPEECH_SENTENCE_PAUSE_S < constants.SPEECH_QUESTION_PAUSE_S
    assert constants.SPEECH_QUESTION_PAUSE_S + KOKORO_EDGE_S < constants.MAX_SILENCE_S
