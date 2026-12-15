# Developer Code Scan: Sabre-Tracker

Repo root: `./` (unrecorded project-root repo). Breadth: full scan (NO_STORE). Snapshot head commit: `f59c1991c98100e5c175b4bf124a8e685cb67426`. The working tree carries uncommitted changes (`src/LeagueTracker.py`, `src/TrackerUI.py`, `requirements.txt`, `.gitignore`, `.gitattributes` modified; former build output, `.idea/` and `__pycache__` removed from git tracking); this scan documents the files as they are on disk now.

## Developer Code Scan Results

### Scan Coverage
- **Analyzed deeply**:
  - `./` (whole repo, within the snapshot paths `["./"]`)
  - `src/LeagueTracker.py`
  - `src/TrackerUI.py`
  - `src/ValorantTracker.py`
  - `src/SabreTracker3.spec`
  - `src/TrackerUI.spec`
  - `SabreTracker3.spec`
  - `requirements.txt`
  - `README.md`
  - `.gitignore` (project part, above the AI-DLC marked block)
  - `.gitattributes` (project part, below the AI-DLC marked block)
- **Skimmed only**:
  - `src/icon.png`, `src/favicon.ico` (binary assets; noted by name and use, not opened)
- **Left out**:
  - `src/.env` (secrets file; not opened. The code reads the key name `riot_api_key` from it via `python-dotenv`)
  - `src/JSONs/` (ignored by `.gitignore` as local data)
  - `src/build/`, `build/` (PyInstaller build output, ignored)
  - `src/dist/`, `dist/` (PyInstaller output, ignored)
  - `src/__pycache__/`, `__pycache__/` (Python caches, ignored)
  - `.venv/` (virtual environment, ignored)
  - `.idea/` (IDE settings, ignored)
  - `.git/`
  - AI-DLC's own install, not project code: `.claude/`, `aidlc/`, `.mcp.json`, `aidlc.settings.json`, `aidlc.settings.local.json`, the AI-DLC marked blocks of `.gitignore` and `.gitattributes`

### Packages Found
- `src` (flat script folder, no package `__init__.py`) — desktop application — Python — Sabre Tracker: a tkinter GUI (`TrackerUI.py`) over a League of Legends data module (`LeagueTracker.py`), plus an unwired Valorant prototype (`ValorantTracker.py`)

### Build System
- **Type**: none for the library itself (plain scripts run with `python src/TrackerUI.py`); PyInstaller spec files package a Windows executable
- **Config Files**: `requirements.txt`; `SabreTracker3.spec` (root, entry `src\\TrackerUI.py`, windowed, icon `src\\icon.ico`); `src/SabreTracker3.spec` (entry `TrackerUI.py`, windowed, icon `favicon.ico`); `src/TrackerUI.spec` (older console build named `TrackerUI`, no data files)
- **Build Dependencies**: `TrackerUI.py` -> `LeagueTracker.py` (direct import of `get_player_stats`, `get_puuid`, `get_item_icons`, `get_item_data`, `session`, and a lazy import of `make_it_pretty`). `ValorantTracker.py` is imported by nothing.

### APIs Discovered
- Outbound HTTP, Riot Games API (`americas.api.riotgames.com`) — `src/LeagueTracker.py` — 4 endpoints: `riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}`, `lol/summoner/v4/summoners/{summonerId}`, `lol/match/v5/matches/by-puuid/{puuid}/ids?start&count`, `lol/match/v5/matches/{matchId}`; key sent as `X-Riot-Token` header; 429 retried up to 3 times honouring `Retry-After` (`_riot_get`, lines 39-53)
- Outbound HTTP, Riot Games API — `src/ValorantTracker.py` — 4 endpoints: `riot/account/v1/accounts/by-puuid/{puuid}`, `riot/account/v1/accounts/by-riot-id/...`, `lol/summoner/v4/summoners/...`, `val/match/v5/matches/by-puuid/{puuid}/ids`; key sent as `api_key` query parameter
- Outbound HTTP, CommunityDragon static data — `src/LeagueTracker.py` lines 20-21, 363; `src/TrackerUI.py` line 39, 198 — `champion-summary.json`, `items.json`, item icon paths, `v1/champion-icons/{id}.png`
- Internal Python function surface — `src/LeagueTracker.py` — 13 functions (public: `get_puuid`, `get_match_history`, `get_match_data_from_id`, `process_match_json`, `make_it_pretty`, `get_item_data`, `get_item_icons`, `get_images`, `get_player_stats`, `json_extract`; private: `_riot_get`, `_match_cache_path`, `_get_item_icon_urls`)
- No inbound API (no server, no CLI arguments)
- Data Dragon (`ddragon.leagueoflegends.com`) is NOT used anywhere in the code

### Frameworks & Libraries
- tkinter / ttk — stdlib — GUI window, notebook, widgets
- matplotlib — `~=3.10.7` — trend and bar charts embedded via `FigureCanvasTkAgg`
- pandas — `~=2.3.3` — one-row-per-match DataFrame built from match JSON
- requests — `~=2.32.5` — HTTP (shared `requests.Session`)
- Pillow — `~=12.0.0` — image download, resize, `ImageTk`
- python-dotenv — `~=1.1.1` — loads `riot_api_key` from `.env`
- dotenv — `~=0.9.9` — listed but redundant (a shim package; code imports `from dotenv import load_dotenv`, which `python-dotenv` provides)
- pygsheets — `~=2.0.6` — listed but imported nowhere
- PyInstaller — unpinned, not in `requirements.txt` — packaging via `.spec` files

### Test Coverage
- **Test Directories**: none
- **Test Frameworks**: none (no pytest/unittest files, no `tests/` folder)
- **Coverage Config**: absent

### Code Quality Indicators
- **Linting**: none configured (no `pyproject.toml`, `setup.cfg`, `.flake8`, `ruff.toml`)
- **CI/CD**: none (no `.github/workflows/` or other pipeline files)
- **Documentation**: `README.md` is a short product blurb (no setup, run, or build steps); module docstrings partly stale (`LeagueTracker.py` docstring); most helpers in `LeagueTracker.py` and `TrackerUI.py` have docstrings or short comments

### Technical Debt Signals
- `src/TrackerUI.py` builds the whole Tk window at module import time (lines 709-856, ends in `root.mainloop()`), so it cannot be imported by a test or by another tab module without opening a window; all widgets are module globals (`summary_frame`, `results_frame`, `chart_tabs`, `fetch_btn`, ...)
- `src/TrackerUI.py` mixes generic UI helpers (theme constants, `stat_tile`, `win_loss_bar`, `create_trend_chart`, `ToolTip`, image cache) with League-specific code (`ROLE_NAMES`, `QUEUE_NAMES`, `IGNORED_ITEMS`, `CDRAGON`, `champion_icon_url`, `get_item_name`, `build_summary` reading `minions`/`total_damage_dealt`/`champion`, `create_match_card` reading `item0..item6`); the header subtitle is hard-coded "League of Legends" (line 754); there is no per-game tab container, the only `ttk.Notebook` holds chart sub-tabs
- God file: `src/TrackerUI.py` is 857 lines with multiple responsibilities (theme, images, charts, tiles, cards, fetch orchestration, layout)
- Two of the three PyInstaller specs, `SabreTracker3.spec` and `src/SabreTracker3.spec`, bundle `('.env', '.')` into the executable, embedding the Riot API key in the distributed binary
- Root `SabreTracker3.spec` references `src\\icon.ico`, which does not exist (only `src/favicon.ico` and `src/icon.png`); its `('icon.png', 'src')` data entry is relative to the root where no `icon.png` exists
- `src/ValorantTracker.py` sends the API key as a URL query parameter (lines 17, 32, 34, 54), uses bare `requests.get` with no timeout and no error handling in `get_name_from_puuid`/`get_match_history`; `get_match_history` concatenates `api_key` and raises `TypeError` when it is `None`
- `get_puuid(summonerId=...)` in both modules calls `lol/summoner/v4` on the regional host `americas.api.riotgames.com`; that endpoint is platform-routed (for example `na1`), so this branch would fail. The UI only uses the Riot ID branch
- Region is hard-coded to `americas` throughout
- `process_match_json` (`src/LeagueTracker.py` lines 135-294): `game_queue = player['role']` stored as `queue` is mislabelled; team objectives (`baron`, `dragon`, `grubs`, `rift_harold`, `tower`, `inhibitor`) are computed and never used (dead code); direct `[...]` key access raises `KeyError` for modes missing perks/fields (for example Arena), which aborts the whole lookup
- `make_it_pretty` raises on a CommunityDragon network failure (`raise_for_status`) inside `get_player_stats`, failing the whole lookup, while `get_item_data` degrades to `[]`
- Broad `except Exception` in `fetch_thread` (`src/TrackerUI.py` line 643) and `preload_data` (line 236); errors surface as message boxes or `print`, no logging
- `requirements.txt`: unused `pygsheets`, redundant `dotenv`; PyInstaller not listed; no Python version pin
- `player_cache` and image caches in `TrackerUI.py` are unbounded in-memory dicts; `pil_image_cache` is written from several threads without a lock (benign under the GIL for dict assignment)
- Stale module docstrings (`LeagueTracker.py` "Average Champs, Average Roles"; `ValorantTracker.py` "Average CS")
- No TODO/FIXME/HACK comments, no linter suppressions found

## Handoff Summary
- **Intent-relevant finding**: the app has a single League view wired directly into module-level globals of `src/TrackerUI.py` (window built at import, lines 709-856; one search bar, one `summary_frame`, one `results_frame`, one chart `ttk.Notebook` at lines 835-847). Adding Deadlock and Dota 2 tabs means introducing a top-level per-game tab container and lifting the reusable pieces (theme constants lines 25-37, `stat_tile` 451, `win_loss_bar` 460, `create_trend_chart` 277, `make_annotation` 269, `style_axes` 250, `embed` 260, image helpers 135-200, `ToolTip` 110) away from the League-specific `build_summary` (480), `create_match_card` (512), `common_item_graph` (377) and the CommunityDragon item/champion lookups. `src/LeagueTracker.py` gives the pattern a new game module should follow: a shared `requests.Session`, a `_riot_get`-style retrying GET, an on-disk match cache under `%LOCALAPPDATA%/SabreTracker/matches` (`MATCH_CACHE_DIR`, line 32), a per-match `process_match_json` producing a one-row DataFrame, and a `get_player_stats(id, match_count)` entry returning a DataFrame with a `win` column. Testability for the GitHub CI goal: no tests, no CI, no lint config exist, and `TrackerUI.py` cannot be imported headless, so the pure data/processing functions are the natural first test targets.
- **Risks / follow-up**: (1) The PyInstaller specs bundle `.env` (the Riot API key) into the exe; any new key for Deadlock/Dota (OpenDota needs none by default) must not repeat that. (2) The match cache directory `%LOCALAPPDATA%/SabreTracker/matches` keys files by sanitised match id only; Deadlock or Dota match ids could collide with League ids unless new games use their own subfolder. (3) `src/ValorantTracker.py` is paused and stays untouched; it is unwired and has its own defects (key in URL, no timeouts). (4) `requirements.txt` is the only dependency manifest; CI will install it, so the unused `pygsheets` and shim `dotenv` add install time and risk. (5) The working tree is ahead of commit `f59c199` with uncommitted rewrites of both main modules; the scan reflects the on-disk version.
