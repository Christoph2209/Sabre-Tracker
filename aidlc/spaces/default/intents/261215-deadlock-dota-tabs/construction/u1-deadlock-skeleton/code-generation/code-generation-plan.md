# Code Generation Plan: u1-deadlock-skeleton

## Summary

- Builds: the new `sabre_tracker` package with a thin Deadlock tab (Steam ID search, one win-rate tile, match cards, a K/D/A chart) and the GitHub checks
- Touches: `src/sabre_tracker/` (new), `tests/` (new), `pyproject.toml` (new), `.github/workflows/checks.yml` (new), `requirements-dev.txt` (new)
- Tests: about 30 pytest unit tests across Settings, ApiClient, MatchCache, DeadlockData and the formatting helpers, all with saved sample responses and no network or display

Inputs: `unit-of-work.md` (U1), `unit-of-work-story-map.md`, `components.md`, `decisions.md`, `requirements.md`. The Testing Contract is test-after: build each layer, then write and run its tests before the next layer.

Existing files left as they are: `src/TrackerUI.py`, `src/LeagueTracker.py`, `src/ValorantTracker.py`, `requirements.txt`, both spec files, `README.md`, `src/.env` (never read or bundled). The old League window keeps working unchanged.

## Steps

- [x] **Step 1: Package skeleton and project config** (FR1.4, FR10.2)
  - Create `src/sabre_tracker/__init__.py`, `__main__.py` (calls `app.main()`), and the empty packages `ui/`, `ui/tabs/`, `games/`.
  - Create `pyproject.toml` with project metadata, Black settings (line length 100, target py313), Ruff settings (rules E, F, I, B, UP; `src` paths), and pytest settings (`testpaths = ["tests"]`, `pythonpath = ["src"]`).
  - Create `requirements-dev.txt` with `-r requirements.txt`, `pytest`, `black`, `ruff`.

- [x] **Step 2: Test runner ready** (FR10.1)
  - Create `tests/__init__.py`, `tests/conftest.py` (a `tmp_appdata` fixture that points the app data folder at `tmp_path`, and a `load_fixture(name)` helper reading `tests/fixtures/`), and `tests/fixtures/`.
  - Verify the command `python -m pytest tests/u1 -q` runs (collects zero tests at this point).

- [x] **Step 3: Settings — implement** (FR2.1, FR2.2, FR2.3, FR2.4, FR9.4)
  - `src/sabre_tracker/settings.py`:
    - `app_data_dir()` returns `%LOCALAPPDATA%\SabreTracker` (falls back to `~/.sabretracker` off Windows), overridable by the env var `SABRE_TRACKER_HOME` for tests.
    - `load_steam_id()` / `save_steam_id(account_id)` read and write `settings.json` with an atomic write (temp file, then `os.replace`). A missing or broken file returns `None`. A failed save raises `SettingsError`, which the tab turns into a warning while the search still runs.
    - `parse_steam_id(text) -> int` is the one Steam ID check: strips spaces; digits only; a 17-digit value at or above `76561197960265728` is converted to the 32-bit account ID by subtracting that base; a result outside 1 to 4294967295 is rejected. Raises `SteamIdError` with the message "Steam ID must be digits: your Steam friend code or 17-digit Steam ID".
    - `load_api_key(name)` reads a `.env` next to the `.exe` when frozen, or `src/.env` when run from source, at call time; returns `None` when absent. It never logs the value.

- [x] **Step 4: Settings — tests** (FR2.1–FR2.4)
  - `tests/u1/test_settings.py`: save then load round-trip; missing file returns `None`; corrupt JSON returns `None`; `parse_steam_id` accepts a short friend code; converts a Steam64 ID; rejects letters, empty input, and an out-of-range number; save failure raises `SettingsError`. Run `python -m pytest tests/u1/test_settings.py -q`.

- [x] **Step 5: ApiClient — implement** (FR7.1, FR7.4, NFR3, NFR4)
  - `src/sabre_tracker/http.py`: one shared `requests.Session` with a `SabreTracker` User-Agent. `get_json(url, params=None, headers=None, timeout=15)`:
    - On HTTP 429, wait `Retry-After` seconds (default 2, capped at 10), and retry at most 3 times. Then raise `ServiceDelayed`.
    - Connection errors and timeouts raise `ServiceUnavailable`. Other non-2xx raise `ServiceError(status)`. All three subclass `ApiError`, which carries a short user-facing message.
    - Keys go only in headers, never in URLs or log text.
  - Thread rule (in the docstring): called only from worker threads. The session is shared for these read-only GETs.
  - The sleep function is injectable so tests do not wait.

- [x] **Step 6: ApiClient — tests** (FR7.1, FR7.4)
  - `tests/u1/test_http.py`, with `requests` mocked through a fake session or `monkeypatch`, and no network: a 200 returns JSON; a 429 then 200 retries once and honours Retry-After; four 429s raise `ServiceDelayed`; a timeout raises `ServiceUnavailable`; a 500 raises `ServiceError`; the timeout argument is passed through. Run `python -m pytest tests/u1/test_http.py -q`.

- [x] **Step 7: MatchCache — implement** (FR8.1, FR8.2)
  - `src/sabre_tracker/cache.py`: `MatchCache(game)` stores files under `<app data>/<game>/matches/<match_id>.json`. `get(match_id)` returns parsed JSON or `None`, and treats an unreadable or broken file as missing. `put(match_id, data)` writes atomically.

- [x] **Step 8: MatchCache — tests** (FR8.1, FR8.2)
  - `tests/u1/test_cache.py`: put then get; a different game's folder does not see the entry; a broken file returns `None` and is overwritten on the next put; no temp files are left behind. Run `python -m pytest tests/u1/test_cache.py -q`.

- [x] **Step 9: DeadlockData — implement** (FR4.1, FR4.2 win rate, FR4.3 card fields, FR4.4, FR3.1)
  - `src/sabre_tracker/games/deadlock.py`:
    - `fetch_match_history(account_id, count)` calls `GET https://api.deadlock-api.com/v1/players/{account_id}/match-history` and keeps the newest `count` (1–20, validated).
    - `fetch_heroes()` calls `/v1/assets/heroes` once per run (memory-cached under a lock) and returns `{hero_id: DeadlockHero(name, icon_url)}`.
    - `to_frame(history, heroes)` returns a pandas DataFrame with one row per match and the columns named in `components.md` (DeadlockMatch): `match_id, account_id, hero_id, hero, kills, deaths, assists, net_worth, won, mode, duration_s, start_time`. An unknown hero becomes `Hero <id>` with no icon. `items` and `items_loaded` are left for U2.
    - `summary(frame)` returns games, wins, losses and win rate. An empty frame gives zeros, not an error.
    - The exact response field names (for example `player_kills`, `match_result`, `match_duration_s`) are taken from one real response saved as a fixture in Step 10, and mapped in one place.
    - An empty history raises `NoGamesFound`.

- [x] **Step 10: DeadlockData — tests** (FR4.1, FR4.4, FR10.1)
  - Save trimmed real responses as `tests/fixtures/deadlock_match_history.json` and `tests/fixtures/deadlock_heroes.json`. Fetch them once by hand from the public API for a public account, with no key and no personal data beyond the public account ID.
  - `tests/u1/test_deadlock.py`: the frame has one row per match and the expected columns; K/D/A values match the fixture; `count` trims to the newest N; count 0 or 21 is rejected; an unknown hero falls back to `Hero <id>`; a win/loss summary is right; an empty frame gives a zero summary; an empty history raises `NoGamesFound`; an `ApiError` passes through. Fetch functions get a fake `get_json`. Run `python -m pytest tests/u1/test_deadlock.py -q`.

- [x] **Step 11: Formatting helpers — implement and test** (FR4.3)
  - `src/sabre_tracker/ui/format.py`: `compact(n)`, `format_duration(seconds)`, `time_ago(timestamp, now)`, `kda_ratio(k, d, a)`. These are pure functions, moved in spirit from `TrackerUI.py` but not removed from it.
  - `tests/u1/test_format.py`: thousands and millions; seconds to `mm:ss`; minutes, hours and days ago; KDA with zero deaths. Run `python -m pytest tests/u1/test_format.py -q`.

- [x] **Step 12: Theme and App — implement** (FR1.1, FR1.2, FR1.3, FR1.4, NFR7)
  - `src/sabre_tracker/ui/theme.py`: colour and font constants (dark theme, text contrast at least 4.5:1), `apply(root)` for ttk styles, `style_axes(ax)` for matplotlib, a `ToolTip` class, `load_image(url, size)` (download through `http.get_bytes` on a worker thread, Pillow resize, memory cache) and `placeholder_image(size)`. Nothing runs at import time.
  - `src/sabre_tracker/app.py`: `main()` builds the root window, applies the theme, creates the game notebook and adds the Deadlock tab. Each tab gets its own frame. Later units insert League first and Dota 2 after Deadlock.

- [x] **Step 13: DeadlockTab — implement** (FR2.1, FR2.2, FR3.1, FR4.2, FR4.3, FR4.4, FR7.5)
  - `src/sabre_tracker/ui/tabs/deadlock_tab.py`, `DeadlockTab(parent)`:
    - Search bar: Steam ID entry pre-filled from `load_steam_id()`, games spinbox 1–20 (default 10), Search button.
    - On search: `parse_steam_id`; show its error on the tab if invalid. Save when the ID changed; a save failure shows a warning and the search goes on. Disable the button and show "Loading…". Run fetch and frame-building on a daemon thread and hand the result back with `root.after`.
    - Results: one win-rate tile with a W/L bar showing "W" and "L" labels, not colour alone; a scrollable list of match cards (hero icon or placeholder, hero name, Win/Loss label, K/D/A, duration, time ago); a K/D/A trend chart (kills, deaths, assists over games, one axis, legend, hover tooltip).
    - Errors (`ApiError`, `NoGamesFound`) show a message on this tab only and re-enable the button.
  - Not unit tested (team posture: the tkinter window is not unit tested). It is checked by the manual run in Step 15.

- [x] **Step 14: GitHub checks** (FR10.2)
  - `.github/workflows/checks.yml`: on push and pull_request; ubuntu-latest, Python 3.13; `pip install -r requirements-dev.txt`; `black --check src/sabre_tracker tests`; `ruff check src/sabre_tracker tests`; `python -m pytest tests -q`. Any failure fails the run. Old files (`src/TrackerUI.py`, `src/LeagueTracker.py`, `src/ValorantTracker.py`) are excluded from Black and Ruff until U3 retires them.
  - `requirements.txt` stays as it is. CI installs `tk`-free dependencies only (no display is needed, because tests never import tkinter).

- [ ] **Step 15: Run everything and the skeleton check**
  - Run `black --check src/sabre_tracker tests`, `ruff check src/sabre_tracker tests` and `python -m pytest tests/u1 -q` locally.
  - Manual end-to-end check: `python -m sabre_tracker` from `src/`, search a public Deadlock Steam ID, and see the tile, cards and chart.

## Traceability

| Step | Requirements |
|---|---|
| 1–2 | FR1.4, FR10.1, FR10.2 |
| 3–4 | FR2.1, FR2.2, FR2.3, FR2.4, FR9.4 (key lookup only) |
| 5–6 | FR7.1, FR7.4 |
| 7–8 | FR8.1, FR8.2 |
| 9–10 | FR3.1, FR4.1, FR4.2, FR4.3, FR4.4, FR10.1 |
| 11 | FR4.3 |
| 12 | FR1.1, FR1.2, FR1.3, FR1.4 |
| 13 | FR2.1, FR2.2, FR3.1, FR4.2, FR4.3, FR4.4, FR7.5 |
| 14 | FR10.2 |

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "team",
  "ordering": "implement each testable layer (a game data module, then the shared formatting helpers it uses), then write and run that layer's tests before starting the next layer.",
  "scope": "bugfix",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "We write tests straight after the code they cover (Q4).\n\n- **Methodology**: test-after\n- **Methodology evidence**: the developer chose \"write a piece of code, then\n  its tests straight away\" (Q4 A). The project has no tests today, so there\n  was no earlier habit to keep or change.\n- **Ordering**: implement each testable layer (a game data module, then the\n  shared formatting helpers it uses), then write and run that layer's tests\n  before starting the next layer.\n- Test tool: **pytest**. The developer had no preference and asked for the\n  simplest option (Q6 C); pytest needs the least code per test and is the most\n  common choice for Python.\n- Tests run on GitHub on every push and on every pull request, and must pass\n  before a pull request lands on `main` (Q1, Q5).\n- No minimum coverage percentage (Q5 A). Every new data module still gets\n  tests for its happy path and at least two error or edge cases.\n- Tests use no network and no display: every call to a game service uses a\n  saved sample response, and tests never open the tkinter window (feasibility\n  constraint C8).\n- Test targets are the data modules (`LeagueTracker.py` and the new Deadlock\n  and Dota 2 modules) and pure formatting helpers. The tkinter window itself is\n  not unit tested.\n- Existing League behaviour must keep working after each change."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Include a targeted regression for the bug or vulnerability.",
      "Keep the existing test suite green."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:64c2f4ccad36c09b1a321088a08b9c6e0f3e0a5101577ac11af365f79cab6c07",
  "contract_sha256": "sha256:d17be462b275114abe87934665658052ae9a848ae156efb53498c892734f69e4"
}
```
