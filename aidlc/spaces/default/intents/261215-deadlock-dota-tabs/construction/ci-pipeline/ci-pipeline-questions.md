# CI Pipeline Questions

Most of the setup is already decided:

- **Tool:** GitHub Actions, in `.github/workflows/checks.yml` (written in the first piece of work).
- **Branches:** each piece of work on its own branch, reaching `main` through a pull request with a squash merge.
- **Checks:** Black, Ruff and the tests run on every push and pull request.
- **Release:** a hand-built `.exe` uploaded to a GitHub Release.
- **Artifact store:** none. Nothing is uploaded automatically.

These questions cover only what no earlier answer settles.

## Q1. [Release engineer] How should "a pull request only lands when the checks pass" be enforced?

Your team practice says a pull request lands on `main` only after the tests and style checks pass on GitHub. GitHub can enforce this with a rule on `main` that blocks the merge button until the check is green. On a private repository, that rule needs a paid GitHub plan; on a public repository it is free. Without the rule, the check still runs and shows a red cross or green tick, but nothing stops a merge.

A. Turn on the GitHub rule for `main` (the repository is public, or you have a plan that allows it). I write the exact clicks in the setup notes.
B. No rule. I check the green tick myself before merging.
C. Turn on the rule if GitHub allows it, otherwise check by hand. I write both in the setup notes.
X. Other (please specify)

[Answer]: B (No rule, check by hand)

## Q2. [Release engineer] Should GitHub also check that the `.exe` still builds?

The build is done by hand on your PC (team practice), so today nothing on GitHub would notice a change that breaks the PyInstaller build. A Windows job could run the same build on each pull request to `main`. It takes about 3–5 minutes and keeps the `.exe` only as a temporary download for checking, never as a Release.

A. No. Keep building only by hand, and rely on the build-setup tests (`tests/u5/test_build_setup.py`), which already check the spec file.
B. Yes. Add a Windows job that builds the `.exe` on pull requests to `main` only, keeping it as a download for 7 days.
C. Yes, but only when I start it by hand from the Actions tab.
X. Other (please specify)

[Answer]: A (No, by hand only)

## Q3. [Release engineer] Should GitHub check the dependencies for known security problems?

A tool such as `pip-audit` compares `requirements.txt` with a public list of known security problems and fails the check when one is found. It adds about 20 seconds. It can also fail one day with no change of yours, when a new problem is published.

A. No, not for now.
B. Yes, and a problem found fails the check, which blocks the pull request.
C. Yes, but only as a warning that never blocks.
X. Other (please specify)

[Answer]: A (No, not for now)
