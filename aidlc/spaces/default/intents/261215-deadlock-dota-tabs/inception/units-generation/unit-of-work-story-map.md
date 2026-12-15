# Requirement to Unit Map

No `stories.md` was produced, so rows are keyed by the `FR` IDs in `requirements.md`. Units are listed in `unit-of-work.md`.

| Requirement | Unit IDs | Directories |
|---|---|---|
| FR1.1 | U1; U3; U4 | u1-deadlock-skeleton; u3-league-port; u4-dota |
| FR1.2 | U1 | u1-deadlock-skeleton |
| FR1.3 | U1; U2; U3; U4 | u1-deadlock-skeleton; u2-deadlock-complete; u3-league-port; u4-dota |
| FR1.4 | U1 | u1-deadlock-skeleton |
| FR2.1 | U1; U4 | u1-deadlock-skeleton; u4-dota |
| FR2.2 | U1; U4 | u1-deadlock-skeleton; u4-dota |
| FR2.3 | U1 | u1-deadlock-skeleton |
| FR2.4 | U1 | u1-deadlock-skeleton |
| FR2.5 | U3 | u3-league-port |
| FR3.1 | U1; U4 | u1-deadlock-skeleton; u4-dota |
| FR3.2 | U3 | u3-league-port |
| FR4.1 | U1 | u1-deadlock-skeleton |
| FR4.2 | U1; U2 | u1-deadlock-skeleton; u2-deadlock-complete |
| FR4.3 | U1; U2 | u1-deadlock-skeleton; u2-deadlock-complete |
| FR4.4 | U1 | u1-deadlock-skeleton |
| FR4.5 | U2 | u2-deadlock-complete |
| FR4.6 | U2 | u2-deadlock-complete |
| FR4.7 | U2 | u2-deadlock-complete |
| FR4.8 | U2 | u2-deadlock-complete |
| FR4.9 | U2 | u2-deadlock-complete |
| FR5.1 | U4 | u4-dota |
| FR5.2 | U4 | u4-dota |
| FR5.3 | U4 | u4-dota |
| FR5.4 | U4 | u4-dota |
| FR5.5 | U4 | u4-dota |
| FR5.6 | U4 | u4-dota |
| FR5.7 | U4 | u4-dota |
| FR5.8 | U4 | u4-dota |
| FR6.1 | U2; U4 | u2-deadlock-complete; u4-dota |
| FR6.2 | U2; U4 | u2-deadlock-complete; u4-dota |
| FR6.3 | U2; U4 | u2-deadlock-complete; u4-dota |
| FR7.1 | U1; U2; U3; U4 | u1-deadlock-skeleton; u2-deadlock-complete; u3-league-port; u4-dota |
| FR7.2 | U2; U4 | u2-deadlock-complete; u4-dota |
| FR7.3 | U2; U3; U4 | u2-deadlock-complete; u3-league-port; u4-dota |
| FR7.4 | U1 | u1-deadlock-skeleton |
| FR7.5 | U1; U3; U4 | u1-deadlock-skeleton; u3-league-port; u4-dota |
| FR8.1 | U1 | u1-deadlock-skeleton |
| FR8.2 | U1 | u1-deadlock-skeleton |
| FR9.1 | U5 | u5-build-release |
| FR9.2 | U5 | u5-build-release |
| FR9.3 | U5 | u5-build-release |
| FR9.4 | U3; U5 | u3-league-port; u5-build-release |
| FR10.1 | U1; U2; U4 | u1-deadlock-skeleton; u2-deadlock-complete; u4-dota |
| FR10.2 | U1 | u1-deadlock-skeleton |
| FR10.3 | U3 | u3-league-port |

## Cross-cutting rows

- FR1.3 (shared look) and FR7.1 (error messages) touch every tab. U1 builds the shared Theme and ApiClient error type, and each later unit applies them to its own tab.
- FR7.2 is optional (nice to have). U2 builds the shared saved-game-list support and U4 wires it for Dota 2. U3 may wire League if time allows.

## Order inside each unit (team testing posture: test-after, layer by layer)

- U1: Settings and ApiClient, then their tests; MatchCache, then its tests; DeadlockData, then its tests; Theme and App; DeadlockTab; the GitHub workflow.
- U2: DeadlockData item and filter logic, then tests; DeadlockTab tiles, charts and messages.
- U3: LeagueData, then tests; LeagueTab; retire the old files.
- U4: DotaData, then tests; DotaTab.
- U5: spec, then README, then requirements files.

## Coverage check

All 45 FR IDs are assigned to at least one Unit, and every Unit has rows: U1 (20), U2 (15), U3 (9), U4 (21), U5 (4).
