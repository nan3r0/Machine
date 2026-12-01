# p3c-syllables

## Goal
validate.py predicts spoken length from syllables and full stops and rejects a script outside TIKTOK_SECONDS.

## Status
done

## What changed (and why)
- `pipeline/script/validate.py`: added `spell_numbers`, `syllables`, `full_stops`, `predicted_seconds` (rules from the locked test docstring, no silent-e rule). `_length_problems` yields "narration: predicted N seconds, must be A to B". Word range kept as a size cap. `predicted_seconds` reads SPEECH_SYLLABLES_PER_MIN and SPEECH_FULL_STOP_PAUSE_S (0 now), nothing hardcoded.

## Decisions made
- Cardinals cover up to trillions via a scale table; years use the pair rule only for 4 digits, no comma, no decimal.

## Tried and abandoned
none

## Known risks
- The rate was fitted on two spike texts; a script with many unusual words (acronyms, abbreviations) may drift.

## Next step
Owner reviews and pushes.

## Docs
none (validate.py docstring for `problems` updated in the diff).

## Evidence
`pytest tests` (tests package preloaded): 1890 passed, 384 skipped (heavy). ruff clean, mypy --strict clean.
