# Handoff: p3h-director-counts

## Goal
Tell the director that two many shots in a row are fine when their counts differ.

## Status
Built by the orchestrator (three prompt strings). Awaiting CI and Gate 2.

## What changed (and why)
`pipeline/script/director.py`: the prompt rule, the `many` line and the docstring, as the task YAML says,
so two beats that each state a count both get drawn.

## Decisions made
none

## Tried and abandoned
none

## Known risks
No test covers the "use it whenever a beat counts things" wording (Architect note).

## Next step
Gate 2, CI, merge, then direct antikythera again.

## Docs
status.yaml id and workflow.md row at close-out.

## Evidence
`LOOM_TASK=p3h-director-counts pytest tests/script/test_director_counts.py tests/script/test_director.py`.
