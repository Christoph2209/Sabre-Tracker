# Units Generation Questions

Inputs: `components.md` (11 components), `decisions.md` (ADR-001 to ADR-007), `requirements.md`. The team's walking-skeleton practice applies: the first Unit is a thin Deadlock tab that runs end to end (look up a player, load a few games, one tile, one card, one chart) with at least one test passing on GitHub.

## Q1. [Architect] How big should each piece of work be?

A. Five pieces: (1) the thin Deadlock slice with the new package, (2) the rest of Deadlock, (3) League moved into the new package and look, (4) Dota 2, (5) build and release cleanup
B. Fewer, bigger pieces: (1) thin Deadlock slice, (2) the rest of Deadlock plus League, (3) Dota 2 plus build cleanup
C. More, smaller pieces: split each game into a data piece and a tab piece (about eight pieces)
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q2. [Architect] Where should the GitHub checks (tests, Black and Ruff on every push) be set up?

A. Inside the first slice, so the skeleton proves a test passes on GitHub, as the team practice says
B. In the build and release piece at the end
C. As a tiny piece of its own before everything else
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q3. [Architect] Once the thin Deadlock slice works, can the later pieces be built side by side?

A. Yes: the rest of Deadlock, League and Dota 2 each depend only on the first slice, so they can be built in any order
B. No: build them strictly one after another
C. Partly: Dota 2 waits for the rest of Deadlock, so it can copy its patterns
D. Not yet defined
X. Other (please specify)

[Answer]: A
