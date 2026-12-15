# Units of Work

Inputs: `components.md` (11 components), `decisions.md` (ADR-001 to ADR-007), `requirements.md` (FR1–FR10, NFR1–NFR8), and `units-generation-questions.md` (UQ1 A five units, UQ2 A checks inside the first slice, UQ3 A later units independent).

All units live in one repository (this one) and ship as one Windows desktop app. There are no separately deployed services. The deployment model is one embedded package, `src/sabre_tracker/` (ADR-001), packaged by PyInstaller.

| Unit ID | Directory | Kind | Size | Deployment | Components touched |
|---|---|---|---|---|---|
| U1 | u1-deadlock-skeleton | ui | M | embedded | App, Theme, Settings, ApiClient, MatchCache, DeadlockData, DeadlockTab |
| U2 | u2-deadlock-complete | ui | M | embedded | DeadlockData, DeadlockTab, MatchCache |
| U3 | u3-league-port | ui | L | embedded | LeagueData, LeagueTab, App, Settings |
| U4 | u4-dota | ui | M | embedded | DotaData, DotaTab, MatchCache |
| U5 | u5-build-release | packaging | S | embedded | App (build setup), Settings (runtime keys) |

## U1: u1-deadlock-skeleton (walking skeleton)

**Description**: the smallest Deadlock tab that runs end to end, plus the new package and the GitHub checks.

**Responsibilities**
- Create `src/sabre_tracker/` with `app.py` (window built in `main()`, game notebook), `ui/theme.py` (colours, fonts, ttk styles, chart styling, tooltip, image and formatting helpers), `settings.py`, `http.py` (ApiClient) and `cache.py` (MatchCache with a folder per game).
- Settings owns the one Steam ID check: digits only, and a 17-digit Steam64 ID is converted to the 32-bit account ID. The Deadlock and Dota 2 tabs both call it, and it returns the error text that names the field. This closes domain review R-01.
- DeadlockData: match history for up to 20 games (K/D/A, hero, result, duration, start time), and hero names and icons from `/v1/assets/heroes` with ID and placeholder fallback.
- DeadlockTab: Steam ID box (filled from Settings, saved on search), game count 1–20, one win-rate tile with W/L bar, a match card list (hero, result, K/D/A, duration, time ago), and a K/D/A trend chart. Loading runs off the Tk thread.
- `pyproject.toml` with Black and Ruff settings, `tests/` with pytest tests for DeadlockData and the Steam ID check using saved sample responses, and `.github/workflows/checks.yml` running Black (check), Ruff and pytest on every push and pull request.

**Boundaries**: no items, souls, hero chart or mode filter (U2). The League tab is not moved yet: `src/TrackerUI.py` keeps working unchanged, and the new app runs with `python -m sabre_tracker` until U3.

**Runs end to end**: `python -m sabre_tracker` opens the window, a Steam ID search loads real Deadlock games and shows the tile, cards and chart. A pytest test passes on GitHub.

**Implementation notes**: ApiClient states its thread rule (one shared `requests.Session`, used from worker threads only; it is safe for these read-only calls). This answers domain review R-03.

## U2: u2-deadlock-complete

**Responsibilities**
- The other Deadlock tiles: KDA, souls per game, most played hero with win rate.
- Item details: one metadata call per game through MatchCache, with a small worker pool so a 20-game search can meet NFR2. Only shop items count (`type: upgrade`, `shopable`). Item names and icons come from `/v1/assets/items`. The "N of M games" note and the "no item data" card state.
- Charts: souls trend, most-bought items, and a hero win-rate tab.
- Mode filter that recalculates tiles, cards and charts without new calls, and the "No games in the selected modes" message.
- Messages for service down, delayed (429) and no games, shown on the Deadlock tab only.
- Optional (FR7.2): save the player's last game list through MatchCache and show it when the service is down. This applies to every game, closing domain review R-02. U2 builds the shared part and wires it for Deadlock.
- Tests for item counting, the filter and the error mapping.

## U3: u3-league-port

**Responsibilities**
- Move `LeagueTracker.py` logic into `games/league.py` (LeagueData) using ApiClient and MatchCache, keeping today's behaviour: Riot ID search and 1–100 games.
- Fix the Arena crash: a match with no rune data leaves those fields empty instead of failing the search.
- LeagueTab in the new look, with every current tile, card and chart, plus loading, empty and error views.
- Settings reports a missing Riot key, and LeagueTab shows a "no Riot key" message that says where the key goes. This closes domain review R-06.
- League tests with saved sample responses.
- Retire `src/TrackerUI.py` and `src/LeagueTracker.py` once the League tab works in the new app. `src/ValorantTracker.py` stays untouched.

## U4: u4-dota

**Responsibilities**
- DotaData: OpenDota player matches (1–20) with K/D/A, hero, GPM, XPM, last hits, result, mode, duration and start time, plus the hero list. Uses the Settings Steam ID check.
- DotaTab: tiles (win rate, KDA, average GPM, most played hero), cards, K/D/A trend, GPM/XPM chart, last-hits chart, hero win-rate tab, mode filter. No item chart.
- The "no public matches, turn on Expose Public Match Data" message, plus errors on this tab only.
- Optional FR7.2 wiring for Dota 2, if U2's shared part exists.
- Tests for DotaData.

## U5: u5-build-release

**Responsibilities**
- Keep only `src/SabreTracker3.spec`, pointed at the new app entry. Delete the root `SabreTracker3.spec` and `src/TrackerUI.spec`.
- The spec bundles no `.env` or key file. The built `.exe` reads keys at runtime from a `.env` next to it.
- README: setup, run (`python -m sabre_tracker`), build command, where keys go, and the release smoke check.
- Add PyInstaller to a dev requirements list, and remove unused `pygsheets` and `python-dotenv` from `requirements.txt` if U1–U4 no longer import them.

## Constraints for every unit

- Tests use no network and no display (team testing posture).
- Black, Ruff and pytest must pass on GitHub before a pull request lands (team practices).
- No API key or `.env` is committed or bundled (project rules).
- Each unit is one branch and one squash-merged pull request.
