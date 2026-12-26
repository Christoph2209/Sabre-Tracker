# Build and Test Summary

## Overall status

- **Build:** success. The headless import works, and `src/dist/SabreTracker3.exe` builds from `src/SabreTracker3.spec` with no `.env` inside.
- **Tests:** 232 passed, 0 failed, 0 skipped. Each Unit's command ran once, and the full suite also passes with the network and tkinter blocked.
- **Style:** Black and Ruff are clean on `src/sabre_tracker` and `tests`.
- **Prerequisites:** Windows 10/11, Python 3.13 in `.venv`, and `requirements-dev.txt` installed (see `build-instructions.md`).

## Test types generated

| Type | Where | Strategy reason |
|---|---|---|
| Unit | `tests/u1`–`tests/u5`, one folder per Unit | Standard: 5–8 per component, plus happy path and at least two error or edge cases per data module (team) |
| Integration (key boundaries) | `integration-test-instructions.md`: ApiClient, MatchCache on real disk, saved game lists, Settings key file, build spec, app import | Standard: integration tests for key boundaries |
| Performance, security, E2E | not generated | Standard strategy, and there are no `nfr-requirements/` or `nfr-design/` artifacts in this bugfix plan. NFR2 and NFR4 are covered as findings in `cross-unit-traceability.md` |

## Coverage expectations

- No coverage percentage floor for the project or any Unit: the team testing posture (Q5 A) sets none, and the bugfix scope adds none.
- Each Unit is expected to cover the happy path plus at least two error or edge cases for each data component. For the counts, see `test-results.md`.

## Target Verification Matrix

Sources for the inventory: the five Units' `## Testing Contract` blocks (identical; methodology test-after, Standard strategy, bugfix scope floor) and the team testing and code style practices they carry. There are no `nfr-requirements/` or `nfr-design/` artifacts in this plan.

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| TC-SUITE-GREEN | Testing Contract `obligations.scope_floor` "Keep the existing test suite green" | All tests pass after every Unit | 232 passed, 0 failed | `test-results.md` (full suite and per-Unit rows) | build-and-test | Met |
| TC-REGRESSION | Testing Contract `obligations.scope_floor` "targeted regression for the bug" | A regression test for each bug fixed | Arena crash: `tests/u3/test_league.py::test_arena_match_becomes_a_row_instead_of_raising` passes. Build broken by U3: `tests/u5/test_build_setup.py::test_spec_text_names_no_env_file_or_key` and the spec-entry tests pass | `python -m pytest tests/u3 -q` and `tests/u5 -q`, exit 0 | build-and-test | Met |
| TC-VOLUME | Testing Contract `obligations.strategy_volume` "Five to eight tests per component" | At least 5 tests per component | 5 to 41 test functions per component (format helpers 5, the lowest) | `test-results.md`, tests per component | build-and-test | Met |
| TC-INTEGRATION | Testing Contract `obligations.strategy_volume` "Unit tests plus integration tests for key boundaries" | Key boundaries tested | 7 boundaries; 164 boundary tests passed, and the app import works | `integration-test-instructions.md`; `test-results.md`, integration rows | build-and-test | Met |
| TC-EDGE-CASES | team Testing Posture "happy path and at least two error or edge cases" per data module | Each data module has a happy path and at least 2 error or edge tests | DeadlockData, LeagueData, DotaData, Settings, MatchCache and ApiClient each have one happy path and three or more error or edge tests (for example League: 404, 403, broken cache, empty list, missing key) | test files listed in `test-results.md`; the U2–U4 reviews | build-and-test | Met |
| TC-NO-NET-NO-DISPLAY | team Testing Posture "Tests use no network and no display" | The suite passes with no network and no tkinter | 232 passed with `socket` connect blocked and `tkinter` removed | blocked-run command, exit 0 | build-and-test | Met |
| TC-STYLE | team Code Style (Black and Ruff must pass) | Black and Ruff exit 0 | Both exit 0 (43 files) | `test-results.md`, style rows | build-and-test | Met |
| TC-CI | team Testing Posture "Tests run on GitHub on every push and pull request" | Tests run in CI before merge | Not checked here | CI Pipeline, later in this plan, sets up CI to run these tests before merge | ci-pipeline | N/A |

## Readiness

- **Build-ready:** yes. The `.exe` builds, with no key inside.
- **Test-ready:** yes. All 232 automated tests and the style checks pass.
- **Deployment-ready:** not yet.
  - The manual smoke check (start the `.exe` with a `.env` next to it and use each tab) has not been run.
  - The CI run on GitHub belongs to CI Pipeline, the next stage.

## Known limitations and open items

1. **NFR1–NFR8 are not traced by any Unit.** For each one, `cross-unit-traceability.md` lists the evidence found here. The open gaps are:
   - NFR2: the Dota 2 load time is not measured, and the Deadlock one only at the data layer (about 2.3 s).
   - NFR7: text contrast is not measured for every colour pair.
   - NFR1 and NFR8: the window and the `.exe` have not been started.
2. **The manual window checks are still to do.** For each Unit, a person needs to:
   - start the app from source;
   - search on League (with a Riot key), Deadlock and Dota 2;
   - try the mode filters and the error views;
   - start the built `.exe` with a `.env` next to it.
3. **Turbo games are left out of the Dota 2 tab** (your choice, 2026-12-23). OpenDota's default `significant=1` is kept.
4. **Old build output:** `src/dist/TrackerUI.exe` and `src/build/TrackerUI/` from November 2025 are still on disk. They are ignored by git. Delete them, and never share an old `.exe` built by the earlier `SabreTracker3.spec`, which copied `.env` into the bundle.
5. **Riot development keys expire every 24 hours**, so the League tab needs a fresh key each day until a production key is used.
