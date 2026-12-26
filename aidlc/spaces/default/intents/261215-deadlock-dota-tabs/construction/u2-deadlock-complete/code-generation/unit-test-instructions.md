# Unit Test Instructions: u2-deadlock-complete

## Framework and setup

- pytest, configured in `pyproject.toml` (`testpaths = ["tests"]`, `pythonpath = ["src"]`), as set up in U1.
- The project's virtual environment `.venv` holds pytest, Black and Ruff. To set it up again from the workspace root: `".venv/Scripts/python.exe" -m pip install -r requirements-dev.txt`

## Run this unit's tests

Run from the workspace root:

```
".venv/Scripts/python.exe" -m pytest tests/u2 -q
```

Style checks for this unit's tests:

```
".venv/Scripts/python.exe" -m black --check tests/u2
".venv/Scripts/python.exe" -m ruff check tests/u2
```

U1's tests must stay green after this unit's changes to `cache.py` and `deadlock.py`:

```
".venv/Scripts/python.exe" -m pytest tests/u1 -q
```

## Expected coverage

- No coverage percentage floor (team testing posture, Q5 A), so Build and Test has no line floor to check.
- Each component this unit adds to (MatchCache saved game lists, Deadlock items, Deadlock stats and filtering, loading and error mapping) gets the happy path plus at least two error or edge cases, about 5–8 tests each (Standard strategy), about 32 tests in all.
- The tkinter tab is not unit tested. It is checked by the manual run (`".venv/Scripts/python.exe" -m sabre_tracker` from `src/`).

## Mocking and stubbing

- No network: fetch functions take an injectable `get_json`, which tests replace with a fake that returns saved fixtures, counts calls, or raises `ServiceUnavailable`, `ServiceDelayed` or `ServiceError`.
- The item thread pool runs for real in tests, with the fake `get_json`, so it needs no network either.
- The in-memory hero and item asset caches are reset between tests by a fixture, so one test's assets never leak into another.
- No display: no test imports `tkinter`, `sabre_tracker.app` or `sabre_tracker.ui.tabs`.
- File system: the `tmp_appdata` fixture sets `SABRE_TRACKER_HOME` to `tmp_path`, so MatchCache never touches the real `%LOCALAPPDATA%`.

## Test data

- New fixtures: `tests/fixtures/deadlock_match_metadata.json` (one trimmed real match metadata reply) and `tests/fixtures/deadlock_items.json` (a few trimmed real item assets, both shop items and ability upgrades). They hold public account IDs only, with no keys.
- U1's `deadlock_match_history.json` and `deadlock_heroes.json` are reused for stats and filtering.
- Small edge-case data (a game with no items, an unknown mode, a broken saved list) is built inside the tests.
