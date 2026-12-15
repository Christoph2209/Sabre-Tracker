# Practices Discovery Questions

Only what the code and git history could not settle. See `evidence.md` for what was found.

## Q1. [Release engineer] How should new work reach `main`?

A. Keep committing straight to `main`, as today; GitHub runs the tests after each push
B. A short-lived branch per piece of work and a pull request, so tests pass on GitHub before it lands
C. Straight to `main` for small fixes, a pull request for each new tab
D. Not yet defined
X. Other (please specify)

[Answer]: B

## Q2. [Release engineer] When a piece of work is finished, how should it land on `main`?

A. As one combined commit per piece of work (tidy history)
B. Keeping every small commit as it was made
C. No preference
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q3. [Release engineer] Build a thin end-to-end slice first? A walking skeleton is a minimal version that runs the whole way through, built first to prove the pieces connect before the real features go in.

A. Yes: first a bare Deadlock tab that looks up a player, loads a few games, shows one tile, one card and one chart, with one test passing on GitHub; then fill it in
B. No: build the Deadlock tab fully, then the Dota 2 tab
C. Not yet defined
D. Not applicable
X. Other (please specify)

[Answer]: A

## Q4. [Release engineer] When do you write tests: before or after the code?

A. After: write a piece of code, then its tests straight away
B. Before: write a failing test first, then the code that makes it pass
C. Mixed: a test describing what the tab should show first, smaller tests after the code
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q5. [Release engineer] How strict should the GitHub test run be?

A. Tests must pass; no minimum coverage
B. Tests must pass and cover at least a set share of the data code (for example 60% or 80%)
C. Just report results; a failure does not block anything
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q6. [Release engineer] Which test tool?

A. pytest (common for Python, short test files)
B. Python's built-in `unittest` (nothing extra to install)
C. No preference; pick the simplest
D. Not yet defined
X. Other (please specify)

[Answer]: C

## Q7. [Release engineer] How should the `.exe` be built and shared?

A. Keep building it by hand on my PC when I want a new version
B. Build it by hand and upload it to a GitHub Release with a version number
C. Have GitHub build the `.exe` automatically and attach it to a Release when I tag a version
D. Not yet defined
X. Other (please specify)

[Answer]: B

## Q8. [Release engineer] Which build file is the real one? (Three `.spec` files overlap today.)

A. `src/SabreTracker3.spec`; delete the other two and write the build command in the README
B. The root `SabreTracker3.spec`; delete the other two
C. Leave all three as they are
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q9. [Release engineer] Should "never put the API key inside the `.exe` or into git" be a hard rule for this project? (Today two build files copy `.env` into the `.exe`.)

A. Yes, a hard rule: keys are read from a file next to the `.exe` or the user's own settings, never bundled
B. No hard rule: fine for my own private copy, never for a shared copy
C. Decide later
D. Not applicable
X. Other (please specify)

[Answer]: A

## Q10. [Release engineer] Should a code formatter or checker run on every push?

A. Yes: auto-format with Black, check with Ruff, and fail the GitHub run on problems
B. Format locally only; GitHub does not check style
C. No style tooling for now
D. Not yet defined
X. Other (please specify)

[Answer]: A
