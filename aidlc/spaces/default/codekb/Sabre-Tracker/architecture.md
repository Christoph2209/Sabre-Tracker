# Architecture

## Architecture Analysis

### System Overview

A single-process tkinter desktop app. One window holds a notebook with one tab per game. Each tab asks a data module for a table of matches and draws it. State is kept in memory and in small JSON files in the user's app data folder.

### Architectural Style

A layered monolith, packaged as one `.exe`:

1. **Entry**: `app.py` builds the window.
2. **UI**: `ui/tabs/*` draw; `ui/theme.py` and `ui/format.py` help them.
3. **Game data**: `games/*` fetch, convert and calculate; no window code.
4. **Shared services**: `http.py`, `settings.py`, `cache.py`.

Imports go downwards, with no cycles. One exception to a clean split: `ui/theme.py` calls `http.get_bytes` to download icons.

### Component Relationships

```mermaid
flowchart TD
    App[App] --> LT[LeagueTab]
    App --> DLT[DeadlockTab]
    App --> DT[DotaTab]
    LT --> LD[LeagueData]
    DLT --> DLD[DeadlockData]
    DT --> DD[DotaData]
    LT --> TH[Theme]
    DLT --> TH
    DT --> TH
    DLT --> SET[Settings]
    DT --> SET
    LD --> SET
    LD --> HTTP[ApiClient]
    DLD --> HTTP
    DD --> HTTP
    TH --> HTTP
    LD --> MC[MatchCache]
    DLD --> MC
    DD --> MC
    MC --> SET
    HTTP --> WEB[Game web services]
    MC --> DISK[App data folder]
    SET --> DISK
```

Text fallback: App builds the three tabs. Each tab uses its own data module and Theme. The two Steam tabs use Settings for the Steam ID, and LeagueData uses Settings for the Riot key. All three data modules and Theme use ApiClient for the web. The data modules use MatchCache, which uses Settings for the folder path and safe file writes. Format is left out of the diagram; all three tabs use it.

### Data Flow

1. Text in the search bar is checked on the main thread.
2. A worker thread loads raw JSON from the web or disk, turns it into a pandas DataFrame with one row per match, and downloads icons as Pillow images.
3. The worker hands one `_Loaded` object to the main thread with `after(0, ...)`.
4. The main thread makes Tk images, draws tiles and cards, then draws charts 50 ms later.

### Files on disk

Base folder: `%LOCALAPPDATA%\SabreTracker`, or `SABRE_TRACKER_HOME` when set (tests use this).

| File | Content | Written by |
|---|---|---|
| `settings.json` | `{"steam_account_id": <int>}` | Settings |
| `<game>/matches/<match_id>.json` | Raw match details (League, Deadlock) | MatchCache |
| `<game>/players/<account_id>.json` | Last raw game list with `saved_at` (Deadlock, Dota 2) | MatchCache |
| `.env` beside the `.exe`, or in `src/` | Riot API key | The user; the app only reads it |

### Key Design Decisions

| Decision | Effect |
|---|---|
| Network only on worker threads; Tk only on the main thread | The window stays responsive. A new lookup step belongs in the worker |
| Data functions take `get_json=` | Tests pass a fake, with no network |
| Errors are typed, and each game's `describe_error` turns them into a message and a next step | A new error type needs a branch there |
| Everything after the search box uses `account_id` | A name lookup can sit in front without changing loading, cache or statistics |
| Tabs share no state | One tab's search never disturbs another, but a Steam ID changed in one Steam tab does not appear in the other until a restart |
| Nothing Tk-related runs at import | CI can import the app without a display |

### Improvement Opportunities

- A shared base tab, or shared widgets in Theme, would let one change reach all three tabs (see `code-quality-assessment.md`).
- Card, tile and button drawing has no shared home, which makes a new look cost three edits.

## Interaction Diagrams

### Steam tab search (Deadlock; Dota 2 is the same without items)

```mermaid
sequenceDiagram
    actor User
    participant Tab as DeadlockTab (main thread)
    participant Set as Settings
    participant Work as Worker thread
    participant Data as DeadlockData
    participant Net as ApiClient
    participant Disk as MatchCache
    User->>Tab: type ID, press Search
    Tab->>Set: parse_steam_id(text)
    alt not a valid ID
        Set-->>Tab: SteamIdError
        Tab-->>User: status line warning
    else valid ID
        Tab->>Set: save_steam_id when changed
        Tab->>Work: start _load(account_id, count, warning)
        Work->>Data: load_games
        Data->>Net: match history
        alt service down or delayed
            Data->>Disk: load_player_games
        else success
            Data->>Disk: save_player_games
        end
        Work->>Data: fetch_heroes, fetch_items, load_items
        Work->>Net: download icons in parallel
        Work-->>Tab: after(0, _show_results or _show_error)
        Tab-->>User: tiles, cards, then charts
    end
```

Text fallback: the tab turns the text into an account ID on the main thread and shows a warning if it cannot. Otherwise it saves the ID, disables the button and starts a worker. The worker loads games (saved ones if the service is down), names, items and icons, then hands back a result or an error to draw.

### League search

```mermaid
sequenceDiagram
    actor User
    participant Tab as LeagueTab
    participant Data as LeagueData
    participant Riot as Riot API
    participant Disk as MatchCache
    User->>Tab: Riot ID and tag, press Search
    Tab->>Data: load_player on a worker thread
    Data->>Data: require_api_key
    Data->>Riot: account by Riot ID
    Riot-->>Data: puuid
    Data->>Riot: match IDs
    loop each match, up to 10 at once
        Data->>Disk: get(match_id)
        Data->>Riot: fetch when not cached
    end
    Data-->>Tab: DataFrame
    Tab-->>User: tiles, cards, charts
```

Text fallback: League already turns a name into an ID in the worker (`fetch_puuid`) before loading matches. It is the nearest existing pattern for a Steam name lookup, except that a Riot ID matches exactly one player.

### Mode filter (Steam tabs)

A ticked or unticked box calls `_render`, which filters the loaded table and redraws everything with no web call. `_render_token` cancels a chart drawing that is out of date.
