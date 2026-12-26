# Code Summary: u4-dota

The Dota 2 tab, built from the approved plan (`code-generation-plan.md`). Steps 1–7 are done. In Step 8, the automated checks are done but the manual window check is still to do (see Not run).

## Files

Created:
- `src/sabre_tracker/games/dota.py`: DotaData
  - Loading: `fetch_matches` (one OpenDota call), `fetch_heroes`, `hero_for`, `to_frame`, `load_games` (returns a `LoadResult`), `NoPublicMatches` and `describe_error`.
  - Stats and filtering: `MODE_NAMES`, `summary`, `hero_stats`, `modes` and `filter_modes`.
- `src/sabre_tracker/ui/tabs/dota_tab.py`: DotaTab
  - The Steam ID box (the same saved ID as Deadlock) and a 1–20 game count.
  - Four tiles. Match cards with a Win / Loss / "No result" label.
  - Five chart pages: K/D/A, GPM, XPM, Last hits and Heroes.
  - A mode filter.
  - Messages for no public matches, service down, delayed and other errors, plus the saved-games banner.
- `tests/u4/__init__.py`, `tests/u4/conftest.py` (a fake `get_json` that records URLs and parameters, a reset of the in-memory hero list, and the made-up `ACCOUNT_ID`)
- `tests/u4/test_dota_loading.py` (35 tests, counting parametrized cases), `tests/u4/test_dota_stats.py` (9 tests)
- `tests/fixtures/dota_matches.json`: 7 games trimmed from a real OpenDota reply. The reply holds no account ID, and none is written in any fixture or test.
- `tests/fixtures/dota_heroes.json`: 4 heroes trimmed from the real `constants/heroes`

Changed:
- `src/sabre_tracker/app.py`: adds the Dota 2 tab after Deadlock. The tab order is now League of Legends, Deadlock, Dota 2.

## Key decisions

- **Matches call:** one `GET api.opendota.com/api/players/{id}/matches` with `limit` and the 13 `project` fields. Every field name was checked against a live reply.
- **Result:** a slot below 128 is Radiant, and `won` means Radiant equals `radiant_win`. When the result is missing, `won` is empty. The game is shown, but it is left out of wins, losses and the win rate.
- **Missing numbers:** they are stored as empty values, not as 0.
- **Table:** the DotaMatch fields plus `hero` and `mode_name`. The filter works on `mode_name`.
- **Mode names:** checked against OpenDota's live `constants/game_mode`.
  - 22 is shown as "All Pick", because that is what the Dota 2 client calls it and the real ranked sample games are 22. OpenDota's own label for 22 is "all draft".
  - 1 is shown as "All Pick (classic)".
  - Any number not in the table shows as `Mode <n>`.
- **Heroes:** the name is `localized_name`. The icon URL is `https://cdn.cloudflare.steamstatic.com` plus `img`, and was checked live (200, image/png). An unknown hero shows as `Hero <id>` with no icon.
- **Saved games:** saved through `MatchCache("dota")`. They are shown only when OpenDota is down or delayed, never for a 404 or an empty reply.
- **Charts:**
  - GPM and XPM are separate pages, one measure each.
  - The markers are a circle for a win, a triangle for a loss and a grey square for no result.
  - There is no item chart.

## Turbo games (decided by the person)

By default, OpenDota's matches call leaves out non-standard games such as Turbo (`significant=1`). After the review, the person chose to leave them out (2026-12-23), so the call stays as planned.

Because Turbo games can never appear, Turbo (23) was removed from `MODE_NAMES` and a comment there explains why. The mode-filter test now uses Single Draft (4) as its second mode. With this change the recorded check still passes: 212 passed, Black and Ruff clean.

## Test results

- `".venv/Scripts/python.exe" -m pytest tests/u4 -q`: 44 passed
- The recorded project check passed from the workspace root:
  - pytest: 212 passed (168 from U1–U3, plus 44 new)
  - Black and Ruff: clean
  - the headless import of `sabre_tracker.app` works

## Not run

- **Step 8 manual window check.** From `src/`, run `".venv/Scripts/python.exe" -m sabre_tracker` and check:
  - Dota 2 is the third tab.
  - A public account shows the tiles, the cards and every chart.
  - The mode filter works.
  - A private account shows the "Expose Public Match Data" message.
  - League and Deadlock still work.
- An off-screen check with sample data drew all of these without errors:
  - results
  - the filter
  - a filter that leaves nothing
  - the no-public-matches error
- **The 5 s load target (NFR2)** was not measured.
