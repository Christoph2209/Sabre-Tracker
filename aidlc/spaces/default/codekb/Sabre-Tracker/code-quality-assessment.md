# Code Quality Assessment

Based on reading the code; no test, linter or program was run.

## Summary

| Area | Rating | Why |
|---|---|---|
| Naming and docstrings | Good | Clear and consistent |
| Error handling | Good | Typed errors, a message plus a next step, logged fallbacks |
| Data-layer tests | Good | Happy paths and many error cases, with no network |
| UI tests | None | By team decision the tkinter window is not unit tested |
| Duplication | Poor | Three tabs of about 840 lines share most of their code |
| Dead code | Good | No TODO, FIXME or suppressed warnings in the package |

## Tests

166 test functions in five suites:

| Suite | Covers |
|---|---|
| `tests/u1` | ApiClient, Settings, MatchCache, Format, basic Deadlock data |
| `tests/u2` | Deadlock items, loading, statistics, saved lists |
| `tests/u3` | League data, statistics, key lookup |
| `tests/u4` | Dota 2 loading and statistics |
| `tests/u5` | Build spec, requirements, key file beside the `.exe` |

- `tmp_appdata` sends the data folder to a temporary folder. `load_fixture` reads `tests/fixtures/`.
- `u2`, `u3` and `u4` each have a `FakeGetJson` that answers by the end of the URL and records calls. A new endpoint is tested by adding a sample file and a route.
- `test_parse_rejects_invalid_input` and Dota's `test_bad_steam_id_is_rejected` require `parse_steam_id` to reject names such as `abc123`. A name search beside `parse_steam_id` leaves them alone; changing `parse_steam_id` to accept names breaks them.
- No coverage tool or threshold is set. Theme and the tabs have no tests, so logic worth testing belongs in a data module or a pure helper.

## Checks and release

CI runs Black, Ruff, pytest and an app import. Building, the smoke check and the release are manual, as the README describes. Development tools are not pinned, so a new Black or Ruff version can fail CI with no code change.

## Duplicated code

| Code | Where |
|---|---|
| `_build_body`, `_build_match_list`, `_build_chart_notebook`, `_on_wheel`, `_hover_button` | Identical in the Deadlock and Dota 2 tabs; nearly the same in League |
| `_build_search_bar` | The Steam tabs differ only in the game module; League has two name boxes |
| `search`, `_save_if_changed`, `_set_busy`, `_set_status`, `_show_banner`, `_show_error`, `_build_mode_filter`, `_render` | The same or nearly so in the Steam tabs; League has some of them |
| `_tile`, `_tile_value`, `_build_win_loss_bar`, name and result part of the card | All three tabs |
| `_new_figure`, `_show_figure`, `_result_legend`, `_game_axis`, heroes chart, hover note | Two or three tabs |
| `validate_count`, `LoadResult`, `load_games`, `hero_stats`, `_kda` | Deadlock and Dota 2 data modules; `_kda` also repeats `format.kda_ratio` |
| `FakeGetJson` | Four times in the tests |

Both of the changes now wanted land in duplicated code: name search in two tabs, and the look in three.

## Likely bugs

Line numbers are for `src/sabre_tracker/`.

| Problem | Where | Effect |
|---|---|---|
| The heading is not reset on an error | `ui/tabs/deadlock_tab.py:366`, `ui/tabs/dota_tab.py:367`, `ui/tabs/league_tab.py:318` | After a failed search the previous player's name stays above the error message |
| The mouse wheel is bound on `<Enter>` and released on `<Leave>` of the column. Tk also sends `<Leave>` when the pointer moves onto a child widget | `ui/tabs/deadlock_tab.py:223`, `ui/tabs/dota_tab.py:247`, `ui/tabs/league_tab.py:204` | After crossing the small gap beside the scrollbar, the wheel probably stops scrolling until the pointer leaves the list. Not confirmed by running |
| The Steam ID is saved before the search succeeds | `ui/tabs/deadlock_tab.py:265`, `ui/tabs/dota_tab.py:289` | A mistyped ID replaces the good one |
| Only connection errors and timeouts are mapped | `http.py:73` | Another `requests` error, such as a reply cut off part-way, skips the saved-games and "show IDs" fallbacks and ends in "Something went wrong" |
| `_render` leaves without cancelling a waiting chart drawing when no mode is ticked | `ui/tabs/deadlock_tab.py:458`, `ui/tabs/dota_tab.py:460` | Rare: old charts can appear beside "No games in the selected modes" |

## Security

- The Riot key is read at run time, sent in a header, never logged and never bundled; tests guard the bundling. `src/.env` exists locally, is ignored by git and was not opened.
- **Needs action**: a Google service-account credential file (a private key) was committed under `src/JSONs/` and later deleted. It is still in the git history of `main`, including on GitHub. Deleting the file does not cancel the key; it should be revoked in Google Cloud if that has not been done.
- `src/ValorantTracker.py` puts the Riot key in URLs, prints error replies and sets no timeout. The app does not use it.
- Text from web services is shown only as plain label text. Player and match IDs are cleaned before they become file names.

## Other debt

- Hero, item and avatar images are downloaded again on every run.
- A League search of up to 100 uncached games can reach Riot's rate limit and fail as a whole; matches already saved make the next try shorter.
