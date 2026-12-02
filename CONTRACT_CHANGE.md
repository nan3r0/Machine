# Contract change: tests/visuals/test_paint.py helper `script()`

Which test: the helper `script()` (line 17 to 25), used by 7 of the 9 tests in tests/visuals/test_paint.py.

Why it is wrong: it does `json.loads` on paint-demo.json and then `Script.model_validate(raw)`. `publish_after` is then the string "2026-12-31". The models are strict (schema.py line 20, and line 4 says JSON strings are accepted only through `model_validate_json`), so it raises "publish_after: Input should be a valid date". The tests fail before paint.py is called, whatever paint.py does. Other tests pass a `date` object (tests/script/scripts.py line 31).

What it should say: after `raw["id"] = script_id`, add
`raw["publish_after"] = date.fromisoformat(raw["publish_after"])` (import `date` from datetime), or build with `Script.model_validate_json(json.dumps(raw))`.

Check: with that one line added in a throwaway copy of the test file (deleted afterwards), all 9 tests pass against the paint.py in this branch. Only test_acceptance and test_main_refuses_a_missing_folder_or_a_bad_script pass with the file as locked.
