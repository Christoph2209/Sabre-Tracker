# Cross-Unit Traceability

Source: `aidlc engine sensor-traceability --stage build-and-test`, run 2026-12-23.

## Verdict: FAIL — 8 uncovered IDs (NFR1–NFR8)

- All 46 functional requirements (FR1.1–FR10.3) are built by at least one Unit.
- None of the eight non-functional requirements (NFR1–NFR8) was traced in any Unit's `traceability.json`. The Units listed only the FR IDs their plans named, so the tool reports every NFR as uncovered.
- Nothing was handed off from one Unit to another and left unbuilt (no `handed_off` entries).

## Finding for the approval gate: NFR1–NFR8 are not traced

None of these is formally traced by any Unit. The table shows the evidence this stage found for each one, so you can judge them yourself.

| ID | Requirement (short) | Evidence found in this stage | Owning Unit(s), by content | State |
|---|---|---|---|---|
| NFR1 | Network work never runs on the window's thread | All three tabs load on a worker thread and hand results back with `after`; the U2, U3 and U4 code reviews checked this | U1–U4 | Code-reviewed. No automated test, because the window is not unit tested |
| NFR2 | 20 Deadlock games in ≤15 s; 20 Dota 2 games in ≤5 s | Deadlock data layer: about 2.3 s for a live 20-game load, measured during U2. Dota 2: one call plus the hero list, not measured | U2, U4 | Deadlock: partly measured. Dota 2: **not measured** |
| NFR3 | Every outgoing call times out in ≤15 s | `http.MAX_TIMEOUT = 15`; `tests/u1/test_http.py::test_timeout_is_capped_at_15_seconds` passes; image downloads use 10 s | U1 | Tested |
| NFR4 | No API key in the repo, the `.exe` or any log | `tests/u5/test_build_setup.py::test_spec_text_names_no_env_file_or_key`; the build output name check lists no `.env`; the key goes only in the `X-Riot-Token` header (U3 review); `.env` is git-ignored | U3, U5 | Tested and checked |
| NFR5 | The suite runs on GitHub's Ubuntu runner with no network or display, in under 2 min | Locally it takes 1.18 s with the network and tkinter blocked; `.github/workflows/checks.yml` exists | U1, then CI Pipeline | Shown locally. The GitHub run belongs to CI Pipeline, which is next |
| NFR6 | All Python passes Black and Ruff | `black --check` and `ruff check` on `src/sabre_tracker tests` exit 0 | all Units | Tested |
| NFR7 | Win/loss is never shown by colour alone; text contrast ≥4.5:1 | Win/Loss text labels, marker shapes and W/L letters on every tab (U2–U4 reviews); button colour chosen for 5.1:1 | U1–U4 | Code-reviewed. Contrast is not measured for every colour pair |
| NFR8 | Runs on Windows 10/11 with Python 3.13 from source, and as the `.exe` | It imports and runs its tests on Windows 10 with Python 3.13, and the `.exe` builds | U5 | Built. Neither the source app nor the `.exe` was started with a window (that is the manual check) |

## Per-ID coverage (functional requirements)

| ID | Covered | Built in (Unit: file) |
|---|---|---|
| FR1.1 | yes | u1, u3, u4: `src/sabre_tracker/app.py` |
| FR1.2 | yes | u1: `src/sabre_tracker/app.py` |
| FR1.3 | yes | u1: `ui/theme.py`; u2: `ui/tabs/deadlock_tab.py`; u3: `tests/u3/test_league_stats.py`; u4: `ui/tabs/dota_tab.py` |
| FR1.4 | yes | u1: `src/sabre_tracker/app.py` |
| FR2.1 | yes | u1: `settings.py`; u4: `ui/tabs/dota_tab.py` |
| FR2.2 | yes | u1: `ui/tabs/deadlock_tab.py`; u4: `ui/tabs/dota_tab.py` |
| FR2.3 | yes | u1: `settings.py` |
| FR2.4 | yes | u1: `tests/u1/test_settings.py` |
| FR2.5 | yes | u3: `tests/u3/test_league.py` |
| FR3.1 | yes | u1: `games/deadlock.py`; u4: `tests/u4/test_dota_loading.py` |
| FR3.2 | yes | u3: `tests/u3/test_league.py` |
| FR4.1 | yes | u1: `games/deadlock.py` |
| FR4.2 | yes | u1: `ui/tabs/deadlock_tab.py`; u2: `tests/u2/test_deadlock_stats.py` |
| FR4.3 | yes | u1, u2: `ui/tabs/deadlock_tab.py` |
| FR4.4 | yes | u1: `ui/tabs/deadlock_tab.py` |
| FR4.5 | yes | u2: `ui/tabs/deadlock_tab.py` |
| FR4.6 | yes | u2: `tests/u2/test_deadlock_items.py` |
| FR4.7 | yes | u2: `tests/u2/test_deadlock_stats.py` |
| FR4.8 | yes | u2: `tests/u2/test_deadlock_items.py` |
| FR4.9 | yes | u2: `tests/u2/test_deadlock_items.py` |
| FR5.1 | yes | u4: `tests/u4/test_dota_loading.py` |
| FR5.2 | yes | u4: `tests/u4/test_dota_stats.py` |
| FR5.3 | yes | u4: `ui/tabs/dota_tab.py` |
| FR5.4 | yes | u4: `ui/tabs/dota_tab.py` |
| FR5.5 | yes | u4: `ui/tabs/dota_tab.py` |
| FR5.6 | yes | u4: `tests/u4/test_dota_stats.py` |
| FR5.7 | yes | u4: `ui/tabs/dota_tab.py` |
| FR5.8 | yes | u4: `tests/u4/test_dota_loading.py` |
| FR6.1 | yes | u2: `tests/u2/test_deadlock_stats.py`; u4: `tests/u4/test_dota_stats.py` |
| FR6.2 | yes | u2: `tests/u2/test_deadlock_stats.py`; u4: `tests/u4/test_dota_stats.py` |
| FR6.3 | yes | u2: `tests/u2/test_deadlock_stats.py`; u4: `tests/u4/test_dota_stats.py` |
| FR7.1 | yes | u1: `http.py`; u2: `tests/u2/test_deadlock_loading.py`; u3: `ui/tabs/league_tab.py`; u4: `tests/u4/test_dota_loading.py` |
| FR7.2 | yes | u2: `tests/u2/test_cache_player_games.py`; u4: `tests/u4/test_dota_loading.py` (League does not use it; it is optional) |
| FR7.3 | yes | u2: `tests/u2/test_deadlock_loading.py`; u3: `ui/tabs/league_tab.py`; u4: `ui/tabs/dota_tab.py` |
| FR7.4 | yes | u1: `tests/u1/test_http.py` |
| FR7.5 | yes | u1: `ui/tabs/deadlock_tab.py`; u3: `ui/tabs/league_tab.py`; u4: `ui/tabs/dota_tab.py` |
| FR8.1 | yes | u1: `cache.py` |
| FR8.2 | yes | u1: `tests/u1/test_cache.py` |
| FR9.1 | yes | u5: `tests/u5/test_build_setup.py` |
| FR9.2 | yes | u5: `tests/u5/test_build_setup.py` |
| FR9.3 | yes | u5: `README.md` |
| FR9.4 | yes | u3: `tests/u3/test_settings_keys.py`; u5: `tests/u5/test_runtime_key.py` |
| FR10.1 | yes | u1: `tests/u1/test_deadlock.py`; u2: `tests/u2/test_deadlock_items.py`; u4: `tests/u4/test_dota_loading.py` |
| FR10.2 | yes | u1: `.github/workflows/checks.yml` |
| FR10.3 | yes | u3: `tests/u3/test_league.py` |

All paths without a folder are under `src/sabre_tracker/`.
