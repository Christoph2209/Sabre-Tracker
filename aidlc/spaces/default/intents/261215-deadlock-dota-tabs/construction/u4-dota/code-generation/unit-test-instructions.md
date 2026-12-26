# Unit Test Instructions: u4-dota

## Framework and setup

- The tests use pytest, configured in `pyproject.toml` (`testpaths = ["tests"]`, `pythonpath = ["src"]`), as set up in U1.
- The project's virtual environment `.venv` holds pytest, Black and Ruff. To set it up again, run this from the workspace root: `".venv/Scripts/python.exe" -m pip install -r requirements-dev.txt`

## Run this unit's tests

From the workspace root:

```
".venv/Scripts/python.exe" -m pytest tests/u4 -q
```

Style checks for this unit's tests:

```
".venv/Scripts/python.exe" -m black --check tests/u4
".venv/Scripts/python.exe" -m ruff check tests/u4
```

The earlier units' tests must stay green after `app.py` changes:

```
".venv/Scripts/python.exe" -m pytest tests/u1 tests/u2 tests/u3 -q
```

## Expected coverage

- There is no coverage percentage floor (team testing posture, Q5 A).
- Each part of DotaData (loading, and stats with the filter) gets the happy path plus at least two error or edge cases. That is about 5–8 tests per part under the Standard strategy, and about 30 tests in all.
- This unit fixes no bug. The bugfix scope's regression obligation is met by keeping the U1–U3 suites green.
- The tkinter tab is not unit tested. It is checked by the manual run: `".venv/Scripts/python.exe" -m sabre_tracker` from `src/`.

## Mocking and stubbing

- **No network:** fetch functions take an injectable `get_json`. Tests replace it with a fake that does one of these:
  - returns saved fixtures by URL;
  - records the request parameters;
  - counts calls;
  - raises `ServiceError(404)`, `ServiceUnavailable` or `ServiceDelayed`.
- **No key:** OpenDota needs none, and no test reads `src/.env`.
- **Hero list:** the in-memory hero list is reset between tests by an autouse fixture.
- **No display:** no test imports `tkinter`, `sabre_tracker.app` or `sabre_tracker.ui.tabs`.
- **File system:** the `tmp_appdata` fixture points the app data folder at `tmp_path`, so the saved game list never touches the real `%LOCALAPPDATA%`.

## Test data

- `dota_matches.json` is a trimmed real OpenDota `players/{id}/matches` reply for a public account. The reply has no account ID in it, and the tests use a made-up account ID.
- `dota_heroes.json` is trimmed real OpenDota `constants/heroes` data.
- Small edge cases are built inside the tests: an empty reply, an abandoned game, an unknown hero, an unknown mode, and a game with zero deaths.
