# Contract change request: p3g-writer-retry

## Test
`tests/script/test_survivors.py::test_writer_that_always_fails_is_asked_script_attempts_times`
(locked, owned by a done task, outside this task's `paths_allowed`).

## Why it fails
It replaces `generate.write_script` with a fake that takes exactly three arguments:

```python
def writer(source: SourceFile, script_id: str, publish_after: Any) -> Script:
    ...
    return real(source, script_id, publish_after)
```

The fake raises `GenerateError` for one script, so `batch._write` makes its second call. The new
contract (task YAML, `write_script` docstring, `tests/script/test_writer_retry.py`) says that call
passes the first error's text as `problem`. The fake has no such parameter:
`TypeError: ... got an unexpected keyword argument 'problem'`.

No honest implementation passes both. The only ways round it are catching `TypeError` or passing
the reason through hidden module state.

## What it should say
The fake accepts and forwards the new parameter. Nothing else in the test changes.

```python
def writer(source: SourceFile, script_id: str, publish_after: Any,
           problem: str | None = None) -> Script:
    calls.append(script_id)
    if script_id == slug(1):
        raise generate.GenerateError("writer output invalid")
    return real(source, script_id, publish_after, problem)
```

The three-argument lambdas in `test_batch_toon.py` and `test_batch_visuals.py` still pass, because
they never raise and the first call passes no `problem`.
