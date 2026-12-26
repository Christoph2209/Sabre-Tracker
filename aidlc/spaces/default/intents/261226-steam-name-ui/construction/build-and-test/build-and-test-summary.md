# Build and Test Summary: Steam name search and a livelier look

The `.exe` builds and starts, and all 352 tests pass. Details are in `test-results.md`.

## Test types

- Unit tests with saved sample replies: 120 for this work, 232 from before.
- One-off checks: the live Deadlock and OpenDota services, and starting the built `.exe`.
- The Minimal test strategy writes no separate integration, performance or security test files.

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| T1 tests | Testing Contract | One test per testable requirement; existing suite passes | 120 new and 232 existing tests pass | `test-results.md` | build-and-test | Met |
| T2 readable text | NFR2 | At least 4.5:1 | Every palette passes on flat, gradient and patterned backgrounds | `tests/u6/test_theme.py` | build-and-test | Met |
| T3 time limits | NFR1 | Every request has a time limit | 15 seconds at most per try | `src/sabre_tracker/http.py`, `MAX_TIMEOUT` | build-and-test | Met |
| T4 list length | FR1.4 | At most 20 players | 20 | `tests/u6/test_player_search.py`; live search | build-and-test | Met |
| T5 tile count-up | FR6.2 | Within 1 second | Set to 0.7 seconds | `src/sabre_tracker/ui/widgets.py`, `COUNT_UP_SECONDS` | build-and-test | Met |
| T6 graph draw-in | FR8.1 | Under 1 second | Set to 0.7 seconds | `src/sabre_tracker/ui/charts.py`, `DRAW_IN_SECONDS` | build-and-test | Met |
| T7 faster start | FR10 | Median at most half of "before" | 0.567 s against 1.276 s, a ratio of 0.44 | Measured in Code Generation, not repeated here; `code-summary.md` | code-generation | Met |
| T8 CI before merge | Testing Contract note | Tests run on GitHub before merge | The plan runs no CI Pipeline. The existing GitHub checks run on the pull request | `.github/workflows/` | none | N/A |

T5 and T6 are the durations set in the code, not timed on screen. For T7, "before" was recreated by loading the libraries first in the new code.

## Readiness

- **Build:** ready.
- **Tests:** ready.
- **Release:** do the smoke check in `README.md` with the built `.exe` first, including League with a real key and opening a game screen.

## Known limits

- The Dota 2 lead graph shows only for matches OpenDota has read in full. The two live games checked had none.
- `src/dist/TrackerUI.exe` is an old build from November 2025. This work did not check it, and it should not be shared.
