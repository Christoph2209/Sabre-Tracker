## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-15T20:10:10Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | requirements.txt (added line `matplotlib~=3.10.7`) vs aidlc/spaces/default/intents/261215-deadlock-dota-tabs/construction/u1-deadlock-skeleton/code-generation/source-manifest.json | The Deadlock tab imports matplotlib, so the dependency is needed. But requirements.txt is not listed in the source manifest's writes, so the change is unclaimed. The working tree also shows unrelated edits to src/LeagueTracker.py, src/TrackerUI.py and .gitignore that the manifest does not claim (they may predate this unit). | Add requirements.txt to the manifest, or note in code-summary.md that the matplotlib line is part of U1. Confirm the League script and .gitignore edits belong to earlier work and are kept out of the U1 pull request. | New |
| R-02 | Minor | src/sabre_tracker/cache.py (MatchCache) and src/sabre_tracker/games/deadlock.py | MatchCache is built and tested but nothing in U1 calls it. This matches the U1 and U2 split (U2 wires item details through MatchCache), so it is not a defect. It is dead code until U2. | Mention in code-summary.md that MatchCache is deliberately unused until U2, so a reader does not take it for a missed wiring. | New |
| R-03 | Minor | src/sabre_tracker/ui/tabs/deadlock_tab.py > `_show_error` | Every error, including "service can't be reached" and "busy", ends with "Check the Steam ID and try again." That advice is misleading for outages. The tab code has no automated tests, which fits the stated posture. | Show the Steam ID hint only for NoGamesFound. Leave outage messages as they are. | New |
| R-04 | Minor | src/sabre_tracker/ui/tabs/deadlock_tab.py > `_load` | The worker thread calls `self.after(...)` on a widget. This works in practice, but tkinter is only safely called from the main thread. If the window is closed mid-search it can raise. | Guard against a closed window, for example by catching `RuntimeError` or `tk.TclError`. Optional for the skeleton. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| python -m pytest tests/u1 -q | 69 passed in 1.36s (full `tests` also 69 passed) | Passes. Every data component has a happy path and two or more error or edge tests (deadlock 13, http 11, settings 10, cache 7, format 5). |
| black --check src/sabre_tracker tests/u1 | 19 files would be left unchanged | Passes. |
| ruff check src/sabre_tracker tests/u1 | All checks passed! | Passes. |
| python -c "import sys; sys.path.insert(0,'src'); import sabre_tracker.app" | Exit 0, no output, no window | The window is built only in `app.main()`. Importing the module does not open one. |

### Summary

U1 meets its stated scope (U1 section of unit-of-work.md). Cache and settings writes go through `write_json_atomic`. API keys are read only in `load_api_key`, and no code reads `.env` anywhere else. Network calls run on a daemon thread and results return through `after`. Tests are offline and import no tkinter. The CI workflow runs Black, Ruff and pytest. Only minor findings remain (an unclaimed requirements.txt change, MatchCache unused until U2, a misleading error hint, and an unguarded `after` call), none of them blocking.
