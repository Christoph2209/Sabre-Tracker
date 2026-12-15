# Domain Design Questions

Settled before asking: Deadlock hero and item names and icons come from `api.deadlock-api.com/v1/assets/heroes` and `/v1/assets/items` (checked live 2026-12-15: 65 heroes, 782 items; shop items are `type: upgrade` with `shopable: true`, so ability upgrades can be filtered out). This closes feasibility risk R2.

## Q1. [Architect] How should the code be laid out as it grows to three games?

A. A small package: `src/sabre_tracker/` with `ui/` (shared tiles, cards, charts, theme) and `games/league.py`, `games/deadlock.py`, `games/dota.py`, plus one `app.py` that builds the window
B. Keep flat files in `src/`: `TrackerUI.py`, `LeagueTracker.py`, plus `DeadlockTracker.py`, `DotaTracker.py` and one `ui_common.py`
C. One folder per game, each with its own data and UI code (`league/`, `deadlock/`, `dota/`) and a small shared folder
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q2. [Architect] How much should the three game tabs share?

A. One shared "game tab" that every game plugs into: each game only supplies how to fetch games and which tiles, card fields and charts it shows
B. Shared building blocks only (tiles, cards, charts, theme); each game writes its own tab layout
C. Nothing shared beyond the theme; each tab is built separately
D. Not yet defined
X. Other (please specify)

[Answer]: C

## Q3. [Architect] Where should the app keep your saved Steam ID and any optional API keys?

Project rule: keys are read at runtime from a file next to the `.exe` or from the user's own settings, never bundled.

A. One settings file in the app's data folder (`%LOCALAPPDATA%\SabreTracker\settings.json`) for the Steam ID; API keys in a `.env` next to the `.exe` (or in `src/` when running from source)
B. Everything (Steam ID and keys) in one file next to the `.exe`
C. Everything in the app's data folder
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q4. [Architect] You chose to share only the theme between tabs. The theme can hold more than colours and fonts. Which of these should it include?

The requirements ask for one shared look on all three tabs (FR1.3).

A. Colours, fonts and the styling rules for tiles, cards and charts (how they look); each tab builds its own tiles, cards and charts using those rules
B. A, plus small shared helpers that every tab will need the same way (tooltip, image loading, number and time formatting); each tab still builds its own tiles, cards and charts
C. Only colours and fonts; each tab styles everything itself
D. Not yet defined
X. Other (please specify)

[Answer]: B
