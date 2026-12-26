# Quality Gates

These are the gates a change passes before it lands on `main`. Each one comes from a target in the Build and Test Target Verification Matrix (`construction/build-and-test/build-and-test-summary.md`) or from a team practice, and each uses the same command that passed in `construction/build-and-test/test-results.md`.

| Gate | Criterion | Enforced by | Command | Source | Blocks |
|---|---|---|---|---|---|
| Format | No file would be reformatted | CI step `Black` | `black --check src/sabre_tracker tests` | team Code Style; TC-STYLE | the run turns red |
| Lint | Zero Ruff findings | CI step `Ruff` | `ruff check src/sabre_tracker tests` | team Code Style; TC-STYLE | the run turns red |
| Tests | 100% of tests pass (232 today), with no network and no display | CI step `Tests` | `python -m pytest tests -q` | TC-SUITE-GREEN, TC-REGRESSION, TC-NO-NET-NO-DISPLAY | the run turns red |
| App imports | The app and all three tabs import | CI step `App imports` | `python -c "import sys; sys.path.insert(0, 'src'); import sabre_tracker.app"` | recorded project check, last part | the run turns red |
| Build setup | The spec's entry exists, the icon is bundled, no `.env` or key is named | inside `Tests` (`tests/u5/test_build_setup.py`) | as above | FR9.1, FR9.2, NFR4 | the run turns red |
| Merge | A pull request is squash-merged only on a green **checks** tick for its latest commit | **you, by hand** (Q1 B): no GitHub rule | — | team Way of Working (Q1, Q2) | your own check before **Squash and merge** |
| Release smoke check | The built `.exe` starts and shows tiles, cards and charts on each tab | **you, by hand**, before uploading a Release | see `build-instructions.md` section 6 | team Deployment | no Release is uploaded until it passes |

## Not gated, by your choice

| Possible gate | Decision | Answer |
|---|---|---|
| A GitHub rule that blocks merging on a red check | Not used. You check the tick yourself | Q1 B |
| `.exe` builds on GitHub | Not used. Build by hand; the spec file is checked by the build-setup tests | Q2 A |
| Dependency security audit | Not used for now | Q3 A |
| Coverage percentage | No floor | team Testing Posture (Q5 A) |

## Build and Test targets → CI

| Target ID | Build and Test verdict | In CI |
|---|---|---|
| TC-SUITE-GREEN | Met | `Tests` |
| TC-REGRESSION | Met | `Tests` (`test_arena_match_becomes_a_row_instead_of_raising`, `tests/u5/test_build_setup.py`) |
| TC-VOLUME | Met | `Tests` (the tests run; their count is not a CI check) |
| TC-INTEGRATION | Met | `Tests` plus `App imports` |
| TC-EDGE-CASES | Met | `Tests` |
| TC-NO-NET-NO-DISPLAY | Met | `Tests` on a runner with no display and no key. A test that reached the network would make the run depend on outside services, so the blocked local run stays the proof |
| TC-STYLE | Met | `Black` and `Ruff` |
| TC-CI | N/A, owned by this stage | **Met by this stage's setup:** all four parts of the recorded check run on every push and pull request. The green run on GitHub happens after this work is committed and pushed. Blocking the merge is by hand (Q1 B) |

## When a gate fails

- **Black:** run `".venv/Scripts/python.exe" -m black src/sabre_tracker tests` locally, then commit.
- **Ruff:** run `".venv/Scripts/python.exe" -m ruff check src/sabre_tracker tests`, and fix what it names (`--fix` for safe fixes).
- **Tests:** run `".venv/Scripts/python.exe" -m pytest tests -q` locally, and fix the code, not the test, unless the test is wrong.
- **App imports:** run the same command locally. If it passes locally but fails only on GitHub with `_tkinter`, see the known risk in `ci-config.md`.
- **Never** weaken a gate to get a green run, for example by excluding a file from Ruff or skipping a test.
