# Contract change: p3g-respec

**Test:** `tests/test_weekly_respec.py::test_paint_lists_the_respecced_scripts`

**Why it is wrong:** it compares a sorted list with an unsorted one.

```python
assert sorted(text(tmp_path / "paint.list").split()) == [f"{name}.json" for name in DEMOS]
```

`DEMOS` is `("paint-demo", "paint-demo-two")`, so the right side is `["paint-demo.json", "paint-demo-two.json"]`. `-` sorts before `.`, so `sorted()` always puts `paint-demo-two.json` first. No implementation can pass it.

**It should say:**

```python
assert sorted(text(tmp_path / "paint.list").split()) == sorted(f"{name}.json" for name in DEMOS)
```

**Evidence:** the paint step's list in a Linux run holds exactly `paint-demo-two.json` and `paint-demo.json`, which is what the contract asks for. The test skips on Windows, so CI is where it fails.
