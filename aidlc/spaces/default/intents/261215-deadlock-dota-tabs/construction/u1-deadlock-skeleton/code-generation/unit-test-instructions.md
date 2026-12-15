# Unit Test Instructions: u1-deadlock-skeleton

## Framework and setup

- pytest, configured in `pyproject.toml` (`testpaths = ["tests"]`, `pythonpath = ["src"]`).
- Install once from the workspace root: `pip install -r requirements-dev.txt`

## Run this unit's tests

Run from the workspace root:

```
python -m pytest tests/u1 -q
```

Style checks for this unit's code:

```
black --check src/sabre_tracker tests/u1
ruff check src/sabre_tracker tests/u1
```

## Expected coverage

- No coverage percentage floor (team testing posture, Q5 A).
- Every data component (Settings, ApiClient, MatchCache, DeadlockData) and the formatting helpers get the happy path plus at least two error or edge cases, about 5–8 tests each (Standard strategy).
- The tkinter tab and window are not unit tested. They are checked by the manual skeleton run (`python -m sabre_tracker` from `src/`).

## Mocking and stubbing

- No network: fetch functions take an injectable `get_json`. ApiClient tests replace the session's `get` with a fake that returns scripted responses, and the injectable sleep is a no-op.
- No display: no test imports `tkinter`, `sabre_tracker.app` or `sabre_tracker.ui.tabs`.
- File system: the `tmp_appdata` fixture sets `SABRE_TRACKER_HOME` to `tmp_path`, so the real `%LOCALAPPDATA%` is never touched.
- Keys: no test reads `src/.env`. `load_api_key` is tested with a temporary `.env` in `tmp_path`.

## Test data

- `tests/fixtures/deadlock_match_history.json` and `tests/fixtures/deadlock_heroes.json` are trimmed real responses from the public Deadlock API. They hold a public account ID only, with no keys.
- Small edge-case data (an empty history, an unknown hero) is built inside the tests.
