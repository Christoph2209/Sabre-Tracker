# Build Instructions: Sabre Tracker (Deadlock and Dota 2 tabs)

Sabre Tracker is a Windows desktop app, written in Python 3.13 with tkinter, in the package `src/sabre_tracker/`. It has no server or cloud parts, and no infrastructure-as-code. Building it means two things: setting up the Python environment, and making the `.exe` with PyInstaller from the one spec file, `src/SabreTracker3.spec`.

## 1. Prerequisites

- Windows 10 or 11 (NFR8).
- Python 3.13, the version the project's `.venv` uses (`requires-python = ">=3.13"` in `pyproject.toml`).
- Git, to check out the branch.

## 2. Install dependencies

Run these from the workspace root:

```
python -m venv .venv
".venv/Scripts/python.exe" -m pip install -r requirements-dev.txt
```

- `requirements-dev.txt` pulls in `requirements.txt`: requests, pandas, pillow, matplotlib, and python-dotenv (python-dotenv is only for the paused `ValorantTracker.py`).
- It then adds pytest, black, ruff and pyinstaller.

## 3. Environment and config

- **Keys:**
  - League needs a Riot key on a `riot_api_key=<key>` line in a `.env` file. From source the file is `src/.env`; for the built app it goes next to `SabreTracker3.exe`.
  - The app reads the key when it runs (`settings.load_api_key`).
  - Deadlock and Dota 2 need no key.
  - Never commit `.env` or bundle it into the `.exe` (project rule). `.gitignore` already ignores it.
- **Data folder:** match caches and the saved Steam ID live under `%LOCALAPPDATA%\SabreTracker\` (one folder per game). Tests point this at a temporary folder through `SABRE_TRACKER_HOME`.
- **Local services:** none.
- **Environment variables:** none needed.

## 4. Run from source

From `src/`:

```
"../.venv/Scripts/python.exe" -m sabre_tracker
```

## 5. Build the `.exe`

From `src/`:

```
"../.venv/Scripts/python.exe" -m PyInstaller --noconfirm SabreTracker3.spec
```

- **Output:** `src/dist/SabreTracker3.exe`, a single windowed file of about 115 MB. The working files go in `src/build/`.
- **What gets bundled:**
  - the entry `sabre_tracker/__main__.py` and the whole package (`pathex=['.']`);
  - `icon.png` (at `src/icon.png` inside the bundle);
  - the `favicon.ico` window icon.
  - No `.env` and no key are bundled.
- **Never commit** `build/` or `dist/`. Both are git-ignored.

## 6. Build verification

1. Run the recorded project check from the workspace root. It must exit 0:
   ```
   ".venv/Scripts/python.exe" -m pytest tests -q && ".venv/Scripts/python.exe" -m black --check src/sabre_tracker tests && ".venv/Scripts/python.exe" -m ruff check src/sabre_tracker tests && ".venv/Scripts/python.exe" -c "import sys; sys.path.insert(0, 'src'); import sabre_tracker.app"
   ```
2. Check that the PyInstaller log ends with `Build complete!` and that `src/dist/SabreTracker3.exe` exists.
3. Confirm that no key file went into the build, by name only: `find src/build src/dist -iname "*.env*"` must list nothing.
4. Smoke check before a Release (manual):
   - Put a `.env` next to the `.exe`.
   - Start the `.exe`.
   - Look up a player on the League of Legends, Deadlock and Dota 2 tabs.
   - Check that the tiles, cards and charts appear on each.

## 7. Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `No module named pytest` | A different Python ran (for example the system `C:\Python314\python.exe`), not the project's `.venv` | Use `".venv/Scripts/python.exe" -m ...`, or activate `.venv` first |
| League tab says "No Riot API key found" | No `riot_api_key` line in the `.env` that this run reads | Add the line to `src/.env` (source) or to a `.env` next to the `.exe` (built app). Riot development keys expire every 24 hours |
| League tab says the key was rejected | The key is expired or wrong | Get a new development key from the Riot developer portal |
| PyInstaller `Script file ... does not exist` | It was run from the workspace root | Run it from `src/`, where the spec's relative paths start |
| The window icon is missing in the `.exe` | `icon.png` was not bundled to `src/` | Keep `('icon.png', 'src')` in the spec's `datas` |
| An old `TrackerUI.exe` is in `src/dist/` | Output left over from builds before this work | Delete `src/dist/TrackerUI.exe` and `src/build/TrackerUI/`. Never share an old `.exe` built by the earlier `SabreTracker3.spec`, which copied `.env` into the bundle |
