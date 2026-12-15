# Architecture: Sabre Tracker

## Architecture Analysis

### System Overview

A two-module Python desktop application. `src/TrackerUI.py` is both the entry point and the whole presentation layer (tkinter + embedded matplotlib). `src/LeagueTracker.py` is the League of Legends data layer: it calls the Riot API and CommunityDragon over one shared `requests.Session`, caches matches on disk, and turns each match into a one-row pandas DataFrame. `src/ValorantTracker.py` is a standalone prototype imported by nothing. PyInstaller `.spec` files package the UI as a Windows executable.

### Architectural Style

**Monolithic desktop client, two-layer (UI over data module), script-style.** Evidence:
- No package structure: `src/` holds flat scripts with no `__init__.py`; `TrackerUI.py` imports `LeagueTracker` by bare module name.
- The UI is built at module import time (`root = tk.Tk()` at line 709 through `root.mainloop()` at line 856) with every widget held in a module global.
- Concurrency is thread-based: the UI starts a daemon thread per search and hands results back to the Tk main loop with `root.after(0, ...)`; the data module fans match downloads out over a `ThreadPoolExecutor(max_workers=10)`; image prefetch uses a 16-worker pool.
- Persistence is a file cache only (one JSON file per match id under `%LOCALAPPDATA%/SabreTracker/matches`), plus in-memory dict caches.

### Component Relationships

```mermaid
flowchart LR
    User([Player]) --> UI[TrackerUI.py<br/>tkinter window, charts, tiles, cards]
    UI -->|get_puuid, get_player_stats,<br/>get_item_icons, get_item_data, session| LT[LeagueTracker.py<br/>Riot + CommunityDragon client,<br/>match processing]
    UI -->|icon images via shared session| CD[(CommunityDragon CDN)]
    LT -->|X-Riot-Token header| RIOT[(Riot API<br/>americas.api.riotgames.com)]
    LT -->|champion-summary.json, items.json| CD
    LT <-->|read/write match JSON| CACHE[(Disk cache<br/>LOCALAPPDATA/SabreTracker/matches)]
    ENV[(src/.env<br/>riot_api_key)] -.->|load_dotenv| LT
    ENV -.->|load_dotenv| UI
    VT[ValorantTracker.py<br/>prototype, unwired] -->|api_key query param| RIOT
    SPEC[PyInstaller .spec files] -.->|package| UI
```

Text fallback: the player uses `TrackerUI.py`. `TrackerUI.py` calls `LeagueTracker.py` (puuid lookup, stats, item icons, item data, shared session) and downloads icon images from CommunityDragon. `LeagueTracker.py` calls the Riot API with the key in the `X-Riot-Token` header, fetches champion and item JSON from CommunityDragon, and reads/writes match JSON in the disk cache. Both modules load `riot_api_key` from `src/.env`. `ValorantTracker.py` calls the Riot API on its own and is used by nothing. The `.spec` files package `TrackerUI.py`.

### Data Flow

1. The user types Riot ID, tagline and game count and presses Search (`fetch_data`).
2. A background thread checks the in-memory `player_cache` (key `name#tag_count`); on a miss it resolves the puuid, gets the last N match ids, downloads each match (disk cache first), and builds a DataFrame with one row per match (`process_match_json`), keeping `champion_id` and mapping `champion` to a name (`make_it_pretty`).
3. The same thread prefetches all item and champion icons and the item-name map so the main thread never blocks.
4. `root.after(0, display_results)` hands the DataFrame to the main thread, which builds the five summary tiles, one card per match, and (50 ms later) the four charts.

### Key Design Decisions

- **Key in a header, not the URL** (`_riot_get`): keeps the Riot key out of logs; the Valorant prototype predates this and still uses the query string.
- **Disk cache for immutable matches**: repeat lookups only re-fetch the match-id list.
- **Prefetch off the main thread**: `pil_image_cache` (PIL, thread-safe use) is filled in the background and converted to `ImageTk.PhotoImage` on the main thread (`image_cache`), because Tk objects must stay on the main thread.
- **DataFrame as the UI contract**: every UI builder reads columns by name (`win`, `kills`, `deaths`, `assists`, `minions`, `total_damage_dealt`, `champion`, `champion_id`, `item0..item6`, `game_duration`, `game_end`, `role`, `queue_id`). This is the implicit interface a new game module must satisfy if it reuses these builders.
- **One theme, defined as constants** (`PAGE`, `SURFACE`, `RAISED`, `INK`, `ACCENT`, `GOOD`, `BAD`, `FONT`, ...) at the top of `TrackerUI.py`.

### Improvement Opportunities

- Move window construction into a function or class so the module can be imported headless (tests, CI) and so several game views can exist side by side.
- Separate generic UI building blocks (theme, `stat_tile`, `win_loss_bar`, `create_trend_chart`, `ToolTip`, image helpers) from League-specific builders and constants.
- Introduce a top-level per-game `ttk.Notebook` (one tab per game), each tab owning its own search bar, summary, card list and chart notebook.
- Give each game its own cache subfolder so match ids from different games cannot collide.
- Stop bundling `.env` into the executable.

## Interaction Diagrams

### Stats lookup (League of Legends)

```mermaid
sequenceDiagram
    actor User
    participant UI as TrackerUI (main thread)
    participant W as fetch_thread (daemon)
    participant LT as LeagueTracker
    participant Disk as Match cache (disk)
    participant Riot as Riot API (americas)
    participant CD as CommunityDragon

    User->>UI: Enter Riot ID, tag, game count, press Search
    UI->>UI: validate inputs, set_loading(True)
    UI->>W: start thread
    alt player_cache hit
        W->>W: reuse cached DataFrame
    else miss
        W->>LT: get_puuid(gameName, tagLine)
        LT->>Riot: GET riot/account/v1/accounts/by-riot-id/{name}/{tag}
        Riot-->>LT: puuid (or error -> None)
        W->>LT: get_player_stats(puuid, match_count)
        LT->>Riot: GET lol/match/v5/matches/by-puuid/{puuid}/ids
        Riot-->>LT: match ids
        par up to 10 workers
            LT->>Disk: read {matchId}.json
            alt not cached
                LT->>Riot: GET lol/match/v5/matches/{matchId} (429 -> wait Retry-After, retry x3)
                Riot-->>LT: match JSON
                LT->>Disk: write {matchId}.json (tmp + replace)
            end
        end
        LT->>LT: process_match_json per match, concat
        LT->>CD: GET champion-summary.json (once)
        LT-->>W: DataFrame (one row per match)
    end
    W->>LT: get_item_icons(row) per match
    LT->>CD: GET items.json (once)
    W->>CD: prefetch item and champion icons (16 workers)
    W->>UI: root.after(0, display_results)
    UI->>UI: build_summary, create_match_card x N
    UI->>UI: after 50 ms: K/D, damage, CS, items charts
    UI-->>User: tiles, cards, charts
```

Text fallback: Search validates input and starts a daemon thread. The thread reuses a cached DataFrame or resolves the puuid via account-v1, lists match ids via match-v5, loads each match from the disk cache or downloads it (10 parallel workers, 429 retries) and caches it, converts each to a DataFrame row, and maps champion ids to names via CommunityDragon. It then prefetches item and champion icons and the item list, and posts `display_results` back to the main thread, which draws the tiles and cards and, 50 ms later, the four charts. Errors at any step are shown in a message box and the Search button is re-enabled.

### Startup

```mermaid
flowchart TD
    A[python src/TrackerUI.py] --> B[import LeagueTracker: load_dotenv, create session]
    B --> C[build Tk window and widgets at module level]
    C --> D[preload_data thread: items.json + champion-summary.json]
    C --> E[root.mainloop]
```

Text fallback: running `TrackerUI.py` imports `LeagueTracker` (loads `.env`, creates the shared session), builds the whole window at module level, starts a background preload of the item and champion data, then enters the Tk main loop.
