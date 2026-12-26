# Test Results: Build and Test

Run on 2026-12-23 on the developer's Windows 10 PC, Python 3.13 (`.venv`), from the workspace root unless noted. Every command below was run in this stage.

## Build

| Step | Command | Exit | Result |
|---|---|---|---|
| Install | `".venv/Scripts/python.exe" -m pip install -r requirements-dev.txt` (run in U5; the environment is current) | 0 | pyinstaller, pytest, black, ruff and the runtime packages are installed |
| Headless import | `".venv/Scripts/python.exe" -c "import sys; sys.path.insert(0, 'src'); import sabre_tracker.app"` | 0 | `import ok` |
| `.exe` build | from `src/`: `"../.venv/Scripts/python.exe" -m PyInstaller --noconfirm SabreTracker3.spec` | 0 | `Build complete!`, see the log below |
| No key bundled | `find src/build src/dist -iname "*.env*"` | 0 | nothing listed |

- **`.exe`:** `src/dist/SabreTracker3.exe`, 115,074,847 bytes.
- **Build log:** `construction/build-and-test/pyinstaller-build.log`.
- **Packed-file lists** (`src/build/SabreTracker3/*.toc`): the only matches for `.env` are the module names `google.auth.environment_vars` and `jinja2.environment`. There is no `.env` file.

## Unit tests (each Unit's own command, each run once)

The U1 instructions call `python`, `black` and `ruff` without a path. They were run with `.venv/Scripts` first on `PATH`, which is how an activated venv works, so they ran with the project's own tools. The system `C:\Python314\python.exe` has no pytest.

| Unit | Command | Exit | Passed | Failed | Skipped |
|---|---|---|---|---|---|
| u1-deadlock-skeleton | `python -m pytest tests/u1 -q` | 0 | 69 | 0 | 0 |
| u2-deadlock-complete | `".venv/Scripts/python.exe" -m pytest tests/u2 -q` | 0 | 48 | 0 | 0 |
| u3-league-port | `".venv/Scripts/python.exe" -m pytest tests/u3 -q` | 0 | 51 | 0 | 0 |
| u4-dota | `".venv/Scripts/python.exe" -m pytest tests/u4 -q` | 0 | 44 | 0 | 0 |
| u5-build-release | `".venv/Scripts/python.exe" -m pytest tests/u5 -q` | 0 | 20 | 0 | 0 |
| **Total** | | | **232** | **0** | **0** |

The cumulative commands in the U2–U5 instructions (for example `pytest tests/u1 tests/u2 tests/u3 -q`) run the same tests as the rows above, so they are not counted again. The full suite gives the same 232.

## Full suite and style

| Check | Command | Exit | Result |
|---|---|---|---|
| Full suite | `".venv/Scripts/python.exe" -m pytest tests -q` | 0 | 232 passed in about 1.3 s |
| Full suite, network and tkinter blocked | the blocked-run command in `integration-test-instructions.md` | 0 | 232 passed in 1.18 s |
| Black, whole package and tests | `black --check src/sabre_tracker tests` | 0 | 43 files left unchanged |
| Ruff, whole package and tests | `ruff check src/sabre_tracker tests` | 0 | All checks passed |
| Black and Ruff, U1 scope | `black --check src/sabre_tracker tests/u1`, `ruff check src/sabre_tracker tests/u1` | 0, 0 | clean |
| Black and Ruff, U2–U5 tests | `black --check tests/u2 tests/u3 tests/u4 tests/u5`, `ruff check tests/u2 tests/u3 tests/u4 tests/u5` | 0, 0 | clean |

## Integration tests

| Command | Exit | Result |
|---|---|---|
| The boundary test files listed in `integration-test-instructions.md` | 0 | 164 passed in 0.57 s |
| App import with all three tabs | 0 | `import ok` |

## Failures

None. No build or test command failed.

## Coverage

- There is no coverage percentage floor: the team testing posture (Q5 A) has none, and the bugfix scope adds none. No coverage tool is configured, and no coverage command was needed or run.
- Coverage is judged by the per-component targets in the Target Verification Matrix (`build-and-test-summary.md`).

## Tests per component (`def test_` count; parametrized cases run more)

| Component | Files | Test functions |
|---|---|---|
| ApiClient | `u1/test_http.py` | 11 |
| MatchCache and saved game lists | `u1/test_cache.py`, `u2/test_cache_player_games.py` | 7 + 7 |
| Settings (Steam ID and keys) | `u1/test_settings.py`, `u3/test_settings_keys.py`, `u5/test_runtime_key.py` | 10 + 7 + 5 |
| Format helpers | `u1/test_format.py` | 5 |
| DeadlockData | `u1/test_deadlock.py`, `u2/test_deadlock_items.py`, `u2/test_deadlock_loading.py`, `u2/test_deadlock_stats.py` | 13 + 12 + 7 + 9 |
| LeagueData | `u3/test_league.py`, `u3/test_league_stats.py` | 25 + 8 |
| DotaData | `u4/test_dota_loading.py`, `u4/test_dota_stats.py` | 18 + 9 |
| Build setup | `u5/test_build_setup.py` | 13 |
