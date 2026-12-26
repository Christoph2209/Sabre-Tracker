# Integration Test Instructions

These are Standard-strategy integration tests: tests that cross a key boundary between parts of the app, without any network or display. They are part of the pytest suite each Unit wrote. This file says which tests cover which boundary and how to run them together.

## Framework and setup

- pytest, configured in `pyproject.toml` (`testpaths = ["tests"]`, `pythonpath = ["src"]`).
- Shared fixtures are in `tests/conftest.py`:
  - `tmp_appdata` points `SABRE_TRACKER_HOME` at `tmp_path`, so the real on-disk cache is used in a temporary folder.
  - `load_fixture` loads saved service replies.
- Set up the environment as in `build-instructions.md` section 2.

## Boundaries covered

| Boundary | What crosses it | Tests |
|---|---|---|
| ApiClient ↔ requests session | timeouts (capped at 15 s), 429 retry with `Retry-After`, typed errors | `tests/u1/test_http.py` |
| DeadlockData ↔ MatchCache (real disk) | match metadata cached once and read back; a broken file is fetched again | `tests/u2/test_deadlock_items.py`, `tests/u2/test_deadlock_loading.py` |
| Any game ↔ saved player game lists (real disk) | the last good list is saved and shown when the service is down or delayed | `tests/u2/test_cache_player_games.py`, `tests/u2/test_deadlock_loading.py`, `tests/u4/test_dota_loading.py` |
| LeagueData ↔ MatchCache ↔ Settings key file | `load_player` checks the key file first, then account, match list, cache and table | `tests/u3/test_league.py` (`test_load_player_*`, `test_*cache*`, `test_missing_key_raises_before_any_call`) |
| Settings ↔ file system | the Steam ID is saved atomically; the key file sits next to the `.exe` when frozen and in `src/` from source | `tests/u1/test_settings.py`, `tests/u3/test_settings_keys.py`, `tests/u5/test_runtime_key.py` |
| Build spec ↔ package | the spec's entry exists, the icon is where the app looks, no `.env` is bundled | `tests/u5/test_build_setup.py` |
| App ↔ tabs (import) | the whole app, all three tabs included, imports without opening a window | the recorded check's `import sabre_tracker.app` step |

## How to run

From the workspace root:

```
".venv/Scripts/python.exe" -m pytest tests/u1/test_http.py tests/u1/test_settings.py tests/u2/test_cache_player_games.py tests/u2/test_deadlock_items.py tests/u2/test_deadlock_loading.py tests/u3/test_league.py tests/u3/test_settings_keys.py tests/u4/test_dota_loading.py tests/u5/test_runtime_key.py tests/u5/test_build_setup.py -q
".venv/Scripts/python.exe" -c "import sys; sys.path.insert(0, 'src'); import sabre_tracker.app"
```

To show that no test touches the network or the window toolkit, run the whole suite with both blocked:

```
".venv/Scripts/python.exe" -c "import socket, sys; b=lambda *a, **k: (_ for _ in ()).throw(RuntimeError('network blocked')); socket.socket.connect=b; socket.create_connection=b; sys.modules['tkinter']=None; import pytest; sys.exit(pytest.main(['tests','-q','-p','no:cacheprovider']))"
```

## Expected coverage

- There is no coverage percentage floor (team testing posture, Q5 A).
- Every boundary in the table has at least one happy-path test and at least two error or edge tests. For example, the cache boundary covers a cached hit, a fresh fetch, and a broken file.

## Test data and environment

- Service replies come from `tests/fixtures/*.json`:
  - Riot samples written by hand, with made-up IDs.
  - Trimmed real CommunityDragon, Deadlock and OpenDota data.
  - None of them holds a key or a real account ID.
- The file system is always `tmp_path`, so the real `%LOCALAPPDATA%` and `src/.env` are never touched.
- The tkinter windows themselves are not tested automatically. They are checked by hand: run `python -m sabre_tracker` from `src/` and use each tab.
