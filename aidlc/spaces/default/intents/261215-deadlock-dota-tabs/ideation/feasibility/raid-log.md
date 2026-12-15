# RAID Log: Deadlock and Dota 2 Tabs

## Risks

| ID | Risk | Likelihood | Impact | Mitigation |
|----|------|-----------|--------|------------|
| R1 | Community-run Deadlock API changes its responses or goes down (it is known to return 503s) | Medium | High: Deadlock tab shows nothing | Isolate each service behind its own client module; timeouts and a clear "service unavailable" message; disk cache keeps loaded games viewable |
| R2 | No working source yet for Deadlock hero and item names and icons (`assets.deadlock-api.com` did not resolve here) | Medium | Medium: items and heroes shown as raw IDs | Confirm the asset source before design; fall back to IDs with placeholder icons so the tab still works |
| R3 | Deadlock per-game item calls are rate limited (2 per hour for matches not yet stored) | Medium | Low: some recent games lack items | Q4 behaviour: count over loaded games and say how many; cache details so each game is fetched once |
| R4 | League tab's UI helpers are inside `TrackerUI.py` and tied to League data; reusing them may break the League tab | Medium | Medium | Extract shared tile, card and chart helpers first, with the League tab kept working (the first planned unit, the tab framework) |
| R5 | Deadlock item list mixes items with ability upgrades | High | Low: wrong "most-bought" counts | Filter to real shop items using the item data's type once R2 is settled |
| R6 | OpenDota keyless daily and per-minute allowances run out during heavy testing | Low | Low | One call loads all Dota 2 games; tests use saved responses, not the live service |
| R7 | The Dota 2 tab is tested only with a public account, not the developer's own | Low | Low | Accepted (Q8); the tab works for any public account ID |

## Assumptions

| ID | Assumption | Owner | Status |
|----|-----------|-------|--------|
| A1 | The developer's Deadlock games are in the Deadlock API's stored history | Developer | Unvalidated |
| A2 | The same Steam account ID number works for Deadlock and OpenDota lookups | Architect | Unvalidated: both use the 32-bit account ID in their docs and responses |
| A3 | From intent capture: both services offer the stats picked | Architect | **Confirmed** by live calls, except Deadlock names and icons (R2) |

## Issues

| ID | Issue | Action |
|----|-------|--------|
| I1 | The app has no automated tests today | Build-and-test and CI stages add them |
| I2 | Both `SabreTracker3.spec` files bundle `.env` (and so the Riot key) into the `.exe` | Raise in requirements; do not repeat for new keys (C14) |

## Dependencies

| ID | Dependency | Used for | Fallback |
|----|-----------|----------|----------|
| D1 | `api.deadlock-api.com` (community, free, optional key) | Deadlock match history and match details | Cached games; clear error message |
| D2 | Deadlock name and icon source (to be confirmed) | Hero and item names and icons | Raw IDs, placeholder icons |
| D3 | `api.opendota.com` (free, keyless tier) | Dota 2 matches, hero names and icons | Cached games; clear error message |
| D4 | GitHub Actions | Running tests on push | Run tests locally |

## Assumptions & Open Questions

None.
