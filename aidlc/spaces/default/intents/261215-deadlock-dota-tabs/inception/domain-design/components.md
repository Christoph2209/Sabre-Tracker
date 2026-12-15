# Components: Sabre Tracker with Deadlock and Dota 2 tabs

Inputs: `requirements.md` (FR/NFR IDs), `architecture.md` and `component-inventory.md` (today's code), `team-practices.md`, and `domain-design-questions.md` (DQ1–DQ4). Decisions are recorded in `decisions.md`.

Layout (DQ1): one small package `src/sabre_tracker/`. Shared UI parts live in `ui/`, game data in `games/`, and each game's tab in `ui/tabs/`. The three tabs share only the theme and small helpers (DQ2, DQ4). Each tab builds its own tiles, cards and charts.

```yaml
components:
  - name: App
    summary: Starts the program and builds the main window with one tab per game.
    behaviour: >
      Builds the Tk window inside a function (never at import time), so every other
      module can be imported headless by tests (FR1.4). Creates the top-level game
      notebook in the order League of Legends, Deadlock, Dota 2 (FR1.1) and hands
      each tab its own frame, so a search on one tab never touches another (FR1.2).
      Applies the shared theme once at start.
    responsibilities:
      - Program entry point (also the PyInstaller entry)
      - Main window and game-tab notebook
      - The package's build and check setup - the one spec `src/SabreTracker3.spec` (FR9.1, FR9.2) and the GitHub check workflow (FR10.2)
    depends_on:
      - component: Theme
        interaction: apply ttk styles, colours and fonts to the window
        style: sync
      - component: LeagueTab
        interaction: build the League tab inside its notebook page
        style: sync
      - component: DeadlockTab
        interaction: build the Deadlock tab inside its notebook page
        style: sync
      - component: DotaTab
        interaction: build the Dota 2 tab inside its notebook page
        style: sync
    dependents: []
    external_dependencies:
      - name: tkinter / ttk
        kind: other
        purpose: desktop window toolkit
    entities: []

  - name: Theme
    summary: The one shared look plus the small helpers every tab uses the same way.
    behaviour: >
      Holds colours, fonts and the styling rules for tiles, cards and charts
      (FR1.3, DQ4), with text contrast of at least 4.5:1 and win/loss always shown
      by shape or label as well as colour (NFR7). Provides the shared helpers:
      tooltip, image download and cache (PIL images made off the main thread and
      Tk images on it), placeholder icons, and number, duration and time-ago
      formatting. It holds no game-specific data.
    responsibilities:
      - Colours, fonts, ttk styles, chart styling rules
      - Tooltip, image loading and caching, placeholder images
      - Number, duration and time-ago formatting
    depends_on:
      - component: ApiClient
        interaction: download icon images through the shared session with timeouts
        style: sync
    dependents:
      - component: App
        interaction: apply styles to the window
      - component: LeagueTab
        interaction: styling rules and helpers
      - component: DeadlockTab
        interaction: styling rules and helpers
      - component: DotaTab
        interaction: styling rules and helpers
    external_dependencies:
      - name: matplotlib
        kind: other
        purpose: chart styling defaults
      - name: Pillow
        kind: other
        purpose: image decoding and resizing
    entities: []

  - name: Settings
    summary: Saves the Steam account ID and loads optional API keys at runtime.
    behaviour: >
      Reads and writes the saved Steam account ID in
      %LOCALAPPDATA%\SabreTracker\settings.json (DQ3, FR2.1, FR2.2). Writes are
      atomic, and a missing or broken file counts as "no saved ID" (FR2.4). Loads
      API keys at runtime from a .env next to the .exe, or in src/ when running
      from source, never from inside the bundle (DQ3, FR9.4, project rules). If the
      save fails, the search still runs and the tab shows a warning.
    responsibilities:
      - Saved Steam account ID
      - Runtime API key lookup
    depends_on: []
    dependents:
      - component: DeadlockTab
        interaction: fill in and save the Steam ID
      - component: DotaTab
        interaction: fill in and save the Steam ID
      - component: LeagueData
        interaction: read the Riot API key
      - component: DeadlockData
        interaction: read the optional Deadlock API key
    external_dependencies:
      - name: local file system
        kind: other
        purpose: settings.json and .env
    entities:
      - name: UserSettings
        identifier: settings file path
        attributes: [steam_account_id]

  - name: ApiClient
    summary: The one shared way to call web services, with timeouts and polite retries.
    behaviour: >
      One requests session for the app. Every call has a timeout of 15 seconds or
      less (NFR3). HTTP 429 is retried after the Retry-After wait (or a default
      wait when none is given), at most 3 times, then a "delayed" error is raised
      (FR7.4). Network failures and non-2xx statuses raise one typed error, which
      the tabs turn into a message (FR7.1). Keys are sent as headers, never in
      URLs or logs (NFR4).
    responsibilities:
      - Shared HTTP session, timeouts, retry on 429, typed errors
    depends_on: []
    dependents:
      - component: Theme
        interaction: download images
      - component: LeagueData
        interaction: Riot and CommunityDragon calls
      - component: DeadlockData
        interaction: Deadlock API calls
      - component: DotaData
        interaction: OpenDota calls
    external_dependencies:
      - name: requests
        kind: other
        purpose: HTTP client
    entities: []

  - name: MatchCache
    summary: Keeps a local copy of each match's details, one folder per game.
    behaviour: >
      Stores match JSON under %LOCALAPPDATA%\SabreTracker\<game>\matches\<id>.json,
      so IDs from different games never collide (FR8.1). Writes go to a temp file
      and are then renamed, and a broken file is ignored and fetched again (FR8.2).
      Optional (nice to have, FR7.2): stores each player's last successful game list
      per game, so saved games can be shown when a service is down.
    responsibilities:
      - Per-game match JSON cache
      - Optional per-player last game list
    depends_on: []
    dependents:
      - component: LeagueData
        interaction: read and write League matches
      - component: DeadlockData
        interaction: read and write Deadlock match details
      - component: DotaData
        interaction: read and write Dota 2 game lists (optional)
    external_dependencies:
      - name: local file system
        kind: other
        purpose: cache folder in %LOCALAPPDATA%
    entities:
      - name: CachedMatch
        identifier: (game, match_id)
        attributes: [game, match_id, raw_json]
      - name: PlayerGameList
        identifier: (game, player_id)
        attributes: [game, player_id, match_ids, saved_at]

  - name: LeagueData
    summary: League of Legends data, moved from LeagueTracker.py into the package.
    behaviour: >
      Today's behaviour is kept: Riot ID lookup, match IDs, match details through
      MatchCache, one table row per match, and champion and item names from
      CommunityDragon (FR2.5, FR3.2, FR10.3). A match with no rune data (for
      example Arena) no longer fails the whole search; the missing fields are left
      empty.
    responsibilities:
      - Riot account and match data
      - League match table and item/champion lookups
    depends_on:
      - component: ApiClient
        interaction: Riot and CommunityDragon requests
        style: sync
      - component: MatchCache
        interaction: cached match details
        style: sync
      - component: Settings
        interaction: Riot API key
        style: sync
    dependents:
      - component: LeagueTab
        interaction: load a player's games
    external_dependencies:
      - name: Riot Games API
        kind: third-party-api
        purpose: account and match data
      - name: CommunityDragon
        kind: third-party-api
        purpose: champion and item names and icons
      - name: pandas
        kind: other
        purpose: match table
    entities:
      - name: LeagueMatch
        identifier: match_id
        attributes: [match_id, win, kills, deaths, assists, champion_id, champion, role, queue_id, minions, total_damage_dealt, items, game_duration, game_end]

  - name: DeadlockData
    summary: Deadlock data from the community Deadlock API.
    behaviour: >
      Validates the Steam ID: digits only; a 17-digit Steam64 ID is converted to
      the 32-bit account ID (FR2.3). Loads up to the requested number of games
      (1-20) from match history in one call (FR3.1, FR4.1). Item details come from
      one call per game through MatchCache, so each game is fetched once (FR4.9).
      Only shop items count (type upgrade, shopable), and ability upgrades are
      dropped (FR4.6). Item counts are made over the games that loaded and report
      "N of M" (FR4.8). Hero and item names and icons come from
      /v1/assets/heroes and /v1/assets/items, with ID and placeholder fallback.
      Builds the summary numbers, per-hero games and win rate (FR4.2, FR4.7), and
      filters by mode without new calls (FR6.2).
    responsibilities:
      - Deadlock match list, match items, hero and item assets
      - Deadlock summaries, hero stats, item counts, mode filtering
    depends_on:
      - component: ApiClient
        interaction: Deadlock API requests
        style: sync
      - component: MatchCache
        interaction: cached match details
        style: sync
      - component: Settings
        interaction: optional Deadlock API key
        style: sync
    dependents:
      - component: DeadlockTab
        interaction: load games, summaries and filtered views
    external_dependencies:
      - name: Deadlock API (api.deadlock-api.com)
        kind: third-party-api
        purpose: match history, match metadata, hero and item assets
      - name: pandas
        kind: other
        purpose: match table
    entities:
      - name: DeadlockMatch
        identifier: match_id
        attributes: [match_id, account_id, hero_id, kills, deaths, assists, net_worth, won, mode, duration_s, start_time, items, items_loaded]
        references:
          - entity: DeadlockHero
            owned_by: DeadlockData
            relationship: each match was played as one hero
      - name: DeadlockHero
        identifier: hero_id
        attributes: [hero_id, name, icon_url]
      - name: DeadlockItem
        identifier: item_id
        attributes: [item_id, name, icon_url, is_shop_item]

  - name: DotaData
    summary: Dota 2 data from OpenDota.
    behaviour: >
      Validates the Steam ID the same way as Deadlock (FR2.3). Loads 1-20 games in
      one call with K/D/A, hero, GPM, XPM, last hits, result, mode, duration and
      start time (FR3.1, FR5.1). Hero names and icons come from OpenDota's hero
      list. An empty result for a valid ID becomes a "no public matches" outcome
      (FR5.8). Builds the summaries and per-hero stats (FR5.2, FR5.6) and filters
      by mode (FR6.2). No item data (FR5.7).
    responsibilities:
      - Dota 2 match list and hero list
      - Dota 2 summaries, hero stats, mode filtering
    depends_on:
      - component: ApiClient
        interaction: OpenDota requests
        style: sync
      - component: MatchCache
        interaction: optional saved game list
        style: sync
    dependents:
      - component: DotaTab
        interaction: load games, summaries and filtered views
    external_dependencies:
      - name: OpenDota API (api.opendota.com)
        kind: third-party-api
        purpose: player matches and heroes
      - name: pandas
        kind: other
        purpose: match table
    entities:
      - name: DotaMatch
        identifier: match_id
        attributes: [match_id, hero_id, kills, deaths, assists, gold_per_min, xp_per_min, last_hits, won, mode, duration_s, start_time]
        references:
          - entity: DotaHero
            owned_by: DotaData
            relationship: each match was played as one hero
      - name: DotaHero
        identifier: hero_id
        attributes: [hero_id, name, icon_url]

  - name: LeagueTab
    summary: The League of Legends tab, rebuilt in the new look.
    behaviour: >
      Riot ID, tagline and 1-100 game search (FR2.5, FR3.2). Shows every stat it
      shows today: win rate, KDA, CS per minute, damage per game and most played
      tiles; match cards; K/D, damage, CS and most-bought item charts, styled by
      Theme (FR1.3). Network work runs off the main thread (NFR1). Search is
      disabled while running (FR7.5). Separate loading, empty and error views
      (FR7.3).
    responsibilities:
      - League search bar, tiles, cards, charts
    depends_on:
      - component: Theme
        interaction: styling rules and helpers
        style: sync
      - component: LeagueData
        interaction: load games on a background thread
        style: async
    dependents:
      - component: App
        interaction: placed in the League notebook page
    external_dependencies: []
    entities: []

  - name: DeadlockTab
    summary: The Deadlock tab.
    behaviour: >
      Steam ID box filled in from Settings, saved when a new ID is searched
      (FR2.1, FR2.2, FR2.4), plus a 1-20 game count (FR3.1). Tiles: win rate with
      W/L bar, KDA, souls per game, most played hero with win rate (FR4.2). Cards
      with hero, result, mode, duration, time ago, K/D/A, souls and items, or "no
      item data" (FR4.3, FR4.8). Charts: K/D/A trend, souls trend, most-bought
      items with an "N of M games" note, and a hero win-rate tab (FR4.4-FR4.7). A
      mode filter recalculates everything and shows "No games in the selected
      modes" when empty (FR6). Messages for service down, delayed and no games,
      shown on this tab only (FR7). Search is disabled while running.
    responsibilities:
      - Deadlock search bar, mode filter, tiles, cards, charts
    depends_on:
      - component: Theme
        interaction: styling rules and helpers
        style: sync
      - component: Settings
        interaction: saved Steam ID
        style: sync
      - component: DeadlockData
        interaction: load games on a background thread; filter
        style: async
    dependents:
      - component: App
        interaction: placed in the Deadlock notebook page
    external_dependencies: []
    entities: []

  - name: DotaTab
    summary: The Dota 2 tab.
    behaviour: >
      Same Steam ID box and 1-20 game count as Deadlock (FR2.1-FR2.4, FR3.1).
      Tiles: win rate with W/L bar, KDA, average GPM, most played hero with win
      rate (FR5.2). Cards with hero, result, mode, duration, time ago, K/D/A,
      GPM/XPM and last hits (FR5.3). Charts: K/D/A trend, a GPM/XPM chart, a
      last-hits chart (one measure per axis), and a hero win-rate tab
      (FR5.4-FR5.6). No item chart (FR5.7). A mode filter (FR6), and a "no public
      matches, turn on Expose Public Match Data" message (FR5.8). Errors shown on
      this tab only (FR7).
    responsibilities:
      - Dota 2 search bar, mode filter, tiles, cards, charts
    depends_on:
      - component: Theme
        interaction: styling rules and helpers
        style: sync
      - component: Settings
        interaction: saved Steam ID
        style: sync
      - component: DotaData
        interaction: load games on a background thread; filter
        style: async
    dependents:
      - component: App
        interaction: placed in the Dota 2 notebook page
    external_dependencies: []
    entities: []
```

## Component Diagram

```mermaid
graph TD
    App -->|styles| Theme
    App -->|builds| LeagueTab
    App -->|builds| DeadlockTab
    App -->|builds| DotaTab
    LeagueTab -->|styling, helpers| Theme
    DeadlockTab -->|styling, helpers| Theme
    DotaTab -->|styling, helpers| Theme
    DeadlockTab -->|Steam ID| Settings
    DotaTab -->|Steam ID| Settings
    LeagueTab -->|load games, background| LeagueData
    DeadlockTab -->|load games, background| DeadlockData
    DotaTab -->|load games, background| DotaData
    Theme -->|images| ApiClient
    LeagueData --> ApiClient
    DeadlockData --> ApiClient
    DotaData --> ApiClient
    LeagueData --> MatchCache
    DeadlockData --> MatchCache
    DotaData -->|optional| MatchCache
    LeagueData -->|Riot key| Settings
    DeadlockData -->|optional key| Settings
```

Text fallback: App styles the window with Theme and builds the three tabs. Each tab uses Theme for styling and helpers and loads data from its own game data component on a background thread. The Deadlock and Dota 2 tabs read and save the Steam ID through Settings. All three data components call the web through ApiClient and cache through MatchCache (Dota 2 only for the optional saved game list). LeagueData and DeadlockData read keys from Settings. Theme downloads images through ApiClient.

## Component Summary

| Component | Purpose | Depends On | Dependents | Entities Owned |
|---|---|---|---|---|
| App | Entry point; window with one tab per game | Theme, LeagueTab, DeadlockTab, DotaTab | — | — |
| Theme | Shared look plus tooltip, image and formatting helpers | ApiClient | App, LeagueTab, DeadlockTab, DotaTab | — |
| Settings | Saved Steam ID; runtime API keys | — | DeadlockTab, DotaTab, LeagueData, DeadlockData | UserSettings |
| ApiClient | Shared HTTP session, timeouts, 429 retry, typed errors | — | Theme, LeagueData, DeadlockData, DotaData | — |
| MatchCache | Per-game match cache; optional saved game lists | — | LeagueData, DeadlockData, DotaData | CachedMatch, PlayerGameList |
| LeagueData | Riot data and League match table | ApiClient, MatchCache, Settings | LeagueTab | LeagueMatch |
| DeadlockData | Deadlock matches, items, heroes, stats, filtering | ApiClient, MatchCache, Settings | DeadlockTab | DeadlockMatch, DeadlockHero, DeadlockItem |
| DotaData | Dota 2 matches, heroes, stats, filtering | ApiClient, MatchCache | DotaTab | DotaMatch, DotaHero |
| LeagueTab | League tab UI | Theme, LeagueData | App | — |
| DeadlockTab | Deadlock tab UI | Theme, Settings, DeadlockData | App | — |
| DotaTab | Dota 2 tab UI | Theme, Settings, DotaData | App | — |

## Entity Ownership

| Entity | Owning Component | Identifier | Attributes | References |
|---|---|---|---|---|
| UserSettings | Settings | settings file path | steam_account_id | — |
| CachedMatch | MatchCache | (game, match_id) | game, match_id, raw_json | — |
| PlayerGameList | MatchCache | (game, player_id) | game, player_id, match_ids, saved_at | — |
| LeagueMatch | LeagueData | match_id | match_id, win, kills, deaths, assists, champion_id, champion, role, queue_id, minions, total_damage_dealt, items, game_duration, game_end | — |
| DeadlockMatch | DeadlockData | match_id | match_id, account_id, hero_id, kills, deaths, assists, net_worth, won, mode, duration_s, start_time, items, items_loaded | DeadlockHero (same component) |
| DeadlockHero | DeadlockData | hero_id | hero_id, name, icon_url | — |
| DeadlockItem | DeadlockData | item_id | item_id, name, icon_url, is_shop_item | — |
| DotaMatch | DotaData | match_id | match_id, hero_id, kills, deaths, assists, gold_per_min, xp_per_min, last_hits, won, mode, duration_s, start_time | DotaHero (same component) |
| DotaHero | DotaData | hero_id | hero_id, name, icon_url | — |

## External Dependencies

| Component | Dependency | Kind | Purpose |
|---|---|---|---|
| App | tkinter / ttk | other | Desktop window toolkit |
| Theme | matplotlib | other | Chart styling defaults |
| Theme | Pillow | other | Image decoding and resizing |
| Settings | local file system | other | settings.json and .env |
| ApiClient | requests | other | HTTP client |
| MatchCache | local file system | other | Cache folder in %LOCALAPPDATA% |
| LeagueData | Riot Games API | third-party-api | Account and match data |
| LeagueData | CommunityDragon | third-party-api | Champion and item names and icons |
| LeagueData, DeadlockData, DotaData | pandas | other | Match tables |
| DeadlockData | Deadlock API (api.deadlock-api.com) | third-party-api | Match history, match metadata, hero and item assets |
| DotaData | OpenDota API (api.opendota.com) | third-party-api | Player matches and heroes |

## Rationale

| Component | Why it is a separate building block |
|---|---|
| App | Distinct lifecycle: the only code that runs at start. Keeping window construction here makes everything else importable headless (FR1.4). |
| Theme | Distinct concern: the one shared look (FR1.3) and helpers every tab needs identically (DQ4). It changes when the design changes, not when a game changes. |
| Settings | Distinct data ownership: the saved Steam ID and runtime keys. It has security rules of its own (never bundled keys). |
| ApiClient | Distinct concern: timeouts, retries and error typing shared by three services (NFR3, FR7.4). One place to get these right. |
| MatchCache | Distinct data ownership and change rate: on-disk layout and atomic writes, the same for every game (FR8). |
| LeagueData / DeadlockData / DotaData | Distinct external system and data model per game; each changes when its service changes. Pure functions here (summaries, filters, item counts) are the main test targets. |
| LeagueTab / DeadlockTab / DotaTab | DQ2: each game's tab is built separately and shares only the theme and helpers. Each changes with its game's screen. |

### Decomposition options considered

- Option A, one shared game tab that games plug into: least code and most consistent, but every game must fit one shape. Reversible with effort.
- Option B, shared tile, card and chart builders: medium sharing.
- **Option C (chosen, DQ2), separate tabs sharing only the theme and helpers (DQ4)**: each tab is free to differ, at the cost of some repeated layout code. Very reversible: shared builders can be pulled out later.

Alternatives Rejected: A and B (see ADR-002). Flat files and folder-per-game layouts (see ADR-001).

Build and checks: the spec and the GitHub check workflow are not runtime code, so they are listed under App, which they package and check (FR9.1, FR9.2, FR10.2). Key handling in the build is Settings (FR9.3, FR9.4). Tests sit beside each data component (FR10.1, FR10.3). Units Generation may still plan the build and CI work as a unit of its own.
