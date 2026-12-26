# Code Summary: u2-deadlock-complete

The full Deadlock tab, built on the U1 skeleton from the approved plan (`code-generation-plan.md`). Steps 1–10 are done. In Step 11, the automated checks are done but the manual window check is still to do (see Not run below).

## Files

Created:
- `tests/u2/__init__.py`, `tests/u2/conftest.py`: a fake `get_json` that answers by URL and counts calls (thread safe), an autouse fixture that resets the in-memory hero and item caches, and data fixtures
- `tests/u2/test_cache_player_games.py` (13 tests), `tests/u2/test_deadlock_items.py` (12), `tests/u2/test_deadlock_stats.py` (9), `tests/u2/test_deadlock_loading.py` (14)
- `tests/fixtures/deadlock_match_metadata.json`: one real match's metadata, trimmed to the match ID, mode and two players' account, hero, team and item purchases. It holds public account IDs only.
- `tests/fixtures/deadlock_items.json`: 18 real item assets (13 shop items, 4 abilities, 1 upgrade that isn't sold in the shop)

Changed:
- `src/sabre_tracker/cache.py`: the saved player game list. `save_player_games` and `load_player_games` use `<app data>/<game>/players/<id>.json`, which holds `match_ids`, `matches` and `saved_at` and is written atomically. A missing, broken or wrong-shape file returns `None`, and an unsafe player ID is refused.
- `src/sabre_tracker/games/deadlock.py`:
  - Items: `DeadlockItem`, `parse_items`, `fetch_items`, `item_for`, `shop_item_ids`, `fetch_match_items` and `load_items` (6 workers).
  - Stats and filtering: `MODE_NAMES`, `mode_name`, a larger `summary`, `hero_stats`, `item_counts`, `modes` and `filter_modes`.
  - Loading and errors: `LoadResult`, `load_games` and `describe_error`.
  - `to_frame` adds `items` and `items_loaded`.
  - The metadata and item field names are mapped once, in the `ITEM_*` and `META_*` constants.
- `src/sabre_tracker/ui/tabs/deadlock_tab.py`:
  - Four tiles: win rate with the W/L bar, average KDA, average souls and most played hero.
  - Each card shows mode, souls, and item icons with tooltips, or "No item data".
  - A mode filter that recalculates without new calls.
  - A chart notebook with K/D/A, souls, most-bought items ("items from N of M games") and heroes.
  - Error messages with a next step for each, and a banner when saved games are shown.
- `tests/u1/test_deadlock.py`: three assertions changed to follow the plan (see Deviations)

## Key decisions

- **Purchase order:** purchases are sorted by `game_time_s`, and each item ID is kept once in first-bought order. The real reply is not always in time order, and ability upgrades repeat IDs.
- **Which items count:** only shop items (`type == "upgrade"`, `shopable` true). IDs missing from the asset list are kept, so they show as `Item <id>` with a placeholder icon if the assets fail to load (`decisions.md`).
- **Most-bought counts:** each item counts at most once per game, and only games with item data are counted.
- **Metadata cache:** a game is fetched once and then read from disk. A bad reply is not saved. A failed cache write is logged and doesn't stop the load.
- **Saved games:** they are shown only when the service is down or delayed (`ServiceUnavailable`, `ServiceDelayed`). While they are shown, item data comes from disk only, so the search doesn't wait on network timeouts.
- **Average KDA:** the per-game average of (K + A) / max(D, 1).
- **Most played hero:** chosen by games, then wins, then name.
- **Mode names:** taken from the `ActiveMatchMode` list in the API's `openapi.json`, matched to numbers by list position: 1 Unranked, 2 Private Lobby, 3 Bot Match, 4 Ranked, 5 Server Test, 6 Tutorial, 7 Hero Labs, 8 New Player Placement. Other numbers show as `Mode <n>`. Matching by position is an inference, and it agrees with the sample data, where mode 4 is a ranked game.
- **Icons:** hero and item icons download on a 6-worker pool off the Tk thread, and the results come back with `after`.

## Tests

- The recorded check exits 0. pytest: 117 passed (69 from U1, 48 from U2). Black: 27 files unchanged. Ruff: clean. The headless import of `sabre_tracker.app` works.
- Every new data component has its happy path plus at least two error or edge cases. No test uses the network or the window.

## Not run

- **Manual window check (plan Step 11):** not run, because the window can't be opened in this session. To do it, run `".venv/Scripts/python.exe" -m sabre_tracker` from `src/`, search a public Steam ID with 20 games, and check the four tiles, item icons on the cards, the four chart tabs, the mode filter, and that tiles and cards appear within 15 seconds (NFR2).
- **NFR2 timing:** measured for the data layer only. A live 20-game load with no cache took about 2.3 s, with items for 20 of 20 games. Icon downloads and drawing were not timed.

## Deviations from the plan

- Three assertions in `tests/u1/test_deadlock.py` were updated because `mode` now holds the mode name (`"Ranked"` instead of `4`) and `summary` returns more keys. Each test still checks what it checked before.
- Small extra function parameters for testing: `load_items(..., get_json)`, `save_player_games(..., now=None)` and `load_games(..., cache=None)`. These add no data fields.
- Note: each cached metadata reply is saved as-is, at about 1.1 MB per game (about 22 MB for 20 games). Trimming the cache is a possible later improvement.
