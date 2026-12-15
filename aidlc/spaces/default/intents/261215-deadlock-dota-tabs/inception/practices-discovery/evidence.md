# Evidence: Practices Discovery

Lead: `aidlc-pipeline-deploy-agent`. Collaborators: off for this scope, so no
support reviews ran; the lead's draft and the interview settle the practices.

## What Was Inspected

### Reverse-engineering artifacts (`aidlc/spaces/default/codekb/Sabre-Tracker/`)

| Artifact | Used for |
|---|---|
| `code-structure.md` | Flat `src/` layout with no package, three PyInstaller spec files, naming and error-handling patterns, no test files |
| `technology-stack.md` | Python 3.13 (unpinned), Windows desktop, tkinter, pandas, matplotlib, requests; PyInstaller undeclared; no test, lint, format, type-check or CI tooling |
| `dependencies.md` | `requirements.txt` contents, unused `pygsheets` and redundant `dotenv` (both slow a CI install), PyInstaller missing from the manifest, specs pulling in `src/.env` |
| `code-quality-assessment.md` | Zero tests, no CI, no linter; `TrackerUI.py` builds the window at import time so it cannot be tested headless; `LeagueTracker.py` functions are test-ready with stubs; spec files bundle `.env` |
| `architecture.md` | Two-layer desktop app (UI over data module), threading model, DataFrame as the UI contract, suggested split into per-game tabs |
| `business-overview.md` | Single-user personal app; League works end to end; this work adds Deadlock and Dota 2 tabs plus GitHub tests; learning/portfolio project |

### Git history and branches (read-only)

- `git log`: 17 commits on `main` from 2025-10-23 to 2026-12-15, all by the
  same developer (two author names, `Christoph2209` and `Chris`, one person;
  `Chris` commits look like GitHub web edits such as "Update README.md").
  Short informal messages ("hehe", "s", "new update"). No merge commits.
- `git branch -a`: local `main` tracking `origin/main`; one local branch
  `second` (never pushed, never merged) holding a revert experiment, a
  committed `.exe`, and GitHub Desktop stash commits.
- `git remote -v`: one remote, `origin` on GitHub.
- `git tag -l`: no tags, so no versioned releases so far.
- HEAD: `f59c1991c98100e5c175b4bf124a8e685cb67426`.

### CI and build configuration

- No `.github/workflows/` and no other pipeline file.
- PyInstaller specs: `SabreTracker3.spec` (repo root), `src/SabreTracker3.spec`
  and `src/TrackerUI.spec`. `src/SabreTracker3.spec` builds a windowed
  `SabreTracker3.exe` from `TrackerUI.py` and copies `icon.png` and `.env` into
  the bundle.
- Working tree (uncommitted): built `.exe`, PyInstaller `build/` output,
  `__pycache__` and `.idea/` files are staged for removal from git; `.gitignore`
  now ignores `build/` and `dist/` with the note "publish the .exe as a GitHub
  Release instead", and allows a `.env.example`.

### Earlier stages of this work

- `ideation/feasibility/constraint-register.md`: C8 (tests run on GitHub on
  every push without network access), C10 (one developer decides), C11 (no
  deadline), C14 (secrets never bundled into the `.exe` or committed; source is
  a framework guardrail, not the developer's own words).

### Framework defaults (suggestions, not team facts)

- `aidlc/spaces/default/memory/org.md`: trunk-based on `main`, squash per piece
  of work, test-after when nothing is affirmed, deploy on merge to staging with
  a manual production gate, defer to project linter config.
- `aidlc/spaces/default/memory/team.md`: empty (first run).

Not read: `src/.env` (secret), and AI-DLC's own install files.

## What Was Inferred

| Area | Inference | Confidence |
|---|---|---|
| Way of Working | Solo developer, commits directly to `main`, pushes to GitHub, no pull requests | High (history) |
| Way of Working | Integration branch is `main` | High |
| Walking Skeleton | The app already runs end to end for League, so the integration risk is in the new tabs, not the base app | Medium |
| Testing Posture | No testing habit exists yet; tests target data modules with saved sample responses, never the window | High for "none today"; medium for the approach |
| Deployment | Local PyInstaller build of a Windows `.exe`; moving from committing the `.exe` to GitHub Releases | High for local build; medium for Releases (uncommitted `.gitignore` note only) |
| Deployment | No single agreed spec file or build command | High |
| Code Style | Informal PEP 8-like snake_case, docstrings, no tooling | High |

In the lead draft, Methodology was `test-after`, taken from the framework
default because no existing tests showed a habit. The interview confirmed it
(Q4).

## Interview Decisions

From `practices-discovery-questions.md`, answered by the developer:

| Q | Topic | Answer | Effect on the practices |
|---|---|---|---|
| Q1 | How work reaches `main` | B: a short-lived branch and a pull request per piece of work; tests pass on GitHub before it lands | `Changes reach main: by pull request`; replaces the direct-to-`main` habit seen in history |
| Q2 | How finished work lands | A: one combined commit per piece of work | Squash merge into `main` |
| Q3 | Thin end-to-end slice first | A: yes, a bare Deadlock tab first | Walking skeleton on: player lookup, a few games, one tile, one card, one chart, one test passing on GitHub |
| Q4 | Tests before or after code | A: after, straight away | `Methodology: test-after`; layer-by-layer ordering |
| Q5 | Strictness of the GitHub run | A: tests must pass; no coverage minimum | Pull request blocked on test failure; no coverage floor |
| Q6 | Test tool | C: no preference, pick the simplest | Lead chose pytest (least code per test, most common for Python) |
| Q7 | Building and sharing the `.exe` | B: build by hand, upload to a versioned GitHub Release | Settles the uncommitted `.gitignore` note; no automated `.exe` build |
| Q8 | The real build file | A: `src/SabreTracker3.spec`; delete the other two; build command goes in the README | Single build path |
| Q9 | API key hard rule | A: yes, a hard rule; keys read from a file next to the `.exe` or the user's settings | One Mandated and one Forbidden rule in `discovered-rules.md`; the `.env` line in `src/SabreTracker3.spec` must be removed |
| Q10 | Formatter and linter on push | A: Black and Ruff; problems fail the GitHub run | Style checks run in CI and block pull requests |

Lead integration: the pipeline-deploy lead folded these answers into
`team-practices.md` and `discovered-rules.md`. No support contributions exist
because collaborators are off.

## Unresolved Uncertainty

- The local `second` branch (a revert experiment, a committed `.exe` and GitHub
  Desktop stash commits) was never merged. This work does not touch it, and the
  developer has not said whether to keep it or delete it.
- Branch names for each piece of work and the version-number scheme for
  GitHub Releases (for example `v0.2.0`) were not discussed. Both are left to
  the pieces of work that set up CI and the README.
- The README build command and the deletion of the two extra spec files are
  agreed but not done yet; they belong in a Construction piece of work.
