# Technology Stack: Sabre Tracker

## Language and Runtime

| Item | Version | Evidence |
|---|---|---|
| Python | 3.13 in use (not pinned anywhere) | a `cpython-313` bytecode file was formerly tracked in git (`src/__pycache__/LeagueTracker.cpython-313.pyc`, now removed from tracking); no `python_requires`, `.python-version` or `pyproject.toml` |
| Platform | Windows desktop | `LOCALAPPDATA` cache path, `Segoe UI` font, `<MouseWheel>` delta/120 handling, `.ico` exe icon |

Syntax used requires Python 3.6+ (f-strings) and numeric underscores (`1_000_000`); `Image.Resampling` requires Pillow 9.1+.

## Frameworks and Libraries

| Library | Declared version | Purpose | Used in |
|---|---|---|---|
| tkinter / ttk | stdlib | GUI | `TrackerUI.py` |
| matplotlib | `~=3.10.7` | charts embedded in Tk (`backend_tkagg`) | `TrackerUI.py` |
| pandas | `~=2.3.3` | per-match DataFrame | `LeagueTracker.py`, `TrackerUI.py` (lazy), `ValorantTracker.py` (unused import) |
| requests | `~=2.32.5` | HTTP client, shared `Session` | all three modules |
| Pillow | `~=12.0.0` | image decode/resize, `ImageTk` | `TrackerUI.py` |
| python-dotenv | `~=1.1.1` | load `riot_api_key` from `.env` | all three modules |
| dotenv | `~=0.9.9` | redundant shim for python-dotenv | not imported directly |
| pygsheets | `~=2.0.6` | Google Sheets client | not imported anywhere |

## Build and Packaging

| Tool | Version | Config |
|---|---|---|
| pip | n/a | `requirements.txt` |
| PyInstaller | unpinned, not declared | `SabreTracker3.spec`, `src/SabreTracker3.spec`, `src/TrackerUI.spec` |

## External Services

| Service | Auth | Purpose |
|---|---|---|
| Riot Games API, `americas` routing | personal API key (`riot_api_key`) | account and match data |
| CommunityDragon (`raw.communitydragon.org/latest`) | none | champion names, items, icons |

## Tooling Absent

No test framework, no linter or formatter config, no type checker, no CI pipeline, no lock file, no virtual-environment spec beyond a local ignored `.venv/`.
