# Code Generation Plan: u4-dota

## Summary

- Builds: the Dota 2 tab, third in the window. Up to 20 recent games from OpenDota with tiles, cards, a K/D/A trend, separate GPM/XPM and last-hits charts, a hero win-rate tab and a mode filter. A "no public matches" message points the player at "Expose Public Match Data".
- Touches: `src/sabre_tracker/games/dota.py` (new), `src/sabre_tracker/ui/tabs/dota_tab.py` (new), `src/sabre_tracker/app.py`, `tests/u4/` (new), `tests/fixtures/` (new Dota samples)
- Tests: about 30 pytest unit tests across DotaData loading and DotaData stats and filtering, all with saved sample responses and no network or display

Inputs: `unit-of-work.md` (U4), `unit-of-work-story-map.md` (U4 rows), `components.md` (DotaData with entities DotaMatch and DotaHero, DotaTab, App), `requirements.md` (FR1.1, FR1.2, FR1.3, FR2.1–FR2.4, FR3.1, FR5.1–FR5.8, FR6.1–FR6.3, FR7.1–FR7.5, FR10.1, NFR1–NFR3, NFR7), `feasibility-assessment.md` (the OpenDota call and fields checked live), and the U1/U2 Deadlock code as the pattern to follow (`games/deadlock.py`, `ui/tabs/deadlock_tab.py`). The Testing Contract is test-after: build each layer, then write and run its tests before the next layer.

Existing files left as they are: `src/ValorantTracker.py`, `requirements.txt`, all three spec files, `README.md`, `src/.env`. OpenDota needs no key, so no key is read in this unit.

## Steps

- [x] **Step 1: Test runner ready for this unit** (FR10.1)
  - Create `tests/u4/__init__.py`.
  - Check that `".venv/Scripts/python.exe" -m pytest tests/u4 -q` runs. It collects zero tests at this point.
  - Check that `tests/u1`, `tests/u2` and `tests/u3` are still green.

- [x] **Step 2: DotaData loading — implement** (FR3.1, FR5.1, FR5.7, FR5.8, FR7.1, FR7.2, FR7.4, NFR2, NFR3)
  - Add `src/sabre_tracker/games/dota.py`, built the same way as `games/deadlock.py`.
  - Entities (`components.md`):
    - DotaMatch: `match_id, hero_id, kills, deaths, assists, gold_per_min, xp_per_min, last_hits, won, mode, duration_s, start_time`.
    - DotaHero: `hero_id, name, icon_url`.
  - The table also gets the derived display columns `hero` (the name) and `mode_name`, the same way Deadlock's table does.
  - Calls:
    - All calls go through `http.get_json`, which gives the 15 s timeout, the 429 retry and the typed errors. No key is sent.
    - `fetch_matches(account_id, count)` calls `GET https://api.opendota.com/api/players/{account_id}/matches`. It passes `limit=count` and `project=` for each field it needs: `match_id`, `hero_id`, `kills`, `deaths`, `assists`, `gold_per_min`, `xp_per_min`, `last_hits`, `radiant_win`, `player_slot`, `game_mode`, `duration` and `start_time`. That is one call for every game (feasibility, NFR2).
    - `validate_count(count)` accepts 1–20.
    - The Steam ID check is `settings.parse_steam_id`, the same as Deadlock (FR2.3).
  - The result `won` comes from `player_slot` and `radiant_win`. A slot below 128 is Radiant, and `won` is Radiant equal to `radiant_win`. When `radiant_win` is missing (an abandoned game), `won` is left empty and the game does not count towards the win rate.
  - Mode names come from a fixed `MODE_NAMES` table, which holds OpenDota's `game_mode` numbers (All Pick, Turbo, and so on). Other numbers show as `Mode <n>`.
  - Heroes:
    - `fetch_heroes()` reads `GET https://api.opendota.com/api/constants/heroes` once per run and keeps it in memory under a lock.
    - Each hero's name is its `localized_name`. Its icon URL is the Steam CDN host plus its `img` path.
    - `hero_for` falls back to `Hero <id>` with no icon.
  - `to_frame(matches, heroes)` gives one row per match, newest first. A field missing from a reply is left empty.
  - `load_games(account_id, count, cache)` returns a `LoadResult`, the same shape as Deadlock's:
    - An empty reply raises `NoPublicMatches`. Its message says no public matches were found and to turn on "Expose Public Match Data" in Dota 2 (FR5.8).
    - FR7.2: a good list is saved with `cache.save_player_games("dota", ...)`. When OpenDota is down or delayed, the saved list is shown and marked as possibly out of date. This uses the shared part U2 built.
  - `describe_error(error)` maps each error to a message for the tab: down, delayed, not found, no public matches, and other errors.

- [x] **Step 3: DotaData loading — tests** (FR3.1, FR5.1, FR5.8, FR7.1, FR7.2, FR10.1)
  - Fixtures in `tests/fixtures/`:
    - `dota_matches.json`: a trimmed real OpenDota reply for a public account, with both a Radiant and a Dire game, a win and a loss, and two modes. The reply holds no account ID, and no account ID is written into the tests.
    - `dota_heroes.json`: trimmed real `constants/heroes` data.
  - `tests/u4/conftest.py`: a fake `get_json` that answers by URL and counts calls, plus an autouse fixture that resets the in-memory hero list.
  - `tests/u4/test_dota_loading.py`:
    - The sample becomes rows with the right K/D/A, GPM, XPM, last hits, duration and start time.
    - A Radiant win, a Dire win and a Dire loss each give the right `won`.
    - A game with no `radiant_win` has an empty `won`.
    - The request asks for `limit=count` and the projected fields, and its URL has the account ID.
    - A count of 0 or 21 is rejected, and so is a bad Steam ID.
    - An empty reply raises `NoPublicMatches` with the "Expose Public Match Data" text.
    - An unknown hero falls back to `Hero <id>`.
    - An unknown mode becomes `Mode <n>`.
    - Saved games are shown when the service is down, and the error is raised when there are none.
    - Each error type gets its own message.
  - Run `".venv/Scripts/python.exe" -m pytest tests/u4/test_dota_loading.py -q`.

- [x] **Step 4: DotaData stats and filter — implement** (FR5.2, FR5.4, FR5.5, FR5.6, FR6.1, FR6.2, FR6.3)
  - Add pure functions to `games/dota.py`:
    - `summary(frame)` gives:
      - games, wins, losses and win rate, counting decided games only;
      - average KDA, the per-game average of (K + A) / max(D, 1), as for Deadlock;
      - average GPM, XPM and last hits;
      - the most played hero with its games and win rate.
      - An empty frame gives zeros.
    - `hero_stats(frame)` gives games and win rate per hero, ordered by games, then wins, then name.
    - `modes(frame)` returns the modes found in the loaded games.
    - `filter_modes(frame, selected)` keeps only the selected modes. It makes no call.

- [x] **Step 5: DotaData stats and filter — tests** (FR5.2, FR5.6, FR6.1–FR6.3, FR10.1)
  - Add `tests/u4/test_dota_stats.py`:
    - summary numbers on a small frame, including a game with zero deaths and an abandoned game;
    - an empty frame gives zeros;
    - hero stats ordering and win rates;
    - the list of modes;
    - a filter to one mode changes the summary;
    - a filter that leaves nothing gives an empty frame;
    - the filter makes no call.
  - Run `".venv/Scripts/python.exe" -m pytest tests/u4/test_dota_stats.py -q`.

- [x] **Step 6: DotaTab — implement** (FR1.2, FR1.3, FR2.1–FR2.4, FR3.1, FR5.2–FR5.8, FR6, FR7.1, FR7.3, FR7.5, NFR1, NFR7)
  - Add `src/sabre_tracker/ui/tabs/dota_tab.py`, `DotaTab(parent)`, built like `DeadlockTab` with `ui/theme.py`.
  - Search bar:
    - A Steam ID box, filled from the saved ID, with a hint when none is saved. A new ID is saved when it is searched.
    - A games spinbox for 1–20, default 10.
    - A Search button, disabled while loading.
    - Bad input shows its message on the tab.
  - Loading runs on a worker thread and hands back with `after`. Hero icons download off the Tk thread.
  - Four tiles: win rate with the W/L bar labelled W and L, KDA, average GPM, and most played hero with its win rate.
  - Each match card shows:
    - the hero icon and name;
    - a Win or Loss label (text and colour);
    - the mode, duration and time ago;
    - K/D/A, GPM/XPM and last hits.
  - Chart notebook:
    - K/D/A trend, with a win circle and a loss triangle marker;
    - GPM and XPM, as two separate charts, one measure each;
    - last hits;
    - a hero chart with games and win rate per hero.
    - There is no item chart (FR5.7).
  - A mode filter recalculates tiles, cards and charts. "No games in the selected modes" shows when nothing is left.
  - Views: loading, no public matches, service down, delayed, other errors, and a saved-games banner. Each says what to do next.

- [x] **Step 7: App — add the Dota 2 tab** (FR1.1)
  - In `src/sabre_tracker/app.py`, build `DotaTab` and add it after Deadlock, so the order is League of Legends, Deadlock, Dota 2.
  - Update the module docstring.

- [ ] **Step 8: Run everything and the manual check** (NFR5, NFR6)
  - Run the recorded check from the workspace root: pytest on `tests`, Black and Ruff on `src/sabre_tracker tests`, and the headless import of `sabre_tracker.app`.
  - Manual check: run `".venv/Scripts/python.exe" -m sabre_tracker` from `src/`.
    - Dota 2 is the third tab.
    - A search with a public account shows the tiles, cards and every chart.
    - The mode filter works.
    - An account with private match data shows the "Expose Public Match Data" message.
    - League and Deadlock still work.

## Assumptions

- OpenDota's mode numbers are taken from OpenDota's public `game_mode` constants. Only the common ones are named, and the rest show as `Mode <n>`.
- A 20-game search is one call for the matches and one for the hero list, which is cached for the run. This fits the 5 s target (NFR2), but that is not measured here.
- The bugfix scope asks for a regression test for a fixed bug. This unit fixes no bug, so that obligation is met by keeping the U1–U3 suites green. The new tests are Standard-strategy tests.
- The Steam ID is shared with the Deadlock tab: both read and save the same setting (FR2.1, FR2.2).

## Traceability

| Step | Requirements |
|---|---|
| 1 | FR10.1 |
| 2–3 | FR3.1, FR5.1, FR5.7, FR5.8, FR7.1, FR7.2, FR7.4, FR10.1, NFR2, NFR3 |
| 4–5 | FR5.2, FR5.4, FR5.5, FR5.6, FR6.1, FR6.2, FR6.3, FR10.1 |
| 6 | FR1.2, FR1.3, FR2.1–FR2.4, FR3.1, FR5.2–FR5.8, FR6.1–FR6.3, FR7.1, FR7.3, FR7.5, NFR1, NFR7 |
| 7 | FR1.1 |
| 8 | NFR5, NFR6 |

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
