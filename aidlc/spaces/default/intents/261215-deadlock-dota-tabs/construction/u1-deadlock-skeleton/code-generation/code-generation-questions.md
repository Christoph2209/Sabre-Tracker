# Code Generation Plan Approval

AI-DLC writes this file when it asks you to approve the plan. To answer here
instead of in chat, write your answer after `[Answer]:` and tell me in chat when you are done.

## Plan Approval

Approve the code plan for u1-deadlock-skeleton?

- Builds: the new `sabre_tracker` package with a thin Deadlock tab (Steam ID search, one win-rate tile, match cards, a K/D/A chart) and the GitHub checks
- Touches: `src/sabre_tracker/` (new), `tests/` (new), `pyproject.toml` (new), `.github/workflows/checks.yml` (new), `requirements-dev.txt` (new)
- Tests: about 30 pytest unit tests across Settings, ApiClient, MatchCache, DeadlockData and the formatting helpers, all with saved sample responses and no network or display
- Inputs: `unit-of-work.md` (U1), `unit-of-work-story-map.md`, `components.md`, `decisions.md`, `requirements.md`. The Testing Contract is test-after: build each layer, then write and run its tests b...
- Existing files left as they are: `src/TrackerUI.py`, `src/LeagueTracker.py`, `src/ValorantTracker.py`, `requirements.txt`, both spec files, `README.md`, `src/.env` (never read or bundled). The old ...

Full plan: aidlc/spaces/default/intents/261215-deadlock-dota-tabs/construction/u1-deadlock-skeleton/code-generation/code-generation-plan.md
Test instructions: aidlc/spaces/default/intents/261215-deadlock-dota-tabs/construction/u1-deadlock-skeleton/code-generation/unit-test-instructions.md

[Approval Fingerprint]: sha256:v3:4f7912cdb6dbb7e0a715dbfc833f43c0caed529cbda4e469369c15442df4a0ba
[Planned Source]: 82baa24d5ce136d19091b6c35482ff43d255e8b91595275aa6114d9e8dcfeeb8

- A. Approve Plan
- B. Request Changes
- C. I'll edit the files

[Answer]: A. Approve Plan
