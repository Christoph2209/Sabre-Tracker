# Unit Test Instructions: u3-league-port

## Framework and setup

- pytest, configured in `pyproject.toml` (`testpaths = ["tests"]`, `pythonpath = ["src"]`), as set up in U1.
- The project's virtual environment `.venv` holds pytest, Black and Ruff. To set it up again from the workspace root: `".venv/Scripts/python.exe" -m pip install -r requirements-dev.txt`

## Run this unit's tests

Run from the workspace root:

```
".venv/Scripts/python.exe" -m pytest tests/u3 -q
```

Style checks for this unit's tests:

```
".venv/Scripts/python.exe" -m black --check tests/u3
".venv/Scripts/python.exe" -m ruff check tests/u3
```

The earlier units' tests must stay green after this unit's changes to `settings.py` and `app.py`:

```
".venv/Scripts/python.exe" -m pytest tests/u1 tests/u2 -q
```

## Expected coverage

- No coverage percentage floor (team testing posture, Q5 A), so Build and Test has no line floor to check.
- Each component this unit adds to (the Riot key lookup in Settings, LeagueData, the League stats) gets the happy path plus at least two error or edge cases, about 5–8 tests each (Standard strategy), about 30 tests in all.
- Targeted regression (bugfix scope floor): an Arena match with no rune data, no role and an unusual team ID becomes a table row instead of failing the search.
- The tkinter tab is not unit tested. It is checked by the manual run (`".venv/Scripts/python.exe" -m sabre_tracker` from `src/`).

## Mocking and stubbing

- No network: fetch functions take an injectable `get_json`, which tests replace with a fake that returns saved fixtures, counts calls, or raises `ServiceError(404)`, `ServiceError(403)` or `ServiceUnavailable`.
- No real key: key tests write a temporary `.env` in `tmp_path` and point the key folder at it. LeagueData tests pass a dummy key or stub `require_api_key`. No test reads `src/.env`.
- The in-memory champion and item caches are reset between tests by a fixture.
- No display: no test imports `tkinter`, `sabre_tracker.app` or `sabre_tracker.ui.tabs`.
- File system: the `tmp_appdata` fixture sets `SABRE_TRACKER_HOME` to `tmp_path`, so MatchCache never touches the real `%LOCALAPPDATA%`.

## Test data

- Riot samples (`league_account.json`, `league_match_ids.json`, `league_match_ranked.json`, `league_match_arena.json`) are written by hand from the match-v5 fields the old `LeagueTracker.py` reads, with made-up PUUIDs and match IDs. Real ones would need the Riot key, which the build never reads.
- CommunityDragon samples (`league_champions.json`, `league_items.json`) are trimmed real public responses.
- Small edge-case data (an empty match list, an unknown champion, empty item slots) is built inside the tests.
