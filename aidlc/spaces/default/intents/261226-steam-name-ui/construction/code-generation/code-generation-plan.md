# Code Generation Plan: Steam name search and a livelier look

## Summary

- Builds: Steam name search with a pick list, game-themed look with banner, glow and motion, and three bug fixes
- Touches: `src/sabre_tracker/` (settings, game data, theme, a new `players.py` and `ui/widgets.py`, all three tabs), `tests/u6/`, `README.md`
- Tests: about 25 new unit tests with saved sample replies; the 232 existing tests stay green
- Adds: 1 saved field no requirement names, `steam_avatar_url`; see Assumptions

## Approach

- The name lookup sits in front of the existing search. `parse_steam_id` keeps rejecting names; a new function decides whether text is an ID or a name.
- Everything the three tabs draw the same way moves into one new module, `ui/widgets.py`, so the new look is written once. Tab files keep only what differs per game.
- No new package and no new bundled file: rounded shapes, gradients and glows are drawn with tkinter canvases and Pillow, which the app already uses.
- Work happens on branch `steam-name-ui`, taken from `deadlock-dota-tabs`, because that work is not on `main` yet.

## Steps

### Data

- [x] **Step 1. Test runner.** Confirm the existing suite passes (232 tests) with the command in `unit-test-instructions.md`, and create `tests/u6/`.
- [x] **Step 2. Saved player** in `settings.py` (FR1.6, FR1.7, FR7.2): `SavedPlayer` with `account_id`, `name`, `avatar_url`; `load_player()` and `save_player()`. `settings.json` keeps `steam_account_id` and gains `steam_name` (FR1.6) and `steam_avatar_url` (Assumptions). A file with only the ID still loads; a broken name or picture address is ignored. Saving a player without a name removes the previous player's name and picture.
- [x] **Step 3. Tests for Step 2.**
- [x] **Step 4. Name search data**: new `players.py` with `PlayerMatch` (`account_id`, `name`, `avatar_url`, `detail`: FR1.4), `is_steam_id_text()` (FR1.2), a cleaned-up name with a length limit, and result parsing that skips malformed rows and stops at 20. `search_players(name, get_json=...)` in `games/deadlock.py` and `games/dota.py` calls each game's own service (FR1.3). Messages for no match and for a service that is down, busy or slow suggest the friend code (FR2.1, FR2.2). Names and picture addresses are treated as untrusted: pictures load only from `https`.
- [x] **Step 5. Tests for Step 4**, with saved sample replies for both services: found, several with the same name, none found, service down, malformed rows, more than 20.

### Shared helpers

- [x] **Step 6. Streak and count-up** in `ui/format.py` (FR4.1, FR4.4, FR6.2): current streak from newest to oldest, skipping games with no result; its text; and the list of values a tile counts through.
- [x] **Step 7. Tests for Step 6.**
- [x] **Step 8. Game palettes** in `ui/theme.py` (FR3.1, FR3.4, NFR2): a `Palette` for League (gold and navy), Deadlock (amber and teal) and Dota 2 (deep red), a contrast function, chart styling that takes a palette, picture loading that keeps proportions (FR5.1), and a rounded themed placeholder (FR3.5, FR2.3).
- [x] **Step 9. Tests for Step 8**: every palette reaches 4.5:1 for normal text on each background it is used on; pictures keep their proportions.

### Window

- [x] **Step 10. Shared widgets** in new `ui/widgets.py`: gradient header (FR3.2); rounded card, button and search box (FR3.3); hover effect (FR6.1); player banner (FR4); summary tile with count-up (FR6.2); win/loss bar; animated loading indicator (FR6.3); scrolling match list with the wheel fix (FR7.3); and the player list with mouse, arrow keys, Enter, Escape and Cancel (FR1.4, FR1.5). Animations stop when their widget is destroyed.
- [x] **Step 11. Deadlock tab** end to end first: name search, list, load, banner, cards, charts (FR1, FR2, FR4, FR5, FR6, FR7). The search and picture downloads run on the worker thread (NFR1). The player is saved only after games load (FR7.2). A failed search clears the previous player from the banner (FR7.1).
- [x] **Step 12. Dota 2 tab**, the same way, with a neutral edge for games with no result (FR5.2).
- [x] **Step 13. League tab**: theme, banner without a picture (FR4.3), cards, motion and the bug fixes. How League finds a player does not change.
- [x] **Step 14. Window frame** in `app.py` and `theme.apply`: brand line and game tabs that suit the new themes.
- [x] **Step 15. Tests for Steps 10 to 14**: only logic that needs no window, for example that an error result never carries the old player's name.

### Finish

- [x] **Step 16. Existing tests**: change only those whose expected wording or colours the requirements change on purpose (NFR3), and list them in the code summary.
- [x] **Step 17. README**: how to search by name, and that a typed name goes to that game's data service when Search is pressed (NFR5). This is the only existing document changed.
- [x] **Step 18. Checks**: Black, Ruff, the full suite, importing the app, and a run of the real window with saved sample data, with screenshots of each tab looked at for layout problems.

### Changes asked for in review (2026-12-26)

New requirements, from the person's own words and answers at the approval:

- **FR8 Look**: FR8.1 graphs draw themselves in, in under 1 second, each time one is opened; FR8.2 a stronger win and loss glow on match cards; FR8.3 a faint drawn pattern behind each page in that game's colours, with text still at 4.5:1 (NFR2).
- **FR9 Game screen**: FR9.1 clicking a match card (or Enter on it) opens a separate themed window for that game, closed with Escape; FR9.2 it lists the full lobby by team with hero or champion, name when the data has one, K/D/A, damage and gold or souls; FR9.3 every player has a score out of 10, a place in the lobby and an MVP badge for the first, plus the ranked medal where the game's data already includes it; FR9.4 graphs: damage per player, gold or souls per player, team lead over time, and you against the lobby; FR9.5 when a game has no data for something, the screen says so.

Steps:

- [x] **Step 19. Draw-in graphs** in `ui/charts.py` (FR8.1): lines sweep in, bars grow, with hover still working and the final picture exact.
- [x] **Step 20. Glow and pattern** in `ui/theme.py`, new `ui/backdrop.py`, `ui/widgets.py`, `ui/tabs/base.py` (FR8.2, FR8.3). Update the glow test in `tests/u6/test_theme.py`, whose shapes get see-through edges.
- [x] **Step 21. Lobby data**: new `games/lobby.py` with one shape for all games (`Lobby`, `LobbyPlayer`), the score and places, and the comparison with the lobby average.
- [x] **Step 22. Tests for Step 21**: places, ties, missing numbers, an empty lobby.
- [x] **Step 23. Each game's lobby** in `games/deadlock.py`, `dota.py`, `league.py`: `fetch_lobby(...)`. Deadlock and League read the match already saved on disk. Dota 2 asks OpenDota for the match once and saves it. League's lead over time needs Riot's timeline, asked for once and saved; without it the rest still shows.
- [x] **Step 24. Tests for Step 23** with small sample replies: happy path, a player with a private profile, no timeline, service down.
- [x] **Step 25. Game screen**: new `ui/game_window.py`, and cards that can be clicked and reached by keyboard. Loading happens on a worker thread; one window per game.
- [x] **Step 26. README and checks**: one README line about clicking a game; Black, Ruff, full suite, and a real-window run on sample data with screenshots.

### Faster start (asked for 2026-12-26)

- **FR10 Faster start**: FR10.1 the window appears before pandas and matplotlib have loaded, and importing `sabre_tracker.app` loads neither; FR10.2 both load in the background once the window is up, and a search or graph that needs them sooner waits without freezing the window; FR10.3 results are unchanged; FR10.4 a failed background load is logged and shown on the page, never silent.
- **Target**: on the developer's PC, the median of repeat starts until the window is drawn is at most half of the "before" median. Command and both sets of numbers go in `code-summary.md`, with a first start reported separately if one can be measured.

Steps:

- [x] **Step 27. Load later**: move the pandas and matplotlib imports out of module level in `games/deadlock.py`, `games/dota.py`, `games/league.py` and `ui/charts.py`, and warm them up on one daemon thread after the first window draw. PyInstaller must still find both, so keep them as ordinary `import` statements inside functions.
- [x] **Step 28. Tests for Step 27**: in a fresh Python process, importing `sabre_tracker.app` loads neither pandas nor matplotlib; the warm-up loads both, including the Tk chart backend, with no display. The second test keeps the cover GitHub's "App imports" check used to give.

## Traceability

| Requirement | Steps |
|---|---|
| FR10.1 to FR10.4 | 27, 28 |
| FR8.1 to FR8.3 | 19, 20 |
| FR9.1 to FR9.5 | 21, 22, 23, 24, 25 |
| FR1.1 to FR1.7 | 2, 4, 10, 11, 12 |
| FR2.1 to FR2.4 | 4, 8, 11, 12 |
| FR3.1 to FR3.5 | 8, 10, 11, 12, 13, 14 |
| FR4.1 to FR4.4 | 6, 10, 11, 12, 13 |
| FR5.1, FR5.2 | 8, 10, 11, 12, 13 |
| FR6.1 to FR6.3 | 6, 10, 11, 12, 13 |
| FR7.1 to FR7.3 | 2, 10, 11, 12, 13 |
| NFR1 to NFR5 | 3, 5, 7, 8, 9, 11, 12, 15, 16, 17 |

## Assumptions

- `steam_avatar_url` in `settings.json` (Step 2): the address of the chosen player's profile picture. Without it, the banner would lose the picture after every restart until the name is searched again.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "team",
  "ordering": "implement each testable layer (a game data module, then the shared formatting helpers it uses), then write and run that layer's tests before starting the next layer.",
  "scope": "express",
  "test_strategy": "minimal",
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
    "strategy": "minimal",
    "strategy_volume": [
      "One verifiable test per requirement at the narrowest effective level.",
      "At least one happy-path unit test per component.",
      "Unit tests are the default; a bugfix/security scope floor may require an integration or E2E regression when that is the narrowest level that reproduces the defect."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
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
  "input_sha256": "sha256:5d5275ed79d2816ca2d86c52e9d20cc931f63ef2646a791d3178076476894e31",
  "contract_sha256": "sha256:f4ba98ddde70464eb711c808f9b163db1e86aebb450ff5a59f9bf548fbaeca15"
}
```
