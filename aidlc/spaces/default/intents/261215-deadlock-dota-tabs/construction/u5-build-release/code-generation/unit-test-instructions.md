# Unit Test Instructions: u5-build-release

## Framework and setup

- The tests use pytest, configured in `pyproject.toml` (`testpaths = ["tests"]`, `pythonpath = ["src"]`), as set up in U1.
- The project's virtual environment `.venv` holds pytest, Black and Ruff. After this unit it can also hold PyInstaller. From the workspace root, run: `".venv/Scripts/python.exe" -m pip install -r requirements-dev.txt`

## Run this unit's tests

From the workspace root:

```
".venv/Scripts/python.exe" -m pytest tests/u5 -q
```

To check the style of this unit's tests:

```
".venv/Scripts/python.exe" -m black --check tests/u5
".venv/Scripts/python.exe" -m ruff check tests/u5
```

The earlier units' tests must stay green:

```
".venv/Scripts/python.exe" -m pytest tests/u1 tests/u2 tests/u3 tests/u4 -q
```

## Expected coverage

- There is no coverage percentage floor (team testing posture, Q5 A).
- Each part gets the happy path plus at least two error or edge cases, for about 10 tests in all. The parts are:
  - the build file;
  - the runtime key folder;
  - the requirements lists.
- The bugfix regression is a test that the spec bundles no `.env` and names an entry point that exists. That guards the build that U3 broke.
- The real PyInstaller build and the `.exe` smoke check are not unit tests. Step 8 of the plan builds once by hand, and the person runs the smoke check.

## Mocking and stubbing

- No build in tests: the spec and requirements files are read as text, and no test runs PyInstaller.
- No real key: the runtime-key tests set `sys.frozen` and `sys.executable` with `monkeypatch` so they point into `tmp_path`, and they write a dummy `.env` there. No test reads `src/.env`.
- No network and no display: no test imports `tkinter`, `sabre_tracker.app` or `sabre_tracker.ui.tabs`.

## Test data

- There are no fixture files. The tests read the repository's own `src/SabreTracker3.spec`, `requirements.txt`, `requirements-dev.txt` and the `src/sabre_tracker` sources, and write a dummy `.env` in `tmp_path`.
