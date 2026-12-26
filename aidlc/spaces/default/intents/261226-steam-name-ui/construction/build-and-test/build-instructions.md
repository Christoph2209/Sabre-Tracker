# Build Instructions: Steam name search and a livelier look

The build is the same as before this work: no new package, bundled file or build setting.

## Install

From the project folder, with Python 3.13 on Windows:

```
python -m venv .venv
".venv/Scripts/python.exe" -m pip install -r requirements-dev.txt
```

## Settings

- League needs a line `riot_api_key=<key>` in a `.env` file: `src/.env` when run from source, or next to `SabreTracker3.exe`. Deadlock and Dota 2 need no key.
- Never commit `.env` or put it in the `.exe`.
- Saved games and the last player are kept in `%LOCALAPPDATA%\SabreTracker\`. Set `SABRE_TRACKER_HOME` to use another folder when testing.

## Build the `.exe`

From the `src` folder:

```
"../.venv/Scripts/python.exe" -m PyInstaller --noconfirm SabreTracker3.spec
```

It took about 2.5 minutes on 2026-12-26. The result is `src/dist/SabreTracker3.exe`, about 115 MB. `build/` and `dist/` are ignored by git.

## Check the build

1. The log ends with `Build complete!`.
2. `find src/build src/dist -iname "*.env*"` lists nothing.
3. Start the `.exe` and follow the smoke check in `README.md`: look up a player on each tab, then click a game to open its game screen.

## If something goes wrong

| Problem | Fix |
|---|---|
| `No module named pytest` or `PyInstaller` | Use `.venv/Scripts/python.exe`, not the system Python |
| The spec's script file is not found | Run the build from `src` |
| A page says a part of the app could not be loaded | A library that loads late is missing from the bundle. Rebuild, and check that the import in `src/sabre_tracker/libraries.py` is still an ordinary `import` |
| League says no Riot key was found, or that it was rejected | Add the key to `.env`. Development keys expire after 24 hours |
