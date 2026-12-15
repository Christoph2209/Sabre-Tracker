# Architecture Decision Records: Domain Design

Date: 2026-12-15. Status of all: Accepted at the Domain Design gate (pending approval).

## ADR-001: One small Python package for all games

- **Context**: today the app is two flat scripts, and the window is built at import time (`architecture.md`). Three games, tests that run on GitHub without a display (FR1.4, NFR5), and a shared theme need clear homes.
- **Decision**: create `src/sabre_tracker/` with `app.py`, `ui/` (theme and helpers, plus `tabs/` with one module per game tab), `games/` (`league.py`, `deadlock.py`, `dota.py`), plus `settings.py`, `http.py` (ApiClient) and `cache.py` (MatchCache). `LeagueTracker.py` and `TrackerUI.py` move into it. `ValorantTracker.py` stays where it is, untouched (DQ1).
- **Consequences**: + tests import data modules without a window; + each game is one obvious place; − a one-time move of the League code; − the PyInstaller spec and run command change (README covers it, FR9.3).
- **Alternatives Rejected**: flat files in `src/` (closest to today, but the shared code has no clear home and imports stay fragile); one folder per game (would duplicate the shared HTTP, cache and settings code).

## ADR-002: Tabs are built separately and share only the theme and small helpers

- **Context**: all three tabs must share one look (FR1.3), but the person chose not to share tab layouts (DQ2) and asked that the theme include styling rules plus tooltip, image and formatting helpers (DQ4).
- **Decision**: `Theme` holds colours, fonts, tile, card and chart styling rules and the shared helpers. `LeagueTab`, `DeadlockTab` and `DotaTab` each build their own tiles, cards and charts.
- **Consequences**: + each tab can differ freely (Deadlock items, Dota 2 GPM/XPM); + simple to follow for a learning project; − some repeated layout code across tabs; − consistency relies on the shared styling rules being used.
- **Alternatives Rejected**: one shared game-tab that games plug into (least code, but forces one shape on every game); shared tile, card and chart builders (middle ground, not chosen).

## ADR-003: Steam ID in the app data folder, API keys in a .env next to the .exe

- **Context**: the Steam ID is saved once and changed by searching (FR2.1, FR2.2). Project rules forbid bundling keys and require reading them at runtime.
- **Decision**: `Settings` stores the Steam ID in `%LOCALAPPDATA%\SabreTracker\settings.json`. It reads API keys from a `.env` next to the `.exe` (or in `src/` when run from source) at runtime (DQ3). The spec stops bundling `.env` (FR9.2).
- **Consequences**: + the Steam ID survives rebuilding or moving the `.exe`; + no key in the bundle; − two places to know about (the README explains both); − a missing `.env` must show a clear "no Riot key" message instead of failing.
- **Security**: keys go only in request headers, never in URLs or logs (NFR4). Settings writes are atomic.
- **Alternatives Rejected**: everything next to the `.exe` (the Steam ID is lost when a new version is downloaded to a new folder); everything in the app data folder (keys hidden away, harder to set up from the README).

## ADR-004: One shared ApiClient and a per-game MatchCache

- **Context**: three services need the same timeouts, 429 handling and error messages (NFR3, FR7.1, FR7.4). Match IDs from different games could collide in today's single cache folder (`architecture.md`, FR8.1).
- **Decision**: one `ApiClient` (shared session, timeout of 15 seconds or less, Retry-After wait or a default wait, at most 3 retries, one typed error). One `MatchCache` with a folder per game, atomic writes, and broken files ignored (FR8.2). The optional saved game list per player (FR7.2) lives in `MatchCache` too.
- **Consequences**: + one place to test network failure handling; + no cross-game collisions; − existing League cache files in the old folder are not reused (they are re-downloaded once).
- **Alternatives Rejected**: each game module owning its own session and cache (duplicated retry logic, inconsistent errors); moving the old League cache files (not worth the risk for a personal cache).

## ADR-005: Deadlock names and icons come from the Deadlock API's assets endpoints

- **Context**: feasibility risk R2. `assets.deadlock-api.com` no longer resolves (checked 2026-12-15), but `api.deadlock-api.com/v1/assets/heroes` and `/v1/assets/items` returned 65 heroes and 782 items, with names and icon URLs. Shop items are `type: upgrade` with `shopable: true`.
- **Decision**: `DeadlockData` loads hero and item assets from those endpoints once per run. It counts only shop items toward most-bought (FR4.6). When an asset is missing, it falls back to the ID and a placeholder icon.
- **Consequences**: + one provider for all Deadlock data; + ability upgrades are excluded by data, not by guesswork; − depends on a community service (feasibility R1), mitigated by the fallback.
- **Alternatives Rejected**: a hand-made name table in the repo (goes stale every patch); wiki scraping (fragile, unclear terms).

## ADR-006: Data modules hold the stats logic as pure functions; tabs only draw

- **Context**: tests must run without network or display (team testing posture, NFR5). The mode filter must recalculate everything without new calls (FR6.2).
- **Decision**: each game data component turns raw responses into a pandas table, and offers pure functions for summaries, per-hero stats, item counts and mode filtering. Tabs call these functions and only draw.
- **Consequences**: + most logic is testable with saved sample responses; + the filter is instant; − tabs must not compute stats themselves (a review point in code generation).
- **Alternatives Rejected**: computing stats inside the tab code (hard to test, duplicated per chart).

## ADR-007: The window is built in a function, not at import time

- **Context**: `TrackerUI.py` builds the whole window at import time, so nothing can be imported in tests (`architecture.md`).
- **Decision**: `App` builds the window in `main()`. No other module creates Tk objects at import time.
- **Consequences**: + headless imports for tests and CI (FR1.4); + each tab can be built inside its own notebook page; − the League UI code has to be reorganised (allowed: RQ6 and RQ9 chose a redesign).
- **Alternatives Rejected**: keeping module-level construction and testing only the data modules (still breaks any test that imports a UI helper).
