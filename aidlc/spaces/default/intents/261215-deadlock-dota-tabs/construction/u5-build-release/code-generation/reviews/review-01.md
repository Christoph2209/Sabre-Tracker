## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-23
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | src/dist/TrackerUI.exe and src/build/TrackerUI/ (ignored build output, Nov 2025) | An old executable built by the previous spec is still on disk. You told me that old spec copied `.env` into the bundle. I could not confirm this: the saved `.env` check of its build list found no `.env` entry, and the old spec in git has `datas=[]`. The file is ignored by git, so it is not in the repository, but it could still be shared or uploaded to a Release by mistake. | Treat it as possibly holding a live Riot key. Delete `src/dist/TrackerUI.exe` and `src/build/TrackerUI/`. Rotate the Riot key if the file was ever sent to anyone. Only release the new `SabreTracker3.exe`. | New |
| R-02 | Minor | README.md > Smoke check before a release | The smoke check with a real key on the built `SabreTracker3.exe` has not been run by a person. Only the build list was checked: it contains `srcicon.png` and the `sabre_tracker` modules and no `.env`. | Run the smoke check once (key next to the exe, a lookup on all three tabs) before the first Release. | New |
| R-03 | Minor | README.md > Setup and Run | Setup says to install Python 3.13 and run `python -m sabre_tracker` from `src`. Nothing in the repository pins 3.13, so I could not confirm that version. The intro still describes League as the first tab and Valorant as paused, which is correct. | Confirm 3.13 is the version used to build and tested, or word it as "3.13 or newer". | New |
| R-04 | Minor | requirements.txt, requirements-dev.txt | `dotenv~=0.9.9` and `pygsheets` were removed. No module in `src/sabre_tracker` imports them. `python-dotenv` is kept for `ValorantTracker.py`. `pyinstaller` and the other dev tools are unpinned in the dev file. | None needed. Optionally pin `pyinstaller` so a later build matches this one. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| pytest tests -q | 232 passed in 1.28s | The u5 tests make real assertions about the spec text, the entry point, the icon destination, the requirements and the frozen key folder. They use no network or display. |
| black --check src/sabre_tracker tests | 43 files would be left unchanged | Pass |
| ruff check src/sabre_tracker tests | All checks passed | Pass |
| import sabre_tracker.app from src | IMPORT_OK | The entry point imports with `pathex` pointing at `src`. |
| git diff --cached --stat | Empty | Nothing is staged. `.gitignore` covers `.env`, `build/` and `dist/`, and `git ls-files` lists no `.env`, build or dist files. |
| Spec check | Pass | `src/SabreTracker3.spec` has `datas=[('icon.png','src')]`, which becomes `<bundle>/src/icon.png` where `_find_icon` looks. It names no `.env` or key file. The build list for the new exe confirms the icon, with no `.env`. |
| Key folder check | Pass | When frozen, `_key_file_dir` returns the folder holding `sys.executable`, so the key is read from next to the `.exe`. The README says the same. |

### Summary

The build setup is sound. The spec bundles no key and no `.env`, the entry point and icon are placed where the code looks for them, the README matches the code, and the full recorded check passes. The one thing for the person to act on is the leftover `TrackerUI.exe` from the old spec, which should be deleted and treated as a possible key leak. The real-key smoke run on the new exe is still to be done.
