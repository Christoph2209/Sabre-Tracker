# Component Inventory: Sabre Tracker

## TrackerUI

- **Location**: `src/TrackerUI.py`
- **Kind**: desktop UI and application entry point
- **Responsibilities**: builds the tkinter window at import time (header with Riot ID / tag / game-count search, player title row, five summary tiles, scrollable match-card list, chart notebook with K/D, Damage, CS and Items sub-tabs); runs each search on a daemon thread; prefetches and caches icons; draws matplotlib charts with hover tooltips; defines the theme.
- **Depends on**: LeagueTracker (`get_player_stats`, `get_puuid`, `get_item_icons`, `get_item_data`, `session`, `make_it_pretty`); tkinter/ttk; matplotlib (`FigureCanvasTkAgg`); Pillow; requests; python-dotenv; CommunityDragon (icon URLs); `src/icon.png`.
- **Depended on by**: PyInstaller Specs.
- **Generic parts** (reusable for other games): theme constants, `compact`, `format_duration`, `time_ago`, `ToolTip`, image helpers, `clear`, `style_axes`, `embed`, `make_annotation`, `create_trend_chart`, `stat_tile`, `win_loss_bar`, `PlaceholderEntry`, `set_loading`.
- **League-specific parts**: `CDRAGON`, `ROLE_NAMES`, `QUEUE_NAMES`, `IGNORED_ITEMS`, `champion_icon_url`, `get_item_name`, `preload_data`, `create_kd_graph`, `create_damage_graph`, `create_creep_graph`, `common_item_graph`, `build_summary`, `create_match_card`, `fetch_data`, `display_results`, the "League of Legends" subtitle.

## LeagueTracker

- **Location**: `src/LeagueTracker.py`
- **Kind**: data access and processing module
- **Responsibilities**: Riot API access with header auth and 429 retry; puuid lookup; match-id listing; per-match download with disk cache at `%LOCALAPPDATA%/SabreTracker/matches/{matchId}.json`; mapping match JSON to a one-row DataFrame; champion-id to name mapping and item data / icon URLs from CommunityDragon (memory-cached under a lock).
- **Depends on**: requests, pandas, python-dotenv, stdlib (`os`, `json`, `time`, `threading`, `concurrent.futures`, `urllib.parse`); Riot API; CommunityDragon; `src/.env` (`riot_api_key`).
- **Depended on by**: TrackerUI.

## ValorantTracker

- **Location**: `src/ValorantTracker.py`
- **Kind**: prototype script (paused; out of scope for the current intent and left untouched)
- **Responsibilities**: Riot account lookups and Valorant match-id listing, run from a console prompt.
- **Depends on**: requests, pandas (imported, unused), python-dotenv; Riot API.
- **Depended on by**: nothing.

## PyInstaller Specs

- **Location**: `SabreTracker3.spec` (repo root), `src/SabreTracker3.spec`, `src/TrackerUI.spec`
- **Kind**: build configuration
- **Responsibilities**: package TrackerUI as a one-file Windows executable. Both `SabreTracker3.spec` files build a windowed exe named `SabreTracker3` and bundle `icon.png` and `.env`; `src/TrackerUI.spec` builds an older console exe named `TrackerUI` with no data files.
- **Depends on**: PyInstaller (not listed in `requirements.txt`); TrackerUI; `src/icon.png`, `src/favicon.ico` (root spec names a missing `src\icon.ico`); `src/.env`.
- **Depended on by**: nothing (manual build step).

## Dependency Manifest

- **Location**: `requirements.txt`
- **Kind**: configuration
- **Responsibilities**: pip requirements for running the app (see `dependencies.md`).
- **Depended on by**: developers setting up an environment; a future CI job.
