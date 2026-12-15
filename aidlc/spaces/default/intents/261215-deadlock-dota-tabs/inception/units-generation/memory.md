<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->

- 2026-12-15 — Domain review findings accepted as risk at that gate (R-01 Steam ID owner, R-02 saved lists per game, R-03 session threads, R-06 missing Riot key) are placed into unit responsibilities so they get built, not lost.
- 2026-12-15 — U1 runs as a new app beside the old League window until U3, so "League keeps working after each change" holds.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

- 2026-12-15 — U5 depends on U3 (not only U1): avoids a release whose .exe lacks the League tab, at the cost of U5 waiting.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
