# Dependencies

Package versions are in `technology-stack.md`; web endpoints are in `api-documentation.md`.

## Internal dependencies

`module -> what it imports from the project`

```text
app                   -> ui.theme, ui.tabs.deadlock_tab, ui.tabs.dota_tab, ui.tabs.league_tab
ui.tabs.deadlock_tab  -> http, cache, settings, games.deadlock, ui.theme, ui.format
ui.tabs.dota_tab      -> http, cache, settings, games.dota, ui.theme, ui.format
ui.tabs.league_tab    -> http, settings, games.league, ui.theme, ui.format
ui.theme              -> http
ui.format             -> (none)
games.deadlock        -> http, cache
games.dota            -> http, cache
games.league          -> http, cache, settings
cache                 -> settings
http                  -> (none)
settings              -> (none)
```

There are no circular imports. The game modules do not import each other.

## Third-party packages by module

| Package | Imported by |
|---|---|
| requests | `http` |
| pandas | the three `games` modules |
| pillow | `app`, `ui.theme` |
| matplotlib | the three tabs |
| python-dotenv | `src/ValorantTracker.py` only |

## External services

| Service | If it fails |
|---|---|
| Deadlock API | Saved games are shown; without any, an error. Missing names show as `Hero <id>` or `Item <id>` |
| OpenDota | The same, for Dota 2 |
| Riot API | The search fails with a message; one failed match fails the whole search |
| CommunityDragon | Champion and item names fall back to IDs |
| Image hosts | A dark placeholder square is shown |

The Deadlock and OpenDota services are run by third parties and need no key.

## Limits on adding images, fonts or packages

Set by `tests/u5/test_build_setup.py`, the build spec and CI:

| Rule | Source |
|---|---|
| Every third-party import in `sabre_tracker` must be in `requirements.txt`. If the import name differs from the package name, `IMPORT_TO_PACKAGE` in the test needs an entry | `test_every_third_party_import_is_listed` |
| A bundled file must be added to `datas` in the spec, and code must look for it both in source and under `sys._MEIPASS`, as `_find_icon` in `app.py` does | Spec, `app.py:26` |
| `datas` must be a plain literal list; a function call such as `collect_data_files(...)` breaks the test | `_keyword` uses `ast.literal_eval` |
| `("icon.png", "src")` must stay in `datas` | `test_spec_bundles_icon_where_the_app_looks_for_it` |
| No bundled source file name may contain `key` or end in `.env`; `monkey.png` would fail | `test_spec_bundles_no_key_file` |
| There may be only one `.spec` file | `test_only_one_spec_is_left` |
| Importing `sabre_tracker.app` must work on Linux without a display: no window, Tk image or Windows-only call at import time | `checks.yml`, last step |
| The build is one `.exe`, so every added file or package makes it bigger | Spec |

Colours, shapes drawn on a canvas, images drawn with Pillow and images downloaded at run time need none of these changes.
