# Code Structure: Sabre Tracker

## Repository Layout (project files only)

```
./
├── README.md                 product blurb
├── requirements.txt          pip dependency manifest
├── SabreTracker3.spec        PyInstaller spec (run from repo root)
├── .gitignore                ignores .env, src/JSONs, build/, dist/, caches, venvs, IDE
├── .gitattributes            text=auto line endings
└── src/
    ├── TrackerUI.py          entry point + entire GUI (857 lines)
    ├── LeagueTracker.py      League data layer (430 lines)
    ├── ValorantTracker.py    Valorant prototype, unwired (66 lines)
    ├── SabreTracker3.spec    PyInstaller spec (run from src/)
    ├── TrackerUI.spec        older console PyInstaller spec
    ├── icon.png              window/header icon
    ├── favicon.ico           executable icon
    └── .env                  local secret (riot_api_key); ignored, not read by this scan
```

Ignored and not documented: `src/JSONs/` (local data), `build/`, `dist/`, `src/build/`, `src/dist/`, `__pycache__/`, `.venv/`, `.idea/`.

There is no Python package: `src/` holds flat modules without `__init__.py`, and `TrackerUI.py` imports `LeagueTracker` by bare name, so the app must be run with `src/` as the script directory (`python src/TrackerUI.py`).

## File Classification

| File | Category | Role |
|---|---|---|
| `src/TrackerUI.py` | Controller/Handler + Static/Asset (UI) + Utility | Window layout, event handlers, chart and tile builders, image cache, formatting helpers |
| `src/LeagueTracker.py` | Service/UseCase + Repository/DAO | Riot and CommunityDragon client, disk match cache, match-to-DataFrame mapping |
| `src/ValorantTracker.py` | Service/UseCase (prototype) | Valorant puuid and match-id lookup, console `__main__` |
| `requirements.txt` | Configuration | Dependencies |
| `SabreTracker3.spec`, `src/SabreTracker3.spec`, `src/TrackerUI.spec` | Configuration (build) | PyInstaller packaging |
| `src/icon.png`, `src/favicon.ico` | Static/Asset | Icons |
| (none) | Test | No tests exist |

## Module Internals

### `src/LeagueTracker.py`

Sections in order: imports and `load_dotenv()`; module state (`api_key`, CommunityDragon URLs `character`/`items`, caches `_item_data_cache`, `_item_icon_cache`, `_character_data_cache`, `_cache_lock`, shared `session`, `MATCH_CACHE_DIR`, `MAX_RETRIES`); HTTP helper `_riot_get`; account lookup `get_puuid`; match listing `get_match_history`; cached match fetch `_match_cache_path` + `get_match_data_from_id`; mapping `process_match_json`; name enrichment `make_it_pretty`; item data `get_item_data`, `_get_item_icon_urls`, `get_item_icons`, `get_images`; orchestration `get_player_stats`; generic `json_extract`.

### `src/TrackerUI.py`

Sections (marked by `# ---` comment banners):
1. Imports, `load_dotenv()`, `api_key` (lines 1-20)
2. **Theme** constants and League lookup tables `ROLE_NAMES`, `QUEUE_NAMES`, `IGNORED_ITEMS`, `CDRAGON`, icon sizes (22-49)
3. **Caches** `image_cache`, `pil_image_cache`, `player_cache`; asset helpers `resource_path`, `find_asset` (51-75)
4. **Small formatting helpers** `compact`, `format_duration`, `time_ago` (78-104)
5. **Tooltip** class `ToolTip` (107-129)
6. **Images** `download_image`, `prefetch_images`, `load_image_from_url`, `placeholder_image`, `champion_icon_url` (132-200)
7. **Item names** `get_item_name`, `preload_data` (203-239)
8. **Charts** `clear`, `style_axes`, `embed`, `make_annotation`, `create_trend_chart`, `create_kd_graph`, `create_damage_graph`, `create_creep_graph`, `common_item_graph`, `show_chart_message` (242-445)
9. **Summary tiles** `stat_tile`, `win_loss_bar`, `build_summary` (448-506)
10. **Match cards** `create_match_card`, `show_empty_state` (509-583)
11. **Fetch** `set_loading`, `fetch_data` (inner `fetch_thread`), `display_results` (586-671)
12. **Widgets** `PlaceholderEntry` (674-703)
13. **UI Setup** at module level: root window, ttk styles, header with search bar, title row, `summary_frame`, scrollable `results_frame`, chart `notebook` with `kd_tab`, `damage_tab`, `cs_tab`, `item_tab`, startup preload and `root.mainloop()` (706-856)

### `src/ValorantTracker.py`

`load_dotenv()`, `api_key`; `get_name_from_puuid`, `get_puuid`, `get_match_history`; `if __name__ == '__main__'` console prompt.

## Code Patterns

- **Module-level singletons**: shared `requests.Session`, global caches guarded by one `threading.Lock` (`_cache_lock`) in `LeagueTracker.py`; unguarded dict caches in `TrackerUI.py`.
- **Background thread + `root.after`**: all network work runs off the Tk main thread; results and errors are posted back with `root.after(0, ...)`.
- **Atomic file write**: cache writes go to `{path}.tmp` then `os.replace`.
- **DataFrame-per-match then concat**: `process_match_json` returns a one-row DataFrame; `get_player_stats` concatenates.
- **Builder functions take `(df, parent)`**: every chart builder clears its parent frame and embeds a new matplotlib `Figure`.
- **Naming**: snake_case functions and variables, UPPER_SNAKE theme constants, a few camelCase parameters inherited from Riot field names (`gameName`, `tagLine`, `matchId`, `summonerId`).
- **Error handling style**: data functions either return `None`/`[]` and `print` (account lookup, item data) or raise `RuntimeError` with the Riot status (match history, match fetch); the UI catches everything in `fetch_thread` and shows a message box.
