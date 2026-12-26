# Code Generation Plan Approval

AI-DLC writes this file when it asks you to approve the plan. To answer here
instead of in chat, write your answer after `[Answer]:` and tell me in chat when you are done.

## Plan Approval

Approve the code plan for u4-dota?

- Builds: the Dota 2 tab, third in the window. Up to 20 recent games from OpenDota with tiles, cards, a K/D/A trend, separate GPM/XPM and last-hits charts, a hero win-rate tab and a mode filter. A "n...
- Touches: `src/sabre_tracker/games/dota.py` (new), `src/sabre_tracker/ui/tabs/dota_tab.py` (new), `src/sabre_tracker/app.py`, `tests/u4/` (new), `tests/fixtures/` (new Dota samples)
- Tests: about 30 pytest unit tests across DotaData loading and DotaData stats and filtering, all with saved sample responses and no network or display
- Inputs: `unit-of-work.md` (U4), `unit-of-work-story-map.md` (U4 rows), `components.md` (DotaData with entities DotaMatch and DotaHero, DotaTab, App), `requirements.md` (FR1.1, FR1.2, FR1.3, FR2.1–F...
- Existing files left as they are: `src/ValorantTracker.py`, `requirements.txt`, all three spec files, `README.md`, `src/.env`. OpenDota needs no key, so no key is read in this unit.

Full plan: aidlc/spaces/default/intents/261215-deadlock-dota-tabs/construction/u4-dota/code-generation/code-generation-plan.md
Test instructions: aidlc/spaces/default/intents/261215-deadlock-dota-tabs/construction/u4-dota/code-generation/unit-test-instructions.md

[Approval Fingerprint]: sha256:v3:1f6bb2981b58477800825fb28877a9ff6d65991d8b395b3644439cfa3ffab63d
[Planned Source]: 805ed70f482addbeb673a5bbdd0f28dfff65f3405ef75484e7400140950a55a0

- A. Approve Plan
- B. Request Changes
- C. I'll edit the files

[Answer]: A. Approve Plan
