# Gate 2 round 1: p3g-contracts-spec

Verdict: changes_requested. One blocking finding.

- tests/test_weekly_respec.py:84 (medium). Every respec shell case builds main's painted scripts from tests/fixtures/scripts/paint-demo.json, which has no `cast` key. After this branch merges, batch.py writes new scripts with `model_dump_json`, so every script written before p3g-writer merges carries `"cast": []`. Owner T4 says those get respecced too. No locked case covers an empty-list cast, so a guard written as `.cast == null` passes all 22 cases, then the first real respec dispatch refuses such a script and the run goes red.
- Fix: make one DEMOS entry in painted_main() hold the painted script with `"cast": []` (add the key to the parsed PAINTED JSON and dump it), so test_acceptance and test_paint_lists_the_respecced_scripts cover it. State in the docstring (and the p3g-respec task YAML notes if they say "no cast") that no cast means a missing key or an empty list. Windows skips this file: check any guard with a Python equivalent. Then rerun ruff on named files and the light suite, update the handoff, commit.
