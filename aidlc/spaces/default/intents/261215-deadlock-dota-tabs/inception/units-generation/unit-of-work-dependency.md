# Unit Dependencies

Built from `unit-of-work.md`, the components in `components.md`, and UQ3 A (later units depend only on what they truly need).

## Dependency graph

```yaml
units:
  - name: u1-deadlock-skeleton
    kind: ui
    depends_on: []
  - name: u2-deadlock-complete
    kind: ui
    depends_on: [u1-deadlock-skeleton]
  - name: u3-league-port
    kind: ui
    depends_on: [u1-deadlock-skeleton]
  - name: u4-dota
    kind: ui
    depends_on: [u1-deadlock-skeleton]
  - name: u5-build-release
    kind: packaging
    depends_on: [u1-deadlock-skeleton, u3-league-port]
```

```mermaid
graph TD
    U2[u2-deadlock-complete] --> U1[u1-deadlock-skeleton]
    U3[u3-league-port] --> U1
    U4[u4-dota] --> U1
    U5[u5-build-release] --> U1
    U5 --> U3
```

Text fallback: U2, U3 and U4 each depend on U1. U5 depends on U1 and U3. There are no cycles.

## Why each edge exists

| Unit | Depends on | Reason |
|---|---|---|
| U2 | U1 | Extends DeadlockData and DeadlockTab, and uses ApiClient, MatchCache and Theme, all created in U1 |
| U3 | U1 | LeagueData and LeagueTab use the package, App notebook, Theme, ApiClient, MatchCache and Settings from U1 |
| U4 | U1 | DotaData and DotaTab use the package, Theme, ApiClient, MatchCache and the Settings Steam ID check from U1 |
| U5 | U1, U3 | The spec points at the new app entry (U1). The `.exe` should only switch to it once League lives in the new app (U3), or a release would lose the League tab |

## Integration points

| Between | How | What crosses |
|---|---|---|
| Every tab and App | Python call at start | Each tab gets its notebook page frame |
| Every tab and Theme | Python import | Styles, colours and helpers |
| DeadlockTab, DotaTab and Settings | Python call | Saved Steam ID, the Steam ID check and its error text |
| Every data module and ApiClient | Python call on a worker thread | Requests and a typed error |
| Every data module and MatchCache | Python call | Cached match JSON, and the optional saved game list (U2 builds it, U4 wires it) |
| U5 and App | PyInstaller spec | The entry module |

## Walking skeleton

U1 is the first unit in the graph and is the integrated slice: it builds the package, the window, the shared services and a working Deadlock tab, and adds the GitHub checks. It runs on its own (`python -m sabre_tracker`), while the old League window keeps working until U3 replaces it.

## Built side by side

After U1, the set {U2, U3, U4} has no edges between its members. Each passes its own tests with U1's code and the project as it stands. U5 needs U3 finished.
