# ENV_ISSUE (p3i-look-contracts)

Resolved: run tests through the project virtualenv, `.venv/Scripts/python.exe -m pytest ...`.

The global Python fails at collection on test files that import from `tests` (test_render, test_layout):

    ImportError: cannot import name 'media' from 'tests' (...\Python311\Lib\site-packages\tests\__init__.py)

A third-party package installed a top-level `tests` package into the global site-packages, and the repo has no `tests/__init__.py`, so `from tests import media` resolves to the stray package. The venv has no such package, so the same tests collect and run there (sessions 3 and 4).

Optional owner cleanup: find the package that owns the global `site-packages/tests` (`pip show -f` on suspects) and uninstall it.
