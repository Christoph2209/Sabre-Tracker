# Code Summary: u1-deadlock-skeleton

## Files created

All new. No existing file was changed (`requirements.txt`, the spec files, `src/TrackerUI.py`, `src/LeagueTracker.py`, `src/ValorantTracker.py`, `README.md`, `.gitignore` are untouched; `src/.env` was never read).

- Config: `pyproject.toml`, `requirements-dev.txt`, `.github/workflows/checks.yml`
- Package: `src/sabre_tracker/__init__.py`, `__main__.py`, `app.py`, `settings.py`, `http.py`, `cache.py`
- Games: `src/sabre_tracker/games/__init__.py`, `games/deadlock.py`
- UI: `src/sabre_tracker/ui/__init__.py`, `ui/format.py`, `ui/theme.py`, `ui/tabs/__init__.py`, `ui/tabs/deadlock_tab.py`
- Tests: `tests/__init__.py`, `tests/conftest.py`, `tests/u1/__init__.py`, `tests/u1/test_settings.py`, `test_http.py`, `test_cache.py`, `test_deadlock.py`, `test_format.py`
- Fixtures: `tests/fixtures/deadlock_match_history.json` (6 trimmed real matches, public account ID only), `tests/fixtures/deadlock_heroes.json` (5 trimmed heroes)

## Key implementation decisions

- `settings.parse_steam_id` is the one Steam ID check. It accepts digits only and converts a 17-digit Steam64 ID to the 32-bit account ID.
- `settings.write_json_atomic` is shared by Settings and MatchCache.
- `http.get_json` caps every timeout at 15 s. It retries a 429 at most 3 times, honouring Retry-After (default 2 s, capped at 10 s), then raises `ServiceDelayed`. Network failures raise `ServiceUnavailable`, other errors `ServiceError`, and an unreadable 200 body `ApiError`. `get_bytes` serves image downloads.
- MatchCache cleans game names and match IDs, so no file is written outside its folder.
- Deadlock response fields are mapped in one place (`HISTORY_FIELDS` in `games/deadlock.py`). `won` means `match_result == player_team`, checked against the API's own `player_match_outcome`. History is sorted newest first before trimming to N games.
- If the hero list fails to load, the tab still shows games, as `Hero <id>` with placeholder icons.
- Theme uses a darker button blue (#1f6fc5) so white text reaches 4.5:1. Measured contrast: secondary text 5.65–6.93:1, W/L labels 6.94 and 4.76:1.
- On the K/D/A chart, each series has its own colour and line style, and each game's result is shown by shape (circle = win, triangle = loss), not by colour alone.
- The window is built only in `app.main()`. Importing `sabre_tracker.app` opens no window.

## Test coverage summary

- 69 pytest tests pass (`python -m pytest tests/u1 -q`: `69 passed in 1.43s`):
  - Settings: 16
  - ApiClient: 11
  - MatchCache: 7
  - DeadlockData: 19
  - Formatting helpers: 16
- Every component has a happy path plus at least two error or edge cases. No test uses the network, a display or `src/.env`.
- `black --check src/sabre_tracker tests` and `ruff check src/sabre_tracker tests` both pass.
- No coverage floor applies (team posture).

## Tests written but not executed here

- **The GitHub Actions workflow** has not run yet, because nothing has been pushed. It runs on the first push or pull request.
- **The manual skeleton run** (`python -m sabre_tracker` from `src/`, then search a public Steam ID and see the tile, cards and chart) is left to the person. No one was at the window during the build. The data path was exercised live without a window: a Steam64 ID was converted, and 5 games were fetched and tabled.

## Deviations from the plan

- Added `tests/u1/__init__.py`. `tests/fixtures/` was created in Step 10 together with its files, not in Step 2.
- `load_fixture` is a pytest fixture that returns a loader function.
- Added helpers the plan did not name:
  - `http.get_bytes`
  - `settings.write_json_atomic`
  - In `games/deadlock.py`: `validate_count`, `parse_heroes`, `hero_for`
  - In `theme.py`: `PlaceholderEntry`, `photo_image`, `clear`
- `mode` holds the raw `match_mode` number. U1 cards don't show the mode; U2 maps it to names.
- The optional Deadlock API key is not wired in: the public API needs none, and the plan does not name it.
- No data-model element beyond the plan and `components.md` was added.
