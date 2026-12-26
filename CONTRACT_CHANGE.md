# CONTRACT_CHANGE: p3h-render

## Blocking: two locked tests contradict each other
- `tests/visuals/shots/test_render.py::test_compose_toon_takes_a_timeout` needs `timeout_s` in the signature
  of `compose.compose_toon`, with the default `COMPOSE_TIMEOUT_S`.
- `tests/visuals/toon/test_wire.py::test_render_writes_the_documents_and_composes_them` (line 140) unpacks
  every parameter of the real `compose_toon`, defaults filled in, into exactly 9 names. With `timeout_s` there
  are 10, so it fails with "too many values to unpack (expected 9)".

No honest signature passes both. The task YAML asks for the parameter (render budget, PRD.md R24; PLAN.md
says nothing about it), so `test_wire.py` is the one out of date. `toon.render` itself is unchanged.

What `test_wire.py` line 140 should say:

```python
    voice, under, over, cap, frames, final, fonts, log, knocks, timeout_s = steps.args("compose")
    assert timeout_s == c.COMPOSE_TIMEOUT_S
```

A scratch copy with this change passes.

## Needed before p3h-workflow-a: the documented CLI has no entry point
`pipeline/visuals/shots/__init__.py` documents `python -m pipeline.visuals.shots SCRIPTS_DIR IMAGES_DIR
OUT_DIR`. Python answers "No module named pipeline.visuals.shots.__main__; ... is a package and cannot be
directly executed". No test covers it and the file is outside this task's `paths_allowed`. New file
`pipeline/visuals/shots/__main__.py`:

```python
"""`python -m pipeline.visuals.shots`: see the package docstring."""

import sys

from pipeline.visuals.shots import main

if __name__ == "__main__":
    sys.exit(main())
```

Add a locked test that runs the module with a missing folder and expects exit code 2.
