# ENV_ISSUE (p3i-look-contracts)

`pytest tests/visuals/board/test_render.py` fails at collection on this machine:

    ImportError: cannot import name 'media' from 'tests' (...\Python311\Lib\site-packages\tests\__init__.py)

A third-party package installed a top-level `tests` package into the global site-packages, and the repo has no `tests/__init__.py`, so `from tests import media` resolves to the stray package. Tried `python -m pytest`, plain `pytest`, and `--import-mode=prepend -o pythonpath=.`; all fail the same way.

Fix (owner): find the package that owns `site-packages/tests` (`pip show -f` on suspects) and uninstall it, or run tests in a virtualenv.
