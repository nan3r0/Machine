# p3g-validate security review round 1: changes_requested

- pipeline/script/validate.py:396 (medium). Beat cues, counter_cue and locate cue are only length-capped, then compared after _word_key drops every non-alphanumeric character. "Pacific<!--", "Pacific‮" or "Pacific://x" pass when the narration says "Pacific". Every other model-written string goes through _text_problem.
- Fix: run _text_problem on each cue (all three kinds) in _cue_problems, before or alongside the word match.
- Gate 2 approved (notes only).
