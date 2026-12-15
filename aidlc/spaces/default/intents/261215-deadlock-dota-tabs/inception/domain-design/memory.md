<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->

- 2026-12-15 — DQ2 "only the theme" read together with DQ4 B: the theme also carries tooltip, image and formatting helpers; tabs build their own tiles, cards and charts.
- 2026-12-15 — R-02 (Steam64) from requirements, accepted as risk at that gate, is handled in design: DeadlockData/DotaData convert a 17-digit Steam64 ID to the 32-bit account ID.
- 2026-12-15 — Build spec and CI workflow have no runtime component; traced to App (which they package) rather than inventing a pseudo-component.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-15 — Support agents (aws-platform, design) not consulted: collaborators are off for this work.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

- 2026-12-15 — Separate tabs (DQ2 C) trade repeated layout code for freedom per game; shared builders can be extracted later if repetition hurts.
- 2026-12-15 — Moving to a new per-game cache folder means existing League cache files are downloaded once more; accepted over migrating them.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-15 — Default 429 wait and total wait cap (requirements R-06) still unset; ApiClient fixes max 3 retries, exact seconds left to Functional Design / code.
