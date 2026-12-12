# p3g-writer-retry-tests

## Goal
Let the always-failing fake writer in `tests/script/test_survivors.py` accept the retry reason, so the p3g-writer-retry implementation (which calls `write_script(..., problem=...)` on a retry) does not hit a TypeError in the fake.

## Status
done

## What changed
- `tests/script/test_survivors.py`, `test_writer_that_always_fails_is_asked_script_attempts_times`: the fake `writer` takes `problem: str | None = None` and forwards it to the real `write_script` only when it is given. On main no caller passes `problem` and the real function takes three arguments, so forwarding `problem=None` unconditionally would break the test there. Nothing else in the test changed.

## Decisions made
- Forward with a keyword (`problem=problem`), matching how the notes describe the retry call.

## Tried and abandoned
none

## Known risks
- The forwarding branch (`problem` given) only runs once p3g-writer-retry lands; on main it is not exercised. The fake raises for `slug(1)` before forwarding anyway, and `slug(2)` succeeds first time, so in this test the branch is reached only if the batch retries a successful script, which it does not.

## Next step
Merge, then p3g-writer-retry can pass this test.

## Docs
none

## Evidence
- `pytest -q --tb=short tests/script/test_survivors.py` through the local `tests` shim (stray site-packages `tests` package, lessons.md 2026-11-27): 27 passed.
- `ruff check tests/script/test_survivors.py`: all checks passed.
