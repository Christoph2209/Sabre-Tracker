# CI Configuration

## Inputs

- **Build and Test:**
  - `construction/build-and-test/build-and-test-summary.md`: the Target Verification Matrix; its CI row (TC-CI) is owned by this stage.
  - `construction/build-and-test/test-results.md`: the commands that passed, 232 tests.
- **Code Generation** (`construction/<unit>/code-generation/code-summary.md`):
  - U1 created `.github/workflows/checks.yml` and `pyproject.toml` (Black line length 100, Ruff, pytest paths).
  - U3 narrowed the exclusions so only the paused `ValorantTracker.py` is left out.
  - U5 added `pyinstaller` to `requirements-dev.txt`, and its `tests/u5/test_build_setup.py` checks the spec file.
- **Your answers** in `ci-pipeline-questions.md`:
  - Q1 B: no GitHub rule; you check the green tick by hand before merging.
  - Q2 A: no `.exe` build on GitHub.
  - Q3 A: no dependency audit for now.
- **Infrastructure design:** none in this plan. The app is a desktop program with no server.

## Pipeline: `.github/workflows/checks.yml`

| Setting | Value | Why |
|---|---|---|
| Tool | GitHub Actions | It's where the repository lives; team practice (Q1, Q5 of Practices Discovery) |
| Triggers | `push` (every branch), `pull_request` | Team practice: tests run on every push and every pull request |
| Permissions | `contents: read` | The job only reads code. It gets no write token |
| Runner | `ubuntu-latest`, Python 3.13 | Matches `.venv`. The tests use no Windows API, network or display |
| Time limit | `timeout-minutes: 10` (**added in this stage**) | The run takes about a minute; a stuck run stops instead of using minutes |
| Cache | pip cache keyed on `requirements.txt` and `requirements-dev.txt` | Faster installs |
| Secrets | none | No step needs a key. Tests use saved sample replies (`tests/fixtures/`). No `.env` exists on GitHub |

### Steps, in order

| # | Step | Command | Fails the run when |
|---|---|---|---|
| 1 | Checkout | `actions/checkout@v4` | — |
| 2 | Python 3.13 | `actions/setup-python@v5` | — |
| 3 | Install dependencies | `pip install -r requirements-dev.txt` | a package can't be installed |
| 4 | Black | `black --check src/sabre_tracker tests` | any file would be reformatted |
| 5 | Ruff | `ruff check src/sabre_tracker tests` | any lint finding |
| 6 | Tests | `python -m pytest tests -q` | any test fails or errors |
| 7 | App imports (**added in this stage**) | `python -c "import sys; sys.path.insert(0, 'src'); import sabre_tracker.app"` | the app, with all three tabs, cannot be imported |

Steps 4–7 together are the recorded project check (`verification-command.txt`). Each step uses the runner's Python instead of `.venv/Scripts/python.exe`.

### What changed in this stage

- **Added the `App imports` step.** Build and Test's recorded check has four parts, but CI ran only three of them. A broken import in a tab that no test imports (for example a typo in `league_tab.py`) would have passed CI.
- **Added `timeout-minutes: 10`.**
- **Checked locally:**
  - The YAML parses, with steps `[checkout, setup-python, Install dependencies, Black, Ruff, Tests, App imports]` and a time limit of 10.
  - The import command prints `import ok`.

### Left as it is, on purpose

- **Runs twice for a pushed branch with an open pull request** (once for `push`, once for `pull_request`). That's a few extra minutes on a free plan. Limiting `push` to `main` would stop the check on branches without a pull request, and the team practice asks for both.
- **No `.exe` build job** (Q2 A). The PyInstaller build stays by hand, from `src/` with `src/SabreTracker3.spec`, as in `construction/build-and-test/build-instructions.md`. On every run, the spec file is checked by `tests/u5/test_build_setup.py`: the entry script exists, the icon is bundled, and no `.env` or key is named.
- **No dependency audit** (Q3 A).
- **No coverage tool.** There is no coverage floor (team testing posture, Q5 A).

## Branches and merging

- **Strategy:** GitHub Flow. Each piece of work goes on its own branch from `main`, then through a pull request, then a **squash merge** into `main` (team Way of Working, Q1–Q2).
- **Current branch:** `deadlock-dota-tabs`, pushed to `origin` at `c83695b`. It has no pull request yet, and nothing from this work after `c83695b` is committed.
- **Merge rule (Q1 B):** GitHub does not block the merge button. Before you press **Squash and merge**, check that the pull request shows the green **checks** tick for its latest commit. Do not merge on a red cross or while the check is still running (yellow dot).
- **Rollback:** revert the squash commit on `main`. That's one commit per piece of work, so one revert removes it.

## Artifacts and releases

- **Artifact store:** none. CI uploads nothing.
- **Release** (team Deployment practice, unchanged):
  1. Build by hand from `src/`.
  2. Run the smoke check: start the `.exe` with a `.env` next to it, and look up a player on each tab.
  3. Upload `SabreTracker3.exe` to a GitHub Release with a version number.
  4. Never commit `.exe`, `build/` or `dist/`.

## Known risks

- **tkinter on the runner:** the `App imports` step imports `tkinter` and matplotlib's Tk backend on Ubuntu. The Python from `actions/setup-python` normally includes tkinter, and importing it needs no display, because no window is made at import time (`tk.Tk()` is only called inside `app.main()`). This has not run on GitHub yet. The first push after this change shows the result. If it fails with `No module named '_tkinter'`, add a step `sudo apt-get install -y python3-tk` before it.
- **The first run of the new steps happens on GitHub,** after you commit and push. Nothing from this work is committed yet. Committing is yours to ask for.
