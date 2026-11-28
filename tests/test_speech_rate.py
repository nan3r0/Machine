"""The format sizes in constants.py follow from the measured speech rate (PLAN.md section 4,
p3c-contracts-voice). Owned by no task, so always runs."""

import math

from pipeline import constants

TARGET_S = 65.0  # PLAN.md section 4: every video targets about 65 s
# Full stops per syllable of the two real scripts the spike voiced: sample-65s (31 stops, 315
# syllables) and demo-data (21, 292).
REAL_STOPS_PER_SYLLABLE = (31 + 21) / (315 + 292)


def test_word_sizes_are_the_seconds_at_the_speech_rate() -> None:
    low_s, high_s = constants.TIKTOK_SECONDS
    words_per_s = constants.SPEECH_WPM / 60
    assert constants.TIKTOK_WORDS == (math.ceil(low_s * words_per_s), math.floor(high_s * words_per_s))
    assert constants.TARGET_WORDS == round(TARGET_S * words_per_s)


def test_syllable_sizes_are_the_seconds_at_the_fitted_rate() -> None:
    low_s, high_s = constants.TIKTOK_SECONDS
    per_syllable_s = (60 / constants.SPEECH_SYLLABLES_PER_MIN
                      + REAL_STOPS_PER_SYLLABLE * constants.SPEECH_FULL_STOP_PAUSE_S)
    assert constants.TIKTOK_SYLLABLES == (math.ceil(low_s / per_syllable_s),
                                          math.floor(high_s / per_syllable_s))
    assert constants.TARGET_SYLLABLES == round(TARGET_S / per_syllable_s)
