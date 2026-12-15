# Requirements: Deadlock and Dota 2 Tabs for Sabre Tracker

Sources: `intent-statement.md` (intent capture), the feasibility assessment, the code knowledge base (`business-overview.md`, `architecture.md`, `code-structure.md`), `team-practices.md`, and `requirements-analysis-questions.md` (RQ1–RQ10 below).

## Intent Analysis

- **Goal**: see trends in my own play across every game I play, in one app (intent Q2). This is a learning and portfolio project (intent Q7).
- **Type**: new features (two game tabs) on an existing app, plus a shared redesign and the groundwork they need (tabbed window, shared UI parts, tests, CI, build cleanup).
- **Scope**: multi-component. The UI module, a new data module per game, settings, tests, CI and the build.
- **Complexity**: standard. Both data services were checked live during feasibility.
- **Order**: a thin Deadlock slice first (walking skeleton, `team-practices.md`), then the full Deadlock tab, then Dota 2 (intent Q1). Valorant is paused.

## Functional Requirements

### FR1 Window and navigation
- **FR1.1** The window shows one tab per game in this order: League of Legends, Deadlock, Dota 2 (RQ1).
- **FR1.2** Each game tab has its own search bar, summary tiles, match cards and chart tabs. A search on one tab never clears or changes another tab (RQ1).
- **FR1.3** All three tabs share one new visual design (colours, fonts, tile, card and chart styles), applied to League too (RQ6, RQ9). League keeps every stat it shows today.
- **FR1.4** The app can be started and its data and formatting code imported without opening a window, so tests can run headless (`architecture.md` improvement; team testing posture).

### FR2 Player identity
- **FR2.1** The Deadlock and Dota 2 tabs each show a Steam account ID box, filled in on start from the saved value (feasibility Q1, RQ2).
- **FR2.2** Searching with an ID that differs from the saved one saves the new ID, and it is filled in on the next start (RQ2).
- **FR2.3** The Steam ID must be digits only. Anything else (empty, letters, a profile URL) shows an error naming the field and keeps what was typed. No search runs.
- **FR2.4** If no ID is saved yet (first run), the box is empty with a hint telling the user to enter their Steam account ID.
- **FR2.5** The League tab keeps its Riot ID and tagline search.

### FR3 Game count
- **FR3.1** The Deadlock and Dota 2 tabs let the user choose 1–20 games, default 10 (feasibility Q3, RQ3). A value outside 1–20 shows an error and no search runs.
- **FR3.2** The League tab keeps its 1–100 range, default 10.

### FR4 Deadlock tab
- **FR4.1** It loads the player's most recent games (up to the chosen count) with K/D/A, hero, souls (net worth), result, duration, mode and start time (intent Q4).
- **FR4.2** Summary tiles: win rate with a win/loss bar, average KDA, average souls per game, and most played hero with its win rate.
- **FR4.3** One match card per game: hero icon and name, win/loss, mode, duration and time ago, K/D/A, souls, and the items bought.
- **FR4.4** A K/D/A trend chart per game, with wins and losses told apart by marker shape as well as colour (intent Q4).
- **FR4.5** A souls-per-game trend chart (intent Q4).
- **FR4.6** A most-bought items chart counting only shop items, never ability upgrades (intent Q4; feasibility R5).
- **FR4.7** A hero chart tab: one bar per hero showing games played and win rate (intent Q4, RQ4).
- **FR4.8** When item details fail to load for some games, every game is still shown. Most-bought items are counted over the games that loaded, and the chart says "items from N of M games". A card without item data says so (feasibility Q4).
- **FR4.9** Item details for a game are fetched at most once and then read from disk (feasibility C4/C5).

### FR5 Dota 2 tab
- **FR5.1** It loads the player's most recent games (up to the chosen count) with K/D/A, hero, gold per minute, experience per minute, last hits, result, duration, mode and start time (intent Q5).
- **FR5.2** Summary tiles: win rate with a win/loss bar, average KDA, average GPM, and most played hero with its win rate.
- **FR5.3** One match card per game: hero icon and name, win/loss, mode, duration and time ago, K/D/A, GPM/XPM and last hits.
- **FR5.4** A K/D/A trend chart per game, with wins and losses told apart by marker shape (intent Q5).
- **FR5.5** A GPM and XPM chart and a last-hits chart, one measure per chart (no two scales on one chart) (intent Q5).
- **FR5.6** A hero chart tab: one bar per hero showing games played and win rate (intent Q5, RQ4).
- **FR5.7** Dota 2 most-bought items are **not** shown (intent Q5: not picked).
- **FR5.8** If OpenDota returns no matches for the ID (for example private match data), the tab says no public matches were found and suggests turning on "Expose Public Match Data" (feasibility C7).

### FR6 Mode filter
- **FR6.1** The Deadlock and Dota 2 tabs show a mode filter listing the modes found in the loaded games, all selected by default (RQ5).
- **FR6.2** Changing the filter recalculates the tiles, the cards and every chart from the chosen modes only, without calling the service again (RQ10).
- **FR6.3** If the filter leaves no games, the tab shows "No games in the selected modes" instead of empty charts.

### FR7 Errors, offline and empty states
- **FR7.1** When a service is down, slow (over 15 seconds per call) or offline, only that tab shows a clear message. The other tabs keep working (RQ8).
- **FR7.2** *Nice to have, not required for done.* In that case the tab shows any of that player's games already saved on disk and says they may be out of date (RQ8). To do this, the app remembers each player's last successful game list per game, automatically. If it isn't built, or no saved games exist for that player, the tab shows only the FR7.1 message, and that passes (user feedback at the requirements gate).
- **FR7.3** Loading, empty ("no games found") and error are three different views, each saying what to do next.
- **FR7.4** A rate-limited reply (HTTP 429) is retried after the wait the service asks for, at most 3 times. Then the tab says results are delayed.
- **FR7.5** While a search runs, that tab's Search button is disabled, so a double click never starts two searches.

### FR8 Data cache
- **FR8.1** Each game caches matches in its own folder under the app's data folder, so match IDs from different games can't collide (`architecture.md`).
- **FR8.2** Cache files are written atomically (write a temporary file, then replace), and a broken cache file is ignored and fetched again.

### FR9 Build and release
- **FR9.1** Only `src/SabreTracker3.spec` remains. The root `SabreTracker3.spec` and `src/TrackerUI.spec` are deleted (RQ7, team deployment practice).
- **FR9.2** The spec no longer bundles `.env` or any key file (RQ7; project rule: NEVER bundle an API key).
- **FR9.3** The README gives setup, run and build steps, and says where API keys go (a file next to the `.exe` or the user's settings).
- **FR9.4** The built `.exe` reads keys at runtime from a file next to the `.exe` (project rule: ALWAYS read keys at runtime).

### FR10 Tests and CI
- **FR10.1** pytest tests cover each game data module: the happy path plus at least two error or edge cases each, using saved sample responses and no network (team testing posture).
- **FR10.2** A GitHub Actions workflow runs Black (check), Ruff and pytest on every push and pull request, and any failure fails the run (team practices).
- **FR10.3** The League data module keeps working: its existing behaviour is covered by tests with saved sample responses.

## Non-Functional Requirements

- **NFR1 Responsiveness**: network work never runs on the window's thread. The window keeps responding (it can be moved and switched between tabs) during a search.
- **NFR2 Load time**: with stored data, a 20-game Deadlock search shows its tiles and cards within 15 seconds on a normal home connection. A 20-game Dota 2 search does so within 5 seconds.
- **NFR3 Timeouts**: every outgoing call has a timeout of 15 seconds or less.
- **NFR4 Secrets**: no API key is in the repository, the `.exe` or any log. Optional keys (Deadlock API) are read at runtime (project rules).
- **NFR5 Testability**: the full test suite runs on GitHub's Ubuntu runner without network or display, in under 2 minutes.
- **NFR6 Code style**: all Python passes Black and Ruff with the project's config.
- **NFR7 Accessibility**: win/loss is never shown by colour alone (a marker shape or text label too), and text contrast meets 4.5:1 on its background.
- **NFR8 Platform**: runs on Windows 10/11 with Python 3.13 from source, and as the PyInstaller `.exe`.

## Constraints

- Python and tkinter in the existing app (feasibility Q5). Free services; free keys allowed (feasibility Q6).
- Deadlock: `api.deadlock-api.com` (community-run). Dota 2: `api.opendota.com`. Both are keyed by the Steam 32-bit account ID.
- Pull request per piece of work, squash-merged to `main`. Tests after code. Black + Ruff (`team-practices.md`).
- NEVER bundle an API key or `.env` into the `.exe` or commit one. ALWAYS read keys at runtime (project rules).

## Assumptions

- The Deadlock hero and item names and icons come from a Deadlock asset source still to be confirmed (feasibility R2). Until it is, cards fall back to IDs and placeholder icons, and the tab still works.
- The Dota 2 tab is developed against a public account's matches (feasibility Q8).
- "Fresh look" (RQ9) means a new shared design for all three tabs inside the existing dark-theme desktop window; the exact design is settled during construction with screenshots for review.

## Nice to Have (not required for done)

- FR7.2: showing saved games when a service is down or the user is offline. It is built if time allows; the work is done without it.

## Out of Scope

- Valorant (paused).
- Comparing with other players, leaderboards, and live in-game tracking (intent Q8).
- Dota 2 most-bought items (intent Q5).
- A mode filter or champion win-rate chart on the League tab (RQ9 picked a fresh look, not option B).
- Building the `.exe` on GitHub; it is built by hand and uploaded to a Release (team practices).

## Open Questions

- Which Deadlock asset source supplies hero and item names and icons (feasibility R2). Resolve in domain design.
- The branch-naming and Release version-number scheme (practices evidence). Not blocking.
