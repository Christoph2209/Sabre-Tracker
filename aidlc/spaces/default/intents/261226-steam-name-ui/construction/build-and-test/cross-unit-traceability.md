# Requirement Coverage

**Verdict: pass.** All 33 traced requirements are built, and none is uncovered. This work has no separate Units; everything was built in Code Generation. Paths are under `src/sabre_tracker/` unless they start with `tests` or name the README.

| Requirement | File |
|---|---|
| FR1.1, FR1.6 | `ui/tabs/base.py` |
| FR1.2 | `players.py` |
| FR1.3 | `games/deadlock.py` (and `games/dota.py`) |
| FR1.4, FR1.5 | `ui/widgets.py` |
| FR1.7 | `settings.py` |
| FR2.1, FR2.2, FR2.4 | `players.py` |
| FR2.3 | `ui/theme.py` |
| FR3.1, FR3.5 | `ui/theme.py` |
| FR3.2, FR3.3 | `ui/widgets.py` |
| FR3.4 | `ui/charts.py` |
| FR4.1 | `ui/widgets.py` |
| FR4.2, FR4.4 | `ui/tabs/base.py` |
| FR4.3 | `ui/tabs/league_tab.py` |
| FR5.1 | `ui/widgets.py` |
| FR5.2 | `ui/theme.py` |
| FR6.1, FR6.2, FR6.3 | `ui/widgets.py` |
| FR7.1 | `ui/tabs/base.py` |
| FR7.2 | `players.py` |
| FR7.3 | `ui/widgets.py` |
| NFR1 | `ui/tabs/base.py` |
| NFR2 | `tests/u6/test_theme.py` |
| NFR3 | `tests/u6/test_tabs.py`, and the unchanged tests in `tests/u1` to `tests/u5` |
| NFR4 | `tests/u6/test_player_search.py` |
| NFR5 | `README.md` |

## Added during the build

These requirements are written only in the code generation plan, so the automatic check does not cover them. They were matched by hand from the code generation report.

| Requirement | File |
|---|---|
| FR8.1 | `ui/charts.py` |
| FR8.2 | `ui/theme.py` |
| FR8.3 | `ui/backdrop.py` |
| FR9.1, FR9.2, FR9.4 | `ui/game_window.py` |
| FR9.3 | `games/lobby.py` |
| FR9.5 | `tests/u6/test_game_lobbies.py` |
| FR10.1, FR10.4 | `tests/u6/test_faster_start.py` |
| FR10.2 | `libraries.py` |
| FR10.3 | The unchanged tests in `tests/u1` to `tests/u5` |
