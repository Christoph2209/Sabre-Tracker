# Code Summary: Steam name search and a livelier look

All 28 plan steps are built.

## What was built

- **Steam name search** in the Deadlock and Dota 2 tabs: type a name, pick the player from a list, see their games. Friend codes and 17-digit IDs still load at once.
- **A theme per game**, with a gradient header, a faint pattern behind the page, rounded cards with a win/loss glow, bigger art, a player banner with the current streak, hover effects, tiles that count up and a loading ring.
- **Graphs that draw themselves in** when opened.
- **A game screen**: click a match card, or press Enter on it, to open that game in its own window. It shows everyone in the game by team, a score out of 10, places, an MVP badge, and graphs for damage, gold or souls, team lead, and you against the lobby.
- **A faster start**: the window appears first, and the heavy libraries load in the background.
- **Three bug fixes**: a failed search clears the old player, a player is saved only after their games load, and the mouse wheel works everywhere over the match list.

## Files

| File | Change |
|---|---|
| `src/sabre_tracker/players.py` | New. ID or name, reading search replies, messages, saving after a successful load |
| `src/sabre_tracker/libraries.py` | New. Loads pandas, matplotlib and requests after the window is up (FR10) |
| `src/sabre_tracker/games/lobby.py` | New. Everyone in one game, in one shape for all games, with scores and places (FR9.3) |
| `src/sabre_tracker/ui/game_window.py` | New. The game screen (FR9) |
| `src/sabre_tracker/ui/widgets.py` | New. Header, buttons, cards, tiles, banner, player list, scrolling |
| `src/sabre_tracker/ui/charts.py` | New. The charts, shared by all tabs, with the draw-in (FR8.1) |
| `src/sabre_tracker/ui/backdrop.py` | New. The pattern behind each page (FR8.3) |
| `src/sabre_tracker/ui/tabs/base.py` | New. What the tabs do the same way |
| `src/sabre_tracker/ui/tabs/deadlock_tab.py`, `dota_tab.py`, `league_tab.py` | Rewritten to hold only what differs per game |
| `src/sabre_tracker/ui/theme.py` | Colours per game, the drawn shapes and the glow (FR8.2) |
| `src/sabre_tracker/ui/format.py` | Streak and count-up helpers |
| `src/sabre_tracker/settings.py` | Remembers the player's name and picture address with the ID |
| `src/sabre_tracker/games/deadlock.py`, `dota.py`, `league.py` | `fetch_lobby` for each game; `search_players` for Deadlock and Dota 2; pandas loads late |
| `src/sabre_tracker/cache.py`, `http.py` | Changes that support the lobby data and the late loading |
| `src/sabre_tracker/app.py` | Brand line with the game tabs; starts the background load |
| `README.md` | How to find a player, where a typed name is sent, and clicking a game |
| `tests/u6/`, `tests/fixtures/deadlock_steam_search.json`, `dota_search.json` | New tests and sample replies |

## Key decisions

- Shapes are drawn with Pillow on tkinter canvases, so there is no new package, bundled file or build change.
- A chart is drawn when its page is first opened, not all at once, so results appear sooner.
- Names and picture addresses from the services are treated as untrusted: names are cleaned and shortened, and pictures load only from `https`.
- Lobby data is saved once per match. Dota 2 saves only the fields used, and League saves only gold from Riot's timeline.

## Tests

- 352 tests pass: the 232 existing ones, unchanged, and 120 new ones. Black and Ruff pass, and the app imports without loading requests, pandas or matplotlib.
- The real window was run on made-up data with no network, with no window errors. Pictures are in `screenshots/`. The longest pause was 0.31 seconds, while 100 League cards were drawn.

## Start-up time (FR10)

Command: `.venv/Scripts/python .window_check/start_time.py`, a temporary script removed afterwards. Each figure is the median of 11 repeat starts, from launching Python until the window is drawn. The script waits 2 seconds before each start.

| Run | Code | Before | After | After / before |
|---|---|---|---|---|
| 1 | pandas and matplotlib late | 1.307 s | 0.642 s | 0.49 |
| 2 | same | 1.311 s | 0.671 s | 0.51 (missed) |
| 3 | requests late too | 1.313 s | 0.617 s | 0.47 |
| 4 | same | 1.229 s | 0.535 s | 0.44 |
| 5 | final code | 1.276 s | 0.567 s | 0.44 (target met) |

- "Before" was reproduced by loading the libraries first in the current code. It was not measured on the old version.
- An earlier version of the script gave 1.220 s before and 1.587 s after. That run was discarded because this PC adds about 1 second to every second back-to-back Python launch, even with no app code.
- A first start after a reboot was not measured.

## Not run here

- The finished search and game screens against the live services. The shape of OpenDota's `net_worth` and Deadlock's `winning_team` in match data is not confirmed.
- The built `.exe`, including whether PyInstaller finds the libraries that now load late. Build and Test covers it.
- The League tab with a real Riot key.

## Deviations from the plan

- Files the plan did not name: `ui/tabs/base.py`, which avoids repeating code in three tabs, and `libraries.py`, which holds the late loading. `http.py` was also changed.
- `requests` also loads late. Without that, the start-up target was met in one run and missed in the next.
- A chart's average is now in its legend, because the label on the line could cover a point.
- No test in `tests/u1` to `tests/u5` needed changing (Step 16). The glow test in `tests/u6/test_theme.py` was updated, as Step 20 asks.

## Known limits

- Deadlock's data has no player names or medals, Riot's match data has no medals, and Arena has no team lead. The game screen says so.
- A Dota 2 match OpenDota has not read in full has no lead graph. It is saved that way and not asked for again, so the graph will not appear later.
- Saved games appear when a service is unreachable or busy, as before. When it answers with an error such as HTTP 503, the tab shows that error instead.
- Some older pictures in `screenshots/` still show the look before the pattern and stronger glow.
- `.gitignore` gained a `.window_check/` line during the build. The developer did not add it. That folder is gone, so the line is not needed.
