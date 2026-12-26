# Test Results: Steam name search and a livelier look

Run on 2026-12-26 on the developer's Windows 10 PC with the project's `.venv`. Everything passed.

## Build

| Check | Result |
|---|---|
| `"../.venv/Scripts/python.exe" -m PyInstaller --noconfirm SabreTracker3.spec`, from `src` | `Build complete!` in about 145 seconds |
| `src/dist/SabreTracker3.exe` | 114,965,920 bytes |
| Key files in the build (`find src/build src/dist -iname "*.env*"`) | None |

## Tests and style

| Command | Passed | Failed | Skipped |
|---|---|---|---|
| `.venv/Scripts/python -m pytest tests/u6 -q` (this work) | 120 | 0 | 0 |
| `.venv/Scripts/python -m pytest tests -q` (everything, including the 120) | 352 | 0 | 0 |

- `black --check src/sabre_tracker tests`: 61 files unchanged.
- `ruff check src/sabre_tracker tests`: all checks passed.
- Importing `sabre_tracker.app` works and loads none of pandas, matplotlib or requests.
- The project has no coverage percentage target, so no coverage was measured.

## The built app

The `.exe` was started with an empty temporary data folder:

- The Sabre Tracker window appeared after 5.1 seconds. That includes unpacking the single-file `.exe`, and it was one run only.
- The late libraries (pandas, NumPy, matplotlib and its Tk chart backend) were loaded inside the `.exe` by 7.1 seconds.
- The window stayed open with no error window, and its start page looked right in a picture of the window.

No search was made in the `.exe`. That is the manual smoke check in `README.md`.

## Live services

The app's own data code was run from source with the search word "test". No names were printed or kept.

| Check | Deadlock | Dota 2 |
|---|---|---|
| Name search | 20 players, all with picture addresses | 20 players, all with picture addresses |
| Game screen data, 2 games each | 12 of 12 players with K/D/A, damage, souls, score and place | 10 of 10 players with K/D/A, damage, net worth, score and place |
| The searched player is found in the game | Yes | Yes |
| Winner known (`winning_team` for Deadlock) | Yes | Yes |
| Team lead over time | Yes | No: OpenDota had no gold over time for these 2 games, and the app says so |

## Failures

None.

## Not run

- League against the live Riot service. It needs the person's key.
- A search, the graphs and the game screen inside the built `.exe`.
