# Code Generation Plan: u3-league-port

## Summary

- Builds: the League of Legends tab in the new app. League data moves into `games/league.py` with the Arena crash fixed, the tab gets the new look and a "no Riot key" message, and the old `TrackerUI.py` and `LeagueTracker.py` are retired.
- Touches: `src/sabre_tracker/games/league.py` (new), `src/sabre_tracker/ui/tabs/league_tab.py` (new), `src/sabre_tracker/settings.py`, `src/sabre_tracker/app.py`, `pyproject.toml`, `.github/workflows/checks.yml`, `tests/u3/` (new), `tests/fixtures/` (new League samples); deletes `src/TrackerUI.py` and `src/LeagueTracker.py`
- Tests: about 30 pytest unit tests across LeagueData (with an Arena-match regression test), League stats and the Riot key lookup, all with saved sample responses and no network or display

Inputs: `unit-of-work.md` (U3), `unit-of-work-story-map.md` (U3 rows), `components.md` (LeagueData, LeagueTab, Settings, App), `requirements.md` (FR1.1, FR1.3, FR2.5, FR3.2, FR7.1, FR7.3, FR7.4, FR7.5, FR8.1, FR8.2, FR10.3), and today's `src/LeagueTracker.py` and `src/TrackerUI.py`, which are the reference for current League behaviour and Riot field names. The Testing Contract is test-after: build each layer, then write and run its tests before the next layer.

Existing files left as they are: `src/ValorantTracker.py`, `requirements.txt`, all three spec files, `README.md`, `src/.env` (never read by tests or the build tools here).

## Steps

- [x] **Step 1: Test runner ready for this unit** (FR10.3)
  - Create `tests/u3/__init__.py`.
  - Verify `".venv/Scripts/python.exe" -m pytest tests/u3 -q` runs (collects zero tests at this point), and `tests/u1` and `tests/u2` are still green.

- [x] **Step 2: Riot key lookup — implement** (FR9.4, NFR4; closes domain review R-06)
  - `src/sabre_tracker/settings.py`:
    - `RIOT_KEY_NAME = "riot_api_key"`, which is the name today's `.env` uses.
    - `key_file_path()` returns the `.env` path that `load_api_key` reads: next to the `.exe`, or in `src/` when run from source.
    - `MissingApiKey(name)` is an error whose message names the key and says where it goes, for example "No Riot API key found. Add a line riot_api_key=<your key> to <path>.".
    - `require_api_key(name)` returns the key or raises `MissingApiKey`. The key value is never logged.

- [x] **Step 3: Riot key lookup — tests** (FR9.4)
  - `tests/u3/test_settings_keys.py`, using a temporary `.env` in `tmp_path` (monkeypatching the key folder), never `src/.env`:
    - a present key is returned;
    - a missing file raises `MissingApiKey`;
    - a file without that key raises `MissingApiKey`;
    - an empty value raises `MissingApiKey`;
    - the error message names the key and the file path.
  - Run `".venv/Scripts/python.exe" -m pytest tests/u3/test_settings_keys.py -q`.

- [x] **Step 4: LeagueData — implement** (FR2.5, FR3.2, FR7.1, FR7.4, FR8.1, FR8.2, FR10.3; Arena fix)
  - `src/sabre_tracker/games/league.py`. Entity LeagueMatch (`components.md`): `match_id, win, kills, deaths, assists, champion_id, champion, role, queue_id, minions, total_damage_dealt, items, game_duration, game_end`.
  - Riot calls go through `http.get_json` with the key in the `X-Riot-Token` header (ApiClient gives the 15 s timeout and the 429 retry). The routing host stays `americas.api.riotgames.com`, as today.
  - `validate_count(count)` accepts 1–100.
  - `fetch_puuid(game_name, tag_line, key)` URL-quotes the parts. A 404 raises `PlayerNotFound` ("Couldn't find <name>#<tag>. Check the spelling and tagline."). A 401 or 403 raises `ApiError` saying the Riot key is missing, wrong or expired.
  - `fetch_match_ids(puuid, count, key)` returns up to `count` IDs, newest first.
  - `fetch_match(match_id, key, cache)` reads `MatchCache("league")` first. Otherwise it fetches, saves the reply atomically and returns it. A broken cache file is fetched again.
  - `load_matches(match_ids, key, cache, workers=10)` uses a thread pool, as today.
  - `to_row(match_json, puuid)` reads only the entity's fields. It never reads runes (`perks`), team side or objectives, so an Arena match no longer fails.
    - Any field missing from a match is left empty: `None` for numbers, `""` for role.
    - `minions` is lane plus neutral minions, as today.
    - `items` is the list of non-zero `item0`–`item6`.
    - `game_end` is stored in Unix seconds (Riot sends milliseconds), so `ui/format.time_ago` works unchanged.
  - `to_frame(matches, puuid, champions)` returns one row per match, newest first, with `champion` set to the name from `champions`, or `Champion <id>` when it is missing.
  - `fetch_champions()` and `fetch_items()` read CommunityDragon `champion-summary.json` and `items.json` once per run, kept in memory under a lock. Item icon URLs are built from `iconPath` the same way as today.
  - `load_player(game_name, tag_line, count)` ties these together for the tab. It calls `settings.require_api_key(RIOT_KEY_NAME)` first, so a missing key raises `MissingApiKey` before any call.
  - An empty match list raises `NoGamesFound`.

- [x] **Step 5: LeagueData — tests** (FR2.5, FR3.2, FR8.1, FR8.2, FR10.3; Arena regression)
  - Fixtures in `tests/fixtures/`:
    - `league_account.json`
    - `league_match_ids.json`
    - `league_match_ranked.json`
    - `league_match_arena.json`: an Arena game (`queueId` 1700) with no `perks`, no `teamPosition` and a `teamId` outside 100/200
    - `league_champions.json`: trimmed real CommunityDragon data
    - `league_items.json`: trimmed real CommunityDragon data
  - The Riot match samples are written by hand from the match-v5 fields that today's `LeagueTracker.py` reads, with made-up PUUIDs and IDs, because fetching real ones needs the Riot key, which is never read during the build. The CommunityDragon samples are trimmed real responses (no key needed).
  - `tests/u3/test_league.py`:
    - the ranked sample becomes one row with the right K/D/A, CS (lane plus neutral), damage, items and champion name;
    - **the Arena sample becomes a row instead of raising** (the targeted regression for the Arena crash);
    - an unknown champion falls back to `Champion <id>`;
    - a count of 0 or 101 is rejected;
    - a 404 from the account lookup raises `PlayerNotFound`;
    - a 403 raises the key error;
    - a cached match makes no call;
    - a fresh match is fetched once and saved;
    - a broken cache file is fetched again;
    - an empty match list raises `NoGamesFound`;
    - a missing key raises `MissingApiKey` before any call.
  - Fetch functions get a fake `get_json`.
  - Run `".venv/Scripts/python.exe" -m pytest tests/u3/test_league.py -q`.

- [x] **Step 6: League stats — implement** (FR1.3, FR10.3)
  - `src/sabre_tracker/games/league.py`, with pure functions matching today's tiles and charts:
    - `summary(frame)` gives games, wins, losses and win rate; KDA from the totals, plus average K/D/A per game; CS per minute and CS per game; damage per game and per minute; and the most played champion with its games and win rate. An empty frame gives zeros.
    - `item_counts(frame, top=12)` counts each item bought, leaving out wards and trinkets (`IGNORED_ITEMS` = 2055, 3340, 3363, 3364, as today).
    - `QUEUE_NAMES` and `ROLE_NAMES` are moved from `TrackerUI.py` unchanged.

- [x] **Step 7: League stats — tests** (FR10.3)
  - `tests/u3/test_league_stats.py`:
    - summary numbers on a two-game frame (win rate, KDA with zero deaths, CS per minute, damage per game, most played);
    - an empty frame gives zeros;
    - item counts skip wards and trinkets and empty slots;
    - the top-12 limit;
    - an Arena row with empty role and runes does not break the summary.
  - Run `".venv/Scripts/python.exe" -m pytest tests/u3/test_league_stats.py -q`.

- [x] **Step 8: LeagueTab — implement** (FR1.2, FR1.3, FR2.5, FR3.2, FR7.1, FR7.3, FR7.5, NFR1, NFR7)
  - `src/sabre_tracker/ui/tabs/league_tab.py`, `LeagueTab(parent)`, built like `DeadlockTab` with `ui/theme.py`.
  - Search bar: Riot ID, `#` and tag boxes, games spinbox 1–100 (default 10), and a Search button that is disabled while loading. Bad input shows its message on the tab, not in a pop-up.
  - The worker thread calls `load_player`, the champion and item lists, and the icon downloads, then hands back with `after`.
  - Results, with every stat today's tab shows:
    - Tiles: win rate with the W/L bar labelled W and L, KDA, CS per minute, damage per game, and most played.
    - Match cards: champion icon, Win/Loss label, queue and role, duration and time ago, K/D/A, CS, and seven item slots with name tooltips.
    - A chart notebook with K/D, damage, CS (each with a win circle and loss triangle marker, and an average line) and most-bought items.
  - Views: loading, empty ("no recent games"), error, and a "no Riot key" view that shows the `MissingApiKey` message with the file path. Each view says what to do next (FR7.3).

- [x] **Step 9: App — add the League tab** (FR1.1, FR1.2)
  - `src/sabre_tracker/app.py`: build `LeagueTab` and add it before Deadlock, so the order is League of Legends, then Deadlock. Dota 2 comes in U4. Update the module docstring.

- [x] **Step 10: Retire the old League files and their exclusions** (unit-of-work U3)
  - Delete `src/TrackerUI.py` and `src/LeagueTracker.py`. `src/ValorantTracker.py` stays.
  - `pyproject.toml`: drop `TrackerUI` and `LeagueTracker` from the Black and Ruff exclusions, keeping `ValorantTracker`, and update the comments.
  - `.github/workflows/checks.yml`: update the comment about the old scripts.
  - The spec files still name `TrackerUI.py` until U5 points them at the new app (see Assumptions).

- [ ] **Step 11: Run everything and the manual check**
  - Run the recorded check from the workspace root: pytest on `tests`, the Black and Ruff checks on `src/sabre_tracker tests`, and the headless import of `sabre_tracker.app`.
  - Manual check, from `src/`: run `".venv/Scripts/python.exe" -m sabre_tracker`.
    - The League tab comes first.
    - A Riot ID search shows every tile, card and chart.
    - The Deadlock tab still works.
    - With the key line removed from a copy of `.env`, the tab shows the "no Riot key" message.

## Assumptions

- Between this unit and U5, the PyInstaller spec files still point at the deleted `TrackerUI.py`, so the `.exe` can't be built until U5 points the one remaining spec at `python -m sabre_tracker`. Running from source works throughout. This follows the agreed unit order, where U5 owns the build.
- League matches cached by the old app in `%LOCALAPPDATA%\SabreTracker\matches\` are not moved. The new app caches under `%LOCALAPPDATA%\SabreTracker\league\matches\` (FR8.1), so a player's first search after the update downloads their games once more.

## Traceability

| Step | Requirements |
|---|---|
| 1 | FR10.3 |
| 2–3 | FR9.4, NFR4 |
| 4–5 | FR2.5, FR3.2, FR7.1, FR7.4, FR8.1, FR8.2, FR10.3 |
| 6–7 | FR1.3, FR10.3 |
| 8 | FR1.2, FR1.3, FR2.5, FR3.2, FR7.1, FR7.3, FR7.5, NFR1, NFR7 |
| 9 | FR1.1, FR1.2 |
| 10 | unit-of-work U3 (retire old files) |
| 11 | NFR5, NFR6 |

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
