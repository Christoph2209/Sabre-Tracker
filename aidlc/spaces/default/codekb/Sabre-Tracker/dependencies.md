# Dependencies: Sabre Tracker

## Internal Module Dependencies

Adjacency list (`module -> [what it imports or calls]`):

- `src/TrackerUI.py` -> [`LeagueTracker` (`get_player_stats`, `get_puuid`, `get_item_icons`, `get_item_data`, `session`; lazy `make_it_pretty` inside `preload_data`)]
- `src/LeagueTracker.py` -> [] (no internal imports)
- `src/ValorantTracker.py` -> [] (no internal imports; imported by nothing)
- PyInstaller specs -> [`src/TrackerUI.py`, `src/icon.png`, `src/favicon.ico`, `src/.env`]

```mermaid
flowchart LR
    UI[TrackerUI.py] --> LT[LeagueTracker.py]
    SPEC[PyInstaller specs] --> UI
    VT[ValorantTracker.py]
```

Text fallback: TrackerUI imports LeagueTracker; the specs package TrackerUI; ValorantTracker stands alone. No circular imports.

Shared runtime state crossing the boundary: `LeagueTracker.session` (one `requests.Session`, also used by the UI to download images) and `LeagueTracker._item_data_cache` (reached through `get_item_data`, reused by `TrackerUI.get_item_name`).

## External Package Dependencies (`requirements.txt`)

| Package | Spec | Imported by | Status |
|---|---|---|---|
| `requests` | `~=2.32.5` | all modules | used |
| `pandas` | `~=2.3.3` | `LeagueTracker`, `TrackerUI` (lazy), `ValorantTracker` | used (unused in Valorant) |
| `matplotlib` | `~=3.10.7` | `TrackerUI` | used |
| `pillow` | `~=12.0.0` | `TrackerUI` | used |
| `python-dotenv` | `~=1.1.1` | all modules (`from dotenv import load_dotenv`) | used |
| `dotenv` | `~=0.9.9` | none directly | redundant; a shim that installs python-dotenv |
| `pygsheets` | `~=2.0.6` | none | unused |

Not declared but needed: `pyinstaller` (packaging only). Standard library: `tkinter`, `os`, `sys`, `json`, `time`, `threading`, `io`, `collections`, `concurrent.futures`, `urllib.parse`.

Transitive notes: `pygsheets` pulls in the Google API client stack, the largest avoidable install cost for a CI job.

## External Service Dependencies

| Dependency | Endpoint(s) | Failure impact |
|---|---|---|
| Riot API | `americas.api.riotgames.com` account-v1, match-v5 (summoner-v4 coded but unreachable on that host) | lookup fails with a message box; 429 retried 3 times |
| CommunityDragon | champion-summary.json, items.json, icon PNGs | champion names: lookup fails (raises); items: degrade to empty list; icons: placeholder squares |
| Local disk | `%LOCALAPPDATA%/SabreTracker/matches` (falls back to the home folder when `LOCALAPPDATA` is unset) | write failure printed, match still shown |
| `src/.env` | key `riot_api_key` | missing key sends an empty `X-Riot-Token`; Riot rejects it, `get_puuid` prints the error and returns `None`, and the UI reports "Player not found" (a misleading message for a key problem) |
