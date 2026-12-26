# Component Inventory

File sizes are in `code-structure.md`; function contracts are in `api-documentation.md`.

## App

- **File**: `src/sabre_tracker/app.py` (`__main__.py` calls it)
- **Does**: builds the window, the brand line (28x28 logo and name) and the game notebook; finds `icon.png` in source or in the bundle
- **Uses**: Theme, the three tabs, Pillow

## Theme

- **File**: `src/sabre_tracker/ui/theme.py`
- **Does**: holds the shared look and the helpers all tabs use
- **Uses**: ApiClient (image downloads), Pillow, tkinter

| Group | Contents |
|---|---|
| Surfaces | `PAGE` #0f1012, `SURFACE` #18191c, `RAISED` #232428, `BORDER` #2c2d32 |
| Text | `INK` #efefef, `INK_2` #9c9c9c, `WARN` #e0b341, `FONT` "Segoe UI" |
| Accent | `ACCENT` #338ced, `BUTTON` #1f6fc5, `BUTTON_HOVER` #1a5fa8 |
| Result | `GOOD` #0aac23, `BAD` #dc3c3d |
| Charts | `GRID` #303030, `AXIS` #474747, `KILLS_COLOUR` (= `ACCENT`), `DEATHS_COLOUR` #e8823d, `ASSISTS_COLOUR` #b48ef0 |
| Set-up | `apply(root)`: ttk "clam" theme; styles for `TFrame`, `TNotebook`, `Game.TNotebook` and the vertical scrollbar |
| Charts helper | `style_axes(ax, title)` |
| Widgets | `ToolTip`, `PlaceholderEntry` (`value()`, `set_value()`) |
| Images | `load_image` (worker), `photo_image` and `placeholder_image` (main thread) |
| Other | `clear(frame)` |

The surfaces are four near-black greys with little contrast between them, and there is one palette for all games. The module promises 4.5:1 contrast for `INK` and `INK_2` on `PAGE`, `SURFACE` and `RAISED`, and for white text on the button colours; new colours should keep that. Theme has no tile, card, button, spinbox or per-game accent helper.

## Format

- **File**: `src/sabre_tracker/ui/format.py`
- **Does**: `compact`, `format_duration`, `time_ago`, `kda_ratio`; pure functions
- **Uses**: nothing in the project

## DeadlockTab

- **File**: `src/sabre_tracker/ui/tabs/deadlock_tab.py`
- **Does**: Steam ID search, 4 tiles, mode filter, cards with items, charts for K/D/A, souls, items and heroes, saved-games banner
- **Uses**: DeadlockData, Settings, MatchCache, ApiClient, Theme, Format, matplotlib

## DotaTab

- **File**: `src/sabre_tracker/ui/tabs/dota_tab.py`
- **Does**: Steam ID search, 4 tiles, mode filter, cards, charts for K/D/A, GPM, XPM, last hits and heroes, saved-games banner; handles games with no result
- **Uses**: DotaData, Settings, MatchCache, ApiClient error types, Theme, Format, matplotlib

## LeagueTab

- **File**: `src/sabre_tracker/ui/tabs/league_tab.py`
- **Does**: Riot ID search, 5 equal-width tiles, cards with 7 item slots, charts for K/D, damage, CS and items, a "no Riot key" view
- **Uses**: LeagueData, Settings (`MissingApiKey`), ApiClient error types, Theme, Format, matplotlib

## DeadlockData

- **File**: `src/sabre_tracker/games/deadlock.py`
- **Does**: game list, items per game, hero and item names, statistics, error text
- **Uses**: ApiClient, MatchCache, pandas

## DotaData

- **File**: `src/sabre_tracker/games/dota.py`
- **Does**: game list, hero names, statistics that allow for missing results, error text
- **Uses**: ApiClient, MatchCache, pandas

## LeagueData

- **File**: `src/sabre_tracker/games/league.py`
- **Does**: Riot ID lookup, matches, champion and item names, statistics, error text
- **Uses**: ApiClient, Settings (Riot key), MatchCache, pandas

## ApiClient

- **File**: `src/sabre_tracker/http.py`
- **Does**: the only way to the web: shared session, timeouts, retries, typed errors
- **Uses**: requests

## Settings

- **File**: `src/sabre_tracker/settings.py`
- **Does**: parses, saves and loads the Steam ID; reads API keys from `.env` when needed; gives the data folder and safe JSON writes
- **Uses**: standard library only

## MatchCache

- **File**: `src/sabre_tracker/cache.py`
- **Does**: match details and saved game lists on disk; unsafe file names are cleaned or rejected; broken files count as missing
- **Uses**: Settings

## Build spec

- **File**: `src/SabreTracker3.spec`
- **Does**: one-file, no-console Windows `.exe`; bundles `icon.png` and uses `favicon.ico`
- **Uses**: PyInstaller

## Checks workflow

- **File**: `.github/workflows/checks.yml`
- **Does**: Black, Ruff, pytest and an app import on every push and pull request

## Test suite

- **Files**: `tests/`
- **Does**: tests the data modules, services, formatting and build set-up with saved samples

## ValorantTracker

- **File**: `src/ValorantTracker.py`
- **Does**: paused command-line script; no other component uses it
- **Uses**: requests, pandas, python-dotenv
