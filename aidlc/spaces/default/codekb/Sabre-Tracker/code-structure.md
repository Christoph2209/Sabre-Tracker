# Code Structure

## Layout

| Path | Lines | Class | Purpose |
|---|---|---|---|
| `src/sabre_tracker/__main__.py` | 6 | Entry | `python -m sabre_tracker`, and the PyInstaller entry script |
| `src/sabre_tracker/app.py` | 91 | Entry / UI | Window, brand line, game notebook |
| `src/sabre_tracker/http.py` | 101 | Service | Shared web client |
| `src/sabre_tracker/settings.py` | 166 | Configuration | Steam ID, API keys, data folder, safe writes |
| `src/sabre_tracker/cache.py` | 108 | Repository | JSON files per game |
| `src/sabre_tracker/games/deadlock.py` | 491 | Service | Deadlock data and statistics |
| `src/sabre_tracker/games/dota.py` | 424 | Service | Dota 2 data and statistics |
| `src/sabre_tracker/games/league.py` | 565 | Service | League data and statistics |
| `src/sabre_tracker/ui/theme.py` | 264 | UI helper | Colours, ttk styles, tooltip, entry box, images |
| `src/sabre_tracker/ui/format.py` | 41 | Utility | Number and time text |
| `src/sabre_tracker/ui/tabs/deadlock_tab.py` | 849 | UI | Deadlock tab |
| `src/sabre_tracker/ui/tabs/dota_tab.py` | 835 | UI | Dota 2 tab |
| `src/sabre_tracker/ui/tabs/league_tab.py` | 830 | UI | League tab |
| `src/ValorantTracker.py` | 65 | Paused script | Not imported by the app; excluded from Black and Ruff |
| `src/icon.png`, `src/favicon.ico` | - | Asset | The only bundled images |
| `tests/` | - | Test | See `code-quality-assessment.md` |

## Conventions

- snake_case names, UPPER_SNAKE constants, a leading `_` for private helpers, a docstring on nearly everything.
- API field names are mapped to column names in one table per game (`HISTORY_FIELDS`, `MATCH_FIELDS`).
- Each data module has `validate_count`, fetch functions with `get_json=`, `parse_*`, `to_frame`, `summary` and `describe_error`.
- Name and icon lists are loaded once per run into a module-level cache behind a lock.
- Sections inside a file are marked with comment banners.

## The Steam ID, step by step

| Step | Where | Behaviour |
|---|---|---|
| Fill in | `deadlock_tab.py:90`, `dota_tab.py:114` | `load_steam_id()` once, when the tab is built |
| Read | `deadlock_tab.py:252`, `dota_tab.py:276` | `parse_steam_id(self.id_entry.value())` on the main thread |
| Parse | `settings.py:108` | Removes all whitespace; digits only. A 17-digit value has the Steam64 base subtracted. The result must be 1 to 4294967295 |
| Reject | `settings.py:23` | `SteamIdError` with one fixed message, shown in the status line |
| Save | `_save_if_changed` in both tabs | Saved before the search runs, so an ID that finds nothing is saved too. A failed save becomes a warning shown after the results |
| Pass on | `_load(account_id, count, warning)` | An `int` used in URLs, saved-list file names and Deadlock's item lookup |
| Show | `_show_results` in both tabs | The heading is `Steam account <id>`. No name or avatar is stored, loaded or shown |

`settings.json` has one key. `_read_settings` keeps other keys when saving, so a saved display name could be added without breaking old files. `load_steam_id` accepts only a whole number in range.

Text that mentions the ID and would need new wording for a name search: `STEAM_ID_HINT`, `EMPTY_TEXT` and the "Steam ID" label in both tabs; `STEAM_ID_ERROR` in Settings; `describe_error`, `NoGamesFound` and `NO_PUBLIC_MATCHES_TEXT` in the data modules; and the README's Steam ID section. Tests check some of this text.

## Search bar and worker thread

The three tabs use the same flow:

1. `search()` returns at once if `_busy`. It checks the inputs, sets busy (button disabled, "Loading…") and starts one daemon thread. Enter in any box also searches.
2. `_load()` runs on the thread. It never touches a widget; it calls `self.after(0, ...)` with a result or an error.
3. Expected errors go to `_show_error`; any other exception is logged and shown as a general message.
4. `_show_results()` stores `_loaded`, clears busy and draws.

Differences: the Steam tabs leave old results on screen while loading, while League clears them. There is no cancel button. There is no existing widget for choosing from several matches (no list, menu or pop-up apart from the hover tooltip).

## Icon loading

1. The worker builds `{id: url}` and calls `theme.load_image(url, size)` in a pool of 6 (Steam tabs) or 8 (League) threads.
2. `load_image` downloads with a 10 s timeout, converts to RGBA and resizes to exactly the size given, without keeping proportions. Good images are kept in memory for the run; failures return `None` and are retried next time. Icons are not cached on disk.
3. On the main thread `theme.photo_image` makes the Tk image, or a plain `RAISED` square when the image is missing.
4. The tab keeps Tk images in `self._photos` so they are not garbage-collected.

An avatar URL could use the same path. Sizes today: heroes 44x44 (Deadlock, League) and 64x36 (Dota 2); items 24x24 (Deadlock) and 26x26 (League).

## What each tab draws itself

Theme gives constants and a few helpers; these parts are hand-built in every tab from `tk.Frame`, `tk.Label` and `tk.Canvas`:

| Part | Method | Look |
|---|---|---|
| Search bar, spinbox, button | `_build_search_bar` | Flat; the button changes colour on hover |
| Heading, status line | `_build_body` | Text on `PAGE` |
| Saved-games banner (Steam tabs) | `_build_body`, `_show_banner` | `RAISED` strip, `WARN` text |
| Tiles | `_tile`, `_tile_value`, `_build_tiles` | Flat `SURFACE` rectangle, 18 pt value |
| Win/loss bar | `_build_win_loss_bar` | Canvas, 16 px high, `GOOD` and `BAD` |
| Mode checkboxes (Steam tabs) | `_build_mode_filter` | Plain `tk.Checkbutton` |
| Match card | `_build_match_card` | Flat `SURFACE` rectangle, 4 px coloured edge, no hover effect |
| Item icons | Deadlock `_build_item_row`, League `_build_item_slots` | League always draws 7 slots; empty ones are dark squares |
| Scrolling list | `_build_match_list` | Canvas with an inner frame |
| Charts | `_draw_*`, `_new_figure`, `_show_figure` | matplotlib, `SURFACE` background |
| Empty and error text | `_show_empty`, `_show_page_message` | Grey centred text |

The layout has fixed parts: the window opens at 1280x820 with a 1100x660 minimum, and the chart column is at least 460 px wide (440 px in League).
