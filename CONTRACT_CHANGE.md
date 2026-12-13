# Contract change: p3g-spec-rules

## Which test
`tests/test_queue_scripts.py::test_acceptance` (R12.3, every queue file passes `validate.problems`).

## Why it cannot pass as written
The task strips four toon scripts. There are now six. Weekly-scripts added
`queue/approved/mechanical-turk.json` and `queue/approved/perytons.json` (commit df30d73,
2026-12-12) with toon specs and no cast kinds. With the T8 rules both fail:

- mechanical-turk: 7 missing kinds, plus year counters in scenes 1 and 7, unsaid counter labels in
  scenes 1, 3 and 7, and still pull_outs in scenes 5 and 7.
- perytons: 4 missing kinds and a still pull_out in scene 4.

Neither file is in this task's `paths_allowed`. The test itself is right.

## What should change
In `.harness/tasks/phase3g/11_spec_rules.yaml`, on main:

- add `queue/approved/mechanical-turk.json` and `queue/approved/perytons.json` to `paths_allowed`;
- in `notes`, "the four toon scripts" becomes "the six toon scripts".

Then strip both the same way (`cast` becomes `[]`, every `visual.data` becomes `{}`). Checked in
memory: both stripped scripts pass the new `validate.problems` with no problems.

## Knock-on effect
The respec cap is `SCRIPTS_PER_BATCH` (4), so seven scripts without a cast (these six and linear-b)
need two respec dispatches.
