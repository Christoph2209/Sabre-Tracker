## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-23
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/construction/u3-league-port/code-generation/code-generation-plan.md > Step 11 | The manual window check is still unchecked. Nobody has seen the League tab in a real window: tiles, cards, four charts, hover, and the "no Riot key" view are only import-checked. | Run `python -m sabre_tracker` from `src/` with a real key and again with the key line removed from a copy of `.env`. Tick Step 11 once both look right. | New |
| R-02 | Minor | src/sabre_tracker/ui/tabs/league_tab.py > `_load` | The two `except` branches do the same thing, so the first tuple adds nothing. | Merge them into one `except Exception` that logs. Optional. | New |
| R-03 | Minor | src/sabre_tracker/ui/tabs/league_tab.py > `_draw_trend_chart` | The x-axis limit uses `len(values)`, which counts every game. When a game has an empty value, the point positions still match the game numbers, so this is consistent. No test covers a chart with gaps, because the window is not unit tested. | Cover this in the manual check with an Arena game in the list. | New |
| R-04 | Minor | pyproject.toml, SabreTracker3.spec, src/TrackerUI.spec | The spec files still name the deleted `TrackerUI.py`, so the `.exe` cannot be built until U5. The plan records this as an assumption. | Make sure U5 covers it. No change in this unit. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| pytest tests -q | 168 passed in 1.36s | Existing U1/U2 tests stay green. The U3 tests pass. |
| black --check src/sabre_tracker tests | 34 files would be left unchanged | Clean. |
| ruff check src/sabre_tracker tests | All checks passed | Clean. |
| headless import of sabre_tracker.app | exit 0, no error | The module imports without a display. |

Other checks:
- **Plan steps:** Steps 1 to 10 are built as written. The manifest matches what was written.
- **Arena fix:** `to_row` reads only the LeagueMatch fields and never reads `perks`, team side or objectives. `test_arena_match_becomes_a_row_instead_of_raising` uses a fixture with no runes, no role and a `teamId` outside 100/200.
- **Riot key:**
  - The key goes only in the `X-Riot-Token` header. URLs use the Riot ID and match IDs only.
  - `http.py` logs only the URL and the exception class.
  - The fixtures contain no key.
  - The tests build their own `.env` in `tmp_path`, and the key lookup is stubbed. `src/.env` is not touched.
- **Threading:** `_load` runs on a daemon thread, and every UI call goes through `self.after(0, ...)`. The Search button is disabled while loading. A stale chart draw is dropped by `_render_token`.
- **Parity with the old tab:**
  - The five tiles are present: win rate with the W/L bar, KDA, CS per minute, damage per game, most played.
  - The match card has the champion icon, Win/Loss, queue and role, duration and time ago, K/D/A, CS and seven item slots with tooltips.
  - The four charts are K/D, damage and CS (with win and loss markers and an average line) plus most-bought items.
- **Error views:** All error views, including no key, appear on the tab with a next step. No pop-ups.
- **Black/Ruff config:** Only the `TrackerUI` and `LeagueTracker` exclusions were removed. Nothing was weakened.
- **Tests:** Tests use fake `get_json` calls and saved fixtures. The assertions check real values, so none pass trivially.

### Summary

The unit matches the plan and the contracts. The recorded check is fully green, and the Arena crash fix has a real regression test. The Riot key stays in headers and runtime lookup only. Only the person's manual window run (Step 11) remains, and that is a Minor finding, not a reason to withhold READY.
