# Code Generation Plan: u2-deadlock-complete

## Summary

- Builds: the full Deadlock tab: KDA, souls and most-played-hero tiles, item details on cards, souls, most-bought items and hero win-rate charts, a mode filter, clear error messages, and saved games shown when the service is down
- Touches: `src/sabre_tracker/games/deadlock.py`, `src/sabre_tracker/cache.py`, `src/sabre_tracker/ui/tabs/deadlock_tab.py`, `tests/u2/` (new), `tests/fixtures/` (two new sample responses)
- Tests: about 32 pytest unit tests across MatchCache saved game lists, Deadlock items, Deadlock stats and filtering, and error mapping, all with saved sample responses and no network or display
- Adds: 1 data-model element no requirement names: `matches` on the saved player game list; see Assumptions

Inputs: `unit-of-work.md` (U2), `unit-of-work-story-map.md` (U2 rows: FR1.3, FR4.2, FR4.3, FR4.5–FR4.9, FR6.1–FR6.3, FR7.1–FR7.3, FR10.1), `components.md` (DeadlockData, DeadlockTab, MatchCache), `decisions.md` (asset endpoints and shop-item rule), `requirements.md`. Builds on the approved U1 skeleton. The Testing Contract is test-after: build each layer, then write and run its tests before the next layer.

Existing files left as they are: `src/TrackerUI.py`, `src/LeagueTracker.py`, `src/ValorantTracker.py`, `requirements.txt`, both spec files, `README.md`, `src/.env` (never read or bundled). U1's tests in `tests/u1/` must stay green.

## Steps

- [x] **Step 1: Test runner ready for this unit** (FR10.1)
  - Create `tests/u2/__init__.py`.
  - Verify `".venv/Scripts/python.exe" -m pytest tests/u2 -q` runs (collects zero tests at this point) and `".venv/Scripts/python.exe" -m pytest tests/u1 -q` is still green.

- [x] **Step 2: MatchCache saved game list — implement** (FR7.2, FR8.1, FR8.2)
  - `src/sabre_tracker/cache.py`, entity PlayerGameList (`components.md`: game, player_id, match_ids, saved_at; plus `matches`, see Assumptions):
    - `MatchCache.save_player_games(player_id, matches)` writes `<app data>/<game>/players/<player_id>.json` atomically with `match_ids`, `matches` (the raw match-history entries) and `saved_at` (Unix seconds).
    - `MatchCache.load_player_games(player_id)` returns `(matches, saved_at)`, or `None` when missing, broken or the wrong shape.
  - This is game-neutral, so U3 and U4 can use it (closes domain review R-02).

- [x] **Step 3: MatchCache saved game list — tests** (FR7.2, FR8.1, FR8.2)
  - `tests/u2/test_cache_player_games.py`: save then load round-trip with `saved_at`; a missing list returns `None`; a broken file returns `None`; a file missing `matches` returns `None`; two games keep separate lists; an unsafe player ID is rejected. Run `".venv/Scripts/python.exe" -m pytest tests/u2/test_cache_player_games.py -q`.

- [x] **Step 4: DeadlockData items — implement** (FR4.3, FR4.6, FR4.8, FR4.9, NFR2)
  - `src/sabre_tracker/games/deadlock.py`, entity DeadlockItem (`components.md`: item_id, name, icon_url, is_shop_item) and DeadlockMatch `items` and `items_loaded`:
    - `parse_items(assets)` and `fetch_items()` read `GET /v1/assets/items` once per run (memory-cached under a lock, like heroes). `is_shop_item` is true only for `type == "upgrade"` with `shopable` true (`decisions.md`). `item_for(item_id, items)` falls back to `Item <id>` with no icon.
    - `fetch_match_items(match_id, account_id, cache, get_json)` reads `MatchCache("deadlock")` first; on a miss it calls `GET /v1/matches/{match_id}/metadata`, saves the reply, and returns this player's bought item IDs in purchase order. A game is fetched at most once and then read from disk (FR4.9). Failures raise `ApiError`.
    - `load_items(history, account_id, cache, workers=6)` runs `fetch_match_items` for every game on a small thread pool and returns `{match_id: [item_ids] or None}`. A failed game becomes `None` and the rest still load (FR4.8). Six workers let a 20-game search meet NFR2.
    - `to_frame(history, heroes, items_by_match=None)` adds `items` (list of item IDs, empty when unknown) and `items_loaded` (bool). Without item data every row has `items_loaded = False`.
    - The metadata and item field names are taken from real responses saved as fixtures in Step 5 and mapped in one place, like the match-history fields.

- [x] **Step 5: DeadlockData items — tests** (FR4.6, FR4.8, FR4.9, FR10.1)
  - Save trimmed real responses as `tests/fixtures/deadlock_match_metadata.json` (one match) and `tests/fixtures/deadlock_items.json` (a handful of shop items plus ability upgrades). Fetch them once by hand from the public API, with no key and no personal data beyond public account IDs.
  - `tests/u2/test_deadlock_items.py`: shop items are kept and ability upgrades dropped; an unknown item falls back to `Item <id>`; the player's items come out in purchase order; a cached game makes no call; a fresh game is fetched once and saved; one failing game gives `None` while the others load; `to_frame` fills `items` and `items_loaded`. Fetch functions get a fake `get_json`. Run `".venv/Scripts/python.exe" -m pytest tests/u2/test_deadlock_items.py -q`.

- [x] **Step 6: DeadlockData stats and mode filter — implement** (FR4.2, FR4.5, FR4.6, FR4.7, FR4.8, FR6.1, FR6.2, FR6.3)
  - `src/sabre_tracker/games/deadlock.py`:
    - `MODE_NAMES` maps the API's `match_mode` numbers to names (for example 1 Unranked, 4 Ranked), with a `Mode <n>` fallback; the `mode` column holds the name.
    - `summary(frame)` adds average KDA, average souls per game (`net_worth`), and the most played hero with its games and win rate. An empty frame still gives zeros and no hero.
    - `hero_stats(frame)` returns one row per hero with games, wins and win rate, sorted by games played.
    - `item_counts(frame, items, top=10)` counts only shop items over games with `items_loaded`, and returns the top counts plus `loaded` (N) and `total` (M) for the "items from N of M games" note.
    - `modes(frame)` lists the modes found; `filter_modes(frame, selected)` returns only those games with no new calls. An empty result is a normal empty frame that the tab shows as "No games in the selected modes".

- [x] **Step 7: DeadlockData stats and mode filter — tests** (FR4.2, FR4.6, FR4.7, FR6.2, FR6.3, FR10.1)
  - `tests/u2/test_deadlock_stats.py`: summary numbers on the fixture (average KDA with a zero-death game, average souls, most played hero and its win rate); summary of an empty frame; hero stats order and win rates; item counts skip ability upgrades and games without items and report N of M; mode names with an unknown mode fallback; filtering keeps only the chosen modes; filtering to no modes gives an empty frame whose summary is zero. Run `".venv/Scripts/python.exe" -m pytest tests/u2/test_deadlock_stats.py -q`.

- [x] **Step 8: Loading, saved games and error mapping — implement** (FR7.1, FR7.2, FR7.3, FR7.4)
  - `src/sabre_tracker/games/deadlock.py`:
    - `load_games(account_id, count, cache, get_json)` fetches the match history; on success it saves the player's game list to MatchCache and returns `LoadResult(history, stale=False, saved_at=None)`. When the service is down or delayed (`ServiceUnavailable`, `ServiceDelayed`) and a saved list exists, it returns that list trimmed to `count` with `stale=True` and its `saved_at`. Otherwise the error is raised as before.
    - `describe_error(error)` turns an error into the tab's message and next step: service down ("can't be reached, try again later"), delayed after 429 retries ("results are delayed, try again soon"), no games ("no Deadlock games found, check the Steam ID"), any other service error, and an unexpected error. Each message says what to do next (FR7.3).

- [x] **Step 9: Loading, saved games and error mapping — tests** (FR7.1, FR7.2, FR7.3, FR7.4, FR10.1)
  - `tests/u2/test_deadlock_loading.py`: a good load saves the game list and is not stale; service down with a saved list returns it as stale with its time and trimmed to `count`; service down with no saved list raises; a 404 (`ServiceError`) does not fall back; `describe_error` gives the right message for each error type. Run `".venv/Scripts/python.exe" -m pytest tests/u2/test_deadlock_loading.py -q`.

- [x] **Step 10: DeadlockTab — implement** (FR1.3, FR4.2, FR4.3, FR4.5, FR4.6, FR4.7, FR4.8, FR6.1, FR6.2, FR6.3, FR7.1, FR7.2, FR7.3, NFR1, NFR7)
  - `src/sabre_tracker/ui/tabs/deadlock_tab.py`:
    - The worker thread calls `load_games`, `fetch_heroes`, `fetch_items` and `load_items`, builds the frame and downloads hero and item icons, then hands back with `after`. Hero or item asset failures fall back to IDs and placeholders.
    - Tiles: win rate with the W/L bar (kept), average KDA, average souls per game, most played hero with its win rate.
    - Match cards add mode, souls and a row of item icons with name tooltips, or a "No item data" label (FR4.8).
    - A mode filter row of checkboxes, all ticked after a search. Changing it recalculates tiles, cards and charts from the loaded frame with `filter_modes`, with no new calls; no modes left shows "No games in the selected modes".
    - The chart panel becomes a notebook: K/D/A trend (kept), souls per game trend (win circle and loss triangle markers, NFR7), most-bought items (horizontal bars, with "items from N of M games"), and heroes (games played bars with win rate labels).
    - Loading, empty and error views stay separate and use `describe_error`. A stale result shows a banner: "The Deadlock service is down. Showing your saved games from <time ago>; they may be out of date."
  - Not unit tested (team posture: the tkinter window is not unit tested). It is checked by the manual run in Step 11.

- [ ] **Step 11: Run everything and the manual check**
  - Run the recorded check from the workspace root: `".venv/Scripts/python.exe" -m pytest tests -q`, Black check and Ruff check on `src/sabre_tracker tests`, and the headless import of `sabre_tracker.app`.
  - Manual check: `".venv/Scripts/python.exe" -m sabre_tracker` from `src/`, search a public Deadlock Steam ID with 20 games, and see all four tiles, cards with items, all four chart tabs and the mode filter working; the 20-game search shows tiles and cards within 15 seconds (NFR2).

## Assumptions

- Step 2 adds `matches` (the raw match-history entries) to the saved player game list beside `match_ids` and `saved_at`. `components.md` lists only `match_ids`, but showing saved games when the service is down (FR7.2) needs each game's K/D/A, hero, souls, result, mode, duration and time, which the IDs alone don't hold.

## Traceability

| Step | Requirements |
|---|---|
| 1 | FR10.1 |
| 2–3 | FR7.2, FR8.1, FR8.2 |
| 4–5 | FR4.3, FR4.6, FR4.8, FR4.9, FR10.1, NFR2 |
| 6–7 | FR4.2, FR4.5, FR4.6, FR4.7, FR4.8, FR6.1, FR6.2, FR6.3, FR10.1 |
| 8–9 | FR7.1, FR7.2, FR7.3, FR7.4, FR10.1 |
| 10 | FR1.3, FR4.2, FR4.3, FR4.5, FR4.6, FR4.7, FR4.8, FR6.1, FR6.2, FR6.3, FR7.1, FR7.2, FR7.3, NFR1, NFR7 |
| 11 | NFR2, NFR5, NFR6 |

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
