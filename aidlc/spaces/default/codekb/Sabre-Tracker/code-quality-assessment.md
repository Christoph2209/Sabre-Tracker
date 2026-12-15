# Code Quality Assessment: Sabre Tracker

## Summary

| Area | Status |
|---|---|
| Automated tests | None (no test files, no framework, no coverage config) |
| CI/CD | None (no `.github/workflows/`, no other pipeline) |
| Linting / formatting | None configured |
| Type hints | None |
| Documentation | Short README blurb with no setup or run steps; docstrings on most helpers, some stale module docstrings |
| Secrets hygiene | `.env` ignored by git, but bundled into the executable by two spec files |

## Quick Ratings

| Dimension | Rating | Notes |
|---|---|---|
| Naming clarity | good | descriptive snake_case; a few Riot-style camelCase params; `make_it_pretty` and `game_queue = player['role']` are unclear/mislabelled |
| Function size | fair | `process_match_json` (~160 lines), `create_trend_chart` (~85), `create_match_card` (~65), `fetch_data` (~50) exceed 30 lines |
| Error handling | fair | good in `_riot_get` (429 retry, timeouts) and cache I/O; inconsistent return-`None` vs raise; broad `except Exception` in `fetch_thread`/`preload_data`; `print` instead of logging; Valorant module has none |
| Test presence | poor | zero tests |
| Duplication | fair | `get_puuid` duplicated between League and Valorant modules; three trend-chart wrappers share one builder (good) |
| Dead code | fair | unused team-objective variables in `process_match_json`; `get_images` unused; `ValorantTracker` unwired; unused `pandas` import in Valorant; unused `pygsheets` dependency |

## Testability

- `src/TrackerUI.py` creates `tk.Tk()` and calls `root.mainloop()` at module level, so importing it in a test opens a window and blocks; a headless GitHub runner would also have no display. Nothing in it can be unit tested as is.
- `src/LeagueTracker.py` is importable without side effects other than `load_dotenv()` and creating a `requests.Session`. Pure or easily stubbed functions: `process_match_json` (needs a match JSON fixture), `json_extract`, `_match_cache_path`, `get_item_icons` (with a stubbed item list), `get_match_data_from_id` (with `MATCH_CACHE_DIR` pointed at a temp folder and `session` stubbed), `_riot_get` (stub `session.get` for 429 behaviour).
- Formatting helpers `compact`, `format_duration`, `time_ago` are pure but trapped in the UI module.

## Technical Debt

1. **UI built at import, all state global** (`src/TrackerUI.py` lines 709-856): blocks tests and blocks a second game view.
2. **Generic UI helpers tied to League data**: `build_summary` and `create_match_card` read League-only columns (`minions`, `total_damage_dealt`, `champion_id`, `item0..item6`, `role`, `queue_id`); `common_item_graph` and `get_item_name` use the League item list; header subtitle hard-coded "League of Legends" (line 754); `fetch_data` hard-wires the Riot ID form.
3. **God file**: `TrackerUI.py` (857 lines) mixes theme, image cache, charts, tiles, cards, fetch orchestration and layout.
4. **Spec files bundle `.env`** (`SabreTracker3.spec` line 8, `src/SabreTracker3.spec` line 8): the Riot key ships inside the exe. Root spec also names a missing `src\icon.ico` and a root-relative `icon.png`.
5. **Three overlapping spec files** with different entry paths and outputs; no documented build command.
6. **`get_puuid(summonerId=...)` on the regional host** (`LeagueTracker.py` line 65, `ValorantTracker.py` line 32): summoner-v4 needs a platform host; unreachable code path in practice.
7. **Region hard-coded** to `americas`.
8. **Fragile match parsing**: `process_match_json` uses direct key access for perks and many fields; a mode without them (for example Arena) raises `KeyError` and fails the whole search instead of skipping one match.
9. **Champion-name lookup is fatal on network error** (`make_it_pretty` `raise_for_status`), unlike item data which degrades.
10. **Cache key collision risk for new games**: match cache files are named by sanitised match id only, in one shared folder.
11. **Valorant prototype defects** (paused, documented only): API key in URL query string, no timeouts, no error handling, `TypeError` when the key is missing.
12. **Dependency manifest drift**: unused `pygsheets`, redundant `dotenv`, PyInstaller undeclared, no Python version pin.
13. **Unbounded in-memory caches** (`player_cache`, `image_cache`, `pil_image_cache`) and a missing-key case that is reported as "Player not found".
14. **Stale docstrings** in `LeagueTracker.py` and `ValorantTracker.py` module headers.

No TODO/FIXME/HACK comments and no linter suppressions were found.

## Implications for the Current Intent

- The GitHub CI goal needs a test framework, a `requirements` install that works on a runner, and test targets that import without a display; the League data functions are ready candidates, the UI is not.
- Deadlock and Dota 2 tabs need the UI split into reusable building blocks and per-game views, and their data modules should follow the `LeagueTracker` pattern (header auth or no auth, retry, per-game disk cache folder, one-row-per-match DataFrame).
