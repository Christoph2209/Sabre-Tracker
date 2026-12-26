## Developer Code Scan Results

Repository: Sabre-Tracker, commit `609a43fe546b2a84a2ef8c9b4375569ceaad5425`, scanned 2026-12-26. The code was read only; no test, build or program was run. Paths below are relative to the repo root; `pkg/` stands for `src/sabre_tracker/`.

### Scan Coverage
- **Analyzed deeply**:
  - `src/sabre_tracker/` (every module)
  - `src/SabreTracker3.spec`
  - `src/ValorantTracker.py`
  - `tests/conftest.py`, `tests/u2/conftest.py`, `tests/u3/conftest.py`, `tests/u4/conftest.py`
  - `tests/u1/`, `tests/u5/`, `tests/u3/test_settings_keys.py`, `tests/u4/test_dota_loading.py`
  - `.github/workflows/checks.yml`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `README.md`, `.gitignore` (project part)
- **Skimmed only**:
  - `tests/u2/`, `tests/u3/`, `tests/u4/` other test files (test names, not every body)
  - `tests/fixtures/` (sizes, and the shape of the Deadlock hero/item and Dota hero samples)
  - `src/icon.png`, `src/favicon.ico` (presence only)
- **Left out**:
  - `.venv/`, `build/`, `dist/`, `src/build/`, `src/dist/`
  - `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.idea/`
  - `src/.env` and `src/JSONs/` (ignored by git; secrets and local data, not opened)
  - AI-DLC's own files (`.claude/`, `aidlc/`, `aidlc.settings.json`, its blocks in shared files, its servers in `.mcp.json`)

### Packages Found
- `sabre_tracker` — application package — Python — window entry point, HTTP client, settings, disk cache
- `sabre_tracker.games` — data modules — Python — one module per game: web calls, tables, statistics; no window code
- `sabre_tracker.ui` — UI helpers — Python — theme and pure formatting
- `sabre_tracker.ui.tabs` — UI — Python — one tkinter tab per game
- `src/ValorantTracker.py` — standalone script — Python — paused, not part of the app
- `tests` — test package — Python — pytest suites `u1` to `u5` plus JSON fixtures

### Build System
- **Type**: pip requirements for packages; PyInstaller for the one-file Windows `.exe`
- **Config Files**: `pyproject.toml` (metadata and tool settings; no build backend and no dependency list), `requirements.txt`, `requirements-dev.txt`, `src/SabreTracker3.spec`
- **Build Dependencies**: `app` → `ui.tabs.*` → `games.*`, `ui.theme`, `ui.format` → `http`, `settings`, `cache`

### APIs Discovered
- REST client — `pkg/games/deadlock.py` — 4 GET endpoints on `api.deadlock-api.com`, no key
- REST client — `pkg/games/dota.py` — 2 GET endpoints on `api.opendota.com`, no key
- REST client — `pkg/games/league.py` — 3 GET endpoints on `americas.api.riotgames.com`, key in a header
- Static assets — CommunityDragon (League), Steam CDN (Dota 2 heroes), the Deadlock assets bucket
- The app serves no API of its own

### Frameworks & Libraries
- tkinter / ttk — Python 3.13 standard library — window and widgets
- pillow — ~=12.0.0 — image decoding, resizing, Tk images
- matplotlib — ~=3.10.7 — charts embedded with `FigureCanvasTkAgg`
- pandas — ~=2.3.3 — one row per match
- requests — ~=2.32.5 — HTTP
- python-dotenv — ~=1.1.1 — used only by `src/ValorantTracker.py`
- pytest, black, ruff, pyinstaller — unpinned — development tools

### Test Coverage
- **Test Directories**: `tests/u1` to `tests/u5` (166 test functions, more cases once parametrized)
- **Test Frameworks**: pytest
- **Coverage Config**: absent
- No test covers `pkg/ui/theme.py`, `pkg/app.py` or the three tab modules

### Code Quality Indicators
- **Linting**: Ruff (E, F, I, B, UP) and Black, line length 100, both in `pyproject.toml`
- **CI/CD**: `.github/workflows/checks.yml` (Black, Ruff, pytest, and an import of `sabre_tracker.app`) on Ubuntu; no deployment pipeline
- **Documentation**: README covers setup, run, keys, build, release and smoke check; every module and most functions have docstrings

### Technical Debt Signals
- Most of the layout, search and chart code is copied across the three tabs (`_build_body` to `_hover_button` is identical in the Deadlock and Dota 2 tabs)
- `player_label` keeps the previous player's name after a failed search (`pkg/ui/tabs/deadlock_tab.py:366`, `dota_tab.py:367`, `league_tab.py:318`)
- Mouse-wheel binding on the match list is probably lost when the pointer crosses the gap beside the scrollbar (`deadlock_tab.py:223`, `dota_tab.py:247`, `league_tab.py:204`); found by reading, not run
- `pkg/http.py:73` maps only `ConnectionError` and `Timeout`; other `requests` errors escape as untyped errors
- `src/ValorantTracker.py` puts the API key in URLs and has no timeout
- A credential file that was deleted in the past is still in git history (see Risks)

## Handoff Summary
- **Intent-relevant finding (name search)**: the only route from the search box to a player is `parse_steam_id` (`pkg/settings.py:108`), which rejects anything that is not digits. It is called on the Tk main thread in `DeadlockTab.search` (`deadlock_tab.py:252`) and `DotaTab.search` (`dota_tab.py:276`). Everything after it takes a 32-bit `account_id`, so a name lookup only has to end in one. No code calls a name-search endpoint today.
- **Intent-relevant finding (look)**: colours and fonts are constants in `pkg/ui/theme.py:28-47`, but tiles, cards, bars, search bar and page layout are drawn by hand in each tab as flat `tk.Frame` rectangles filled with `SURFACE` on `PAGE`. A palette change is one file; a change of shape touches all three tabs. Real dark squares also exist: `placeholder_image` (`theme.py:249`) for missing icons and League's empty item slots (`league_tab.py:596`).
- **Risks / follow-up**:
  - Names are not unique, and an all-digit name looks like an account ID to `parse_steam_id`; both need a decision in requirements.
  - The Steam ID is saved before the lookup succeeds (`deadlock_tab.py:265`, `dota_tab.py:289`), and each tab reads it only when it is built, so the two Steam tabs can show different IDs until a restart.
  - The banner, status line, tiles, card and chart code exists three times; a fix in one tab does not reach the others.
  - `tests/u5/test_build_setup.py` limits the spec: `datas` must stay a literal list, no bundled file name may contain `key`, and every third-party import must be in `requirements.txt`.
  - CI imports the whole app on Linux without a display, so nothing Windows-only and no window or Tk image may be created at import time.
  - Git history on `main` holds a deleted Google service-account JSON file under `src/JSONs/`. The value was not copied anywhere.
