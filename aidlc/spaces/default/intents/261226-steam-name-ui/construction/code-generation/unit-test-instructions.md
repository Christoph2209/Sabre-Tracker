# Unit Test Instructions

## Setup

pytest is already set up in `pyproject.toml` (`testpaths`, `pythonpath`), and the project's `.venv` has everything needed. No new test package.

## Run this work's tests

```bash
.venv/Scripts/python -m pytest tests/u6 -q
```

Run it from the project folder. The full suite is run by Build and Test.

## Scope and coverage

- Minimal strategy: at least one test per testable requirement and one happy path per new module; the name search also gets at least two error or edge cases. About 25 tests.
- The project has no minimum coverage percentage.
- The tkinter window is not unit tested. It is checked by running the app with sample data and looking at screenshots.

## Fakes

- No network: pass a fake `get_json=` to every data function. No test may call a game service.
- No display: never create a `tk.Tk()`, and import nothing that does so at import time.
- Settings tests use the existing `SABRE_TRACKER_HOME` fixture pointing at a temporary folder.

## Test data

Small sample replies in `tests/fixtures/`: `deadlock_steam_search.json` and `dota_search.json`, with invented names, account IDs and picture addresses, never a real person's.
