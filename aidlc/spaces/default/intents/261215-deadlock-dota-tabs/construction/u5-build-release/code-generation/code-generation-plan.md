# Code Generation Plan: u5-build-release

## Summary

- Builds: a working Windows `.exe` build of the new three-tab app. `src/SabreTracker3.spec` becomes the only build file. It points at `python -m sabre_tracker`'s entry and bundles no key or `.env`. The README covers setup, running, building, where keys go, and the release smoke check.
- Touches:
  - `src/SabreTracker3.spec`, `README.md`, `requirements.txt` and `requirements-dev.txt` are changed.
  - `tests/u5/` is new.
  - The root `SabreTracker3.spec` and `src/TrackerUI.spec` are deleted.
- Tests: about 10 pytest tests check the build setup with no build, no network and no display:
  - The spec bundles no `.env`, and its entry point exists.
  - Only one spec is left.
  - A frozen `.exe` reads its key from the folder next to it.
  - The requirements no longer list unused packages.

Inputs:
- `unit-of-work.md` (U5) and `unit-of-work-story-map.md` (U5 rows).
- `components.md` (App, which owns the build setup, and Settings, which owns runtime keys).
- `requirements.md` (FR9.1–FR9.4, NFR4, NFR8).
- The team Deployment practice (build by hand from `src/SabreTracker3.spec` only, releases on GitHub, no key ever bundled, and the smoke check).
- The project rules (NEVER bundle or commit an API key or `.env`; ALWAYS read keys at runtime).

The Testing Contract is test-after: build each layer, then write and run its tests before the next layer.

Brought files this unit changes, and why:
- The person's approved requirements FR9.1 and FR9.2, and unit U5, name these changes:
  - deleting the root `SabreTracker3.spec` and `src/TrackerUI.spec`;
  - changing `src/SabreTracker3.spec`, `README.md` and `requirements.txt`.
- Since U3, the spec points at a deleted file, so the `.exe` cannot be built without this change.
- `.gitattributes`, `.gitignore`, `src/.env`, `src/favicon.ico` and `src/icon.png` are left as they are. `.gitignore` already ignores `.env`, `build/` and `dist/`.

## Steps

- [x] **Step 1: Test runner ready for this unit** (FR10.2)
  - Create `tests/u5/__init__.py`.
  - Check that `".venv/Scripts/python.exe" -m pytest tests/u5 -q` runs. It collects zero tests at this point.
  - Check that `tests/u1` to `tests/u4` are still green.

- [x] **Step 2: One build file, pointed at the new app, with no key — implement** (FR9.1, FR9.2, NFR4)
  - In `src/SabreTracker3.spec`:
    - The entry script becomes `sabre_tracker/__main__.py`, with `pathex=['.']`, so the `sabre_tracker` package is found from `src/`.
    - `datas` keeps `('icon.png', 'src')`, which `app._find_icon` looks for inside the bundle. The `('.env', '.')` line is removed.
    - The `.exe` name `SabreTracker3`, `console=False` and `icon=['favicon.ico']` stay as they are.
  - Delete the root `SabreTracker3.spec` and `src/TrackerUI.spec`.
  - Leave `src/ValorantTracker.py` as it is. It is not part of the build.

- [x] **Step 3: Runtime key file — implement** (FR9.4, NFR4)
  - No code change is expected. `settings._key_file_dir()` already returns the `.exe`'s folder when frozen and `src/` from source (built in U3).
  - Step 4 adds the missing test for the frozen case.
  - If the check finds a gap, fix it in `settings.py` only.

- [x] **Step 4: Build setup and runtime key — tests** (FR9.1, FR9.2, FR9.4, NFR4)
  - `tests/u5/test_build_setup.py` reads files as text and never runs PyInstaller:
    - `src/SabreTracker3.spec` is the only `*.spec` in the repository, outside `build/`, `dist/` and `.venv/`.
    - The spec names no `.env` or key file in its `datas`, or anywhere in the file.
    - The spec's entry script exists, and it is the package's `__main__.py`.
    - The spec still bundles `icon.png` where `app._find_icon` looks for it (`src/icon.png` inside the bundle).
  - `tests/u5/test_runtime_key.py`:
    - When `sys.frozen` is set and `sys.executable` points into a temporary folder, `key_file_path()` is `<that folder>/.env`.
    - A key in that file is read.
    - No `.env` in that folder means `MissingApiKey` names that folder.
    - From source (not frozen), the key folder is `src/`.
  - Run `".venv/Scripts/python.exe" -m pytest tests/u5 -q`.

- [x] **Step 5: Requirements — implement** (unit-of-work U5)
  - `requirements.txt`:
    - Remove `pygsheets`, which nothing imports.
    - Remove the `dotenv` package, which is an old stand-in for `python-dotenv`.
    - Keep `python-dotenv`, because the paused `src/ValorantTracker.py` still imports it.
    - Keep `requests`, `pandas`, `pillow` and `matplotlib` at their current pins.
  - `requirements-dev.txt`: add `pyinstaller`.

- [x] **Step 6: Requirements — tests** (unit-of-work U5)
  - In `tests/u5/test_build_setup.py`:
    - `requirements.txt` lists no `pygsheets` and no bare `dotenv`.
    - Every third-party package that `src/sabre_tracker` imports is listed. The test checks the package's own import lines against the requirements, mapping `PIL` to `pillow`.
    - `requirements-dev.txt` lists `pyinstaller`, `pytest`, `black` and `ruff`.
  - Run `".venv/Scripts/python.exe" -m pytest tests/u5 -q`.

- [x] **Step 7: README** (FR9.3)
  - Rewrite `README.md`, keeping its opening line and its privacy promise (nothing is sent to the author).
  - Add these sections:
    - **What it tracks:** League of Legends, Deadlock and Dota 2. Valorant is paused.
    - **Setup:** Python 3.13, then `python -m venv .venv` and `pip install -r requirements-dev.txt`.
    - **Run:** from `src/`, `python -m sabre_tracker`.
    - **API keys:**
      - The Riot key goes on a `riot_api_key=<key>` line in a `.env` file.
      - From source, that file is `src/.env`. For the built app, it sits next to `SabreTracker3.exe`.
      - Riot development keys expire every 24 hours.
      - Deadlock and Dota 2 need no key.
      - Never commit or share the `.env` file.
    - **Steam ID:** use the friend code or the 17-digit ID, and make sure Dota 2's "Expose Public Match Data" is on.
    - **Build:** from `src/`, `pyinstaller SabreTracker3.spec`. The `.exe` lands in `src/dist/`, and `build/` and `dist/` are never committed.
    - **Release:** upload the `.exe` to a GitHub Release with a version number, without a `.env`.
    - **Smoke check before a release:** start the built `.exe` with a `.env` next to it, look up a player on each tab, and check that the tiles, cards and charts appear.
    - **Checks:** the commands GitHub runs (pytest, Black, Ruff).

- [ ] **Step 8: Run everything, build once, and the manual check** (NFR5, NFR6, NFR8)
  - Run the recorded check from the workspace root: pytest on `tests`, Black and Ruff on `src/sabre_tracker tests`, and the headless import of `sabre_tracker.app`.
  - Build once from `src/` with `"../.venv/Scripts/python.exe" -m PyInstaller SabreTracker3.spec`, after installing `pyinstaller` into `.venv` from `requirements-dev.txt`. Then confirm:
    - the build finishes;
    - `src/dist/SabreTracker3.exe` exists;
    - no `.env` was copied into `build/` or `dist/`.
  - Don't commit the build output, and don't start the `.exe` with a real key here.
  - Manual check for the person: put a `.env` next to the `.exe`, start it, look up a player on each tab, and check the tiles, cards and charts.

## Assumptions

- PyInstaller has no version pin in `requirements-dev.txt`, the same as the other dev tools.
- The `.exe` keeps the name `SabreTracker3` so that existing users recognise it. Renaming it would be a separate choice.
- The single build in Step 8 is a check that the spec works, not a release. Uploading a GitHub Release stays a manual step for the person, as the team Deployment practice says.
- This unit fixes the build that U3 broke. The bugfix scope's targeted regression is the Step 4 test that the spec bundles no `.env` and names an entry point that exists, and the U1–U4 suites stay green.

## Traceability

| Step | Requirements |
|---|---|
| 1 | FR10.2 |
| 2 | FR9.1, FR9.2, NFR4 |
| 3–4 | FR9.1, FR9.2, FR9.4, NFR4 |
| 5–6 | unit-of-work U5 (requirements lists) |
| 7 | FR9.3 |
| 8 | NFR5, NFR6, NFR8 |

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "team",
  "ordering": "implement each testable layer (a game data module, then the shared formatting helpers it uses), then write and run that layer's tests before starting the next layer.",
  "scope": "bugfix",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "We write tests straight after the code they cover (Q4).\n\n- **Methodology**: test-after\n- **Methodology evidence**: the developer chose \"write a piece of code, then\n  its tests straight away\" (Q4 A). The project has no tests today, so there\n  was no earlier habit to keep or change.\n- **Ordering**: implement each testable layer (a game data module, then the\n  shared formatting helpers it uses), then write and run that layer's tests\n  before starting the next layer.\n- Test tool: **pytest**. The developer had no preference and asked for the\n  simplest option (Q6 C); pytest needs the least code per test and is the most\n  common choice for Python.\n- Tests run on GitHub on every push and on every pull request, and must pass\n  before a pull request lands on `main` (Q1, Q5).\n- No minimum coverage percentage (Q5 A). Every new data module still gets\n  tests for its happy path and at least two error or edge cases.\n- Tests use no network and no display: every call to a game service uses a\n  saved sample response, and tests never open the tkinter window (feasibility\n  constraint C8).\n- Test targets are the data modules (`LeagueTracker.py` and the new Deadlock\n  and Dota 2 modules) and pure formatting helpers. The tkinter window itself is\n  not unit tested.\n- Existing League behaviour must keep working after each change."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Include a targeted regression for the bug or vulnerability.",
      "Keep the existing test suite green."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:64c2f4ccad36c09b1a321088a08b9c6e0f3e0a5101577ac11af365f79cab6c07",
  "contract_sha256": "sha256:d17be462b275114abe87934665658052ae9a848ae156efb53498c892734f69e4"
}
```
