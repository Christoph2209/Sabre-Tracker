# Sabre Tracker
Sabre Tracker is (set to be) a Multi-Game Tracker software that will allow for you to see trends in your gameplay over
ALL of your online games. It will track W/L Record, Characters Played, Current Rank, Average K/D/A, etc.

The best part about this is that all your login information will never be shared to ME or anyone here, the software will record it
all on YOUR computer and won't ever get a single thing sent to ME or anyone else.

## What it tracks

The app is a Windows desktop window with one tab per game:

- **League of Legends** (needs a Riot API key, see below)
- **Deadlock** (no key needed)
- **Dota 2** (no key needed)

Valorant tracking is paused for now.

## Setup

1. Install Python 3.13.
2. From the project folder, create a virtual environment and install the packages:

   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements-dev.txt
   ```

## Run

From the `src` folder:

```
python -m sabre_tracker
```

## API keys

- The League tab needs a Riot API key. Put it on a line `riot_api_key=<your key>` in a file called `.env`.
- When you run from source, that file is `src/.env`. For the built app, put the `.env` file in the same folder as
  `SabreTracker3.exe`.
- Riot development keys expire every 24 hours, so get a fresh one from the Riot developer portal when League stops
  loading.
- Deadlock and Dota 2 need no key.
- Never commit or share your `.env` file. It is listed in `.gitignore` and is never bundled into the `.exe`.

## Finding a player (Deadlock and Dota 2)

Type a Steam name and press Search, then pick the right player from the list (click a row, or use the arrow keys and
Enter). You can also type a Steam friend code or a 17-digit Steam ID, which loads that player straight away. Text made
only of digits counts as an ID, so someone whose Steam name is all digits has to be found by friend code.

The app remembers the last player whose games loaded, in a settings file on your PC, and fills them in next time.

A typed name goes only to the data service of the tab you are on, and only when you press Search:
[deadlock-api.com](https://deadlock-api.com) for Deadlock, [OpenDota](https://www.opendota.com) for Dota 2. Each knows
only some Steam players, so if a name isn't found, use the friend code.

Click a game (or press Enter on it) to open its own window with everyone in it: scores, places and graphs.

For Dota 2, turn on **Expose Public Match Data** in the Dota 2
game settings, or your matches will not show up.

## Build

From the `src` folder, with the virtual environment active:

```
pyinstaller SabreTracker3.spec
```

`src/SabreTracker3.spec` is the only build file. The `.exe` lands in `src/dist/SabreTracker3.exe`. The `build/` and
`dist/` folders are never committed.

## Release

Upload `SabreTracker3.exe` by hand to a GitHub Release with a version number (for example `v3.1.0`). Never include a
`.env` file in the release. To roll back, download an earlier release, or check out its commit and build again.

## Smoke check before a release

1. Put a `.env` file with your Riot key next to the built `SabreTracker3.exe`.
2. Start the `.exe`.
3. Look up a player on each tab (League of Legends, Deadlock, Dota 2).
4. Check that the summary tiles, match cards and charts appear on each tab.

## Checks

GitHub runs these on every push and pull request, and a pull request lands only when they pass. Run them yourself from
the project folder:

```
python -m pytest tests -q
python -m black --check src/sabre_tracker tests
python -m ruff check src/sabre_tracker tests
```

Tests use saved sample responses: they need no network, no display and no API key.
