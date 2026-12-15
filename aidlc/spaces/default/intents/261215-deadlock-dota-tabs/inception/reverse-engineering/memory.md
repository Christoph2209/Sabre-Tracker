<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-15T13:30:00Z — the brief asked to document Data Dragon URLs; the code uses none (only CommunityDragon), so api-documentation.md records that Data Dragon is absent rather than inventing entries

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-15T13:30:00Z — TrackerUI.py builds the Tk window at import time, so neither tests nor a second game tab can reuse it without restructuring; later stages need to decide how far that refactor goes for the Deadlock/Dota tabs and the GitHub test goal
