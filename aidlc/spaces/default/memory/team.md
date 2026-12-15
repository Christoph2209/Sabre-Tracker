# Team-Level Rules

> This team's affirmed practices and corrections. Loaded after `org.md` as
> strict-additive guidance.
> Populated by the practices-discovery affirmation gate. Edit at the gate,
> not directly.

## Way of Working

We are one developer working on a personal learning and portfolio project.
Friends give feedback, but no one else commits or approves changes.

Each piece of work gets its own short-lived branch from `main` and reaches
`main` through a GitHub pull request. The pull request lands only after the
tests and style checks pass on GitHub (Q1). This replaces our earlier habit of
committing straight to `main`.

Each finished piece of work lands on `main` as one combined (squash) commit, so
the history on `main` stays tidy and reads one entry per piece of work (Q2).

- **Integration branch**: main
- **Changes reach main**: by pull request

## Walking Skeleton

Yes, we build a thin end-to-end slice first (Q3). The first piece of work is a
bare Deadlock tab that looks up a player, loads a few games, and shows one
summary tile, one match card and one chart, with at least one test passing on
GitHub. Only once that runs the whole way through do we fill in the rest of
Deadlock, and after that the Dota 2 tab.

## Testing Posture

We write tests straight after the code they cover (Q4).

- **Methodology**: test-after
- **Methodology evidence**: the developer chose "write a piece of code, then
  its tests straight away" (Q4 A). The project has no tests today, so there
  was no earlier habit to keep or change.
- **Ordering**: implement each testable layer (a game data module, then the
  shared formatting helpers it uses), then write and run that layer's tests
  before starting the next layer.
- Test tool: **pytest**. The developer had no preference and asked for the
  simplest option (Q6 C); pytest needs the least code per test and is the most
  common choice for Python.
- Tests run on GitHub on every push and on every pull request, and must pass
  before a pull request lands on `main` (Q1, Q5).
- No minimum coverage percentage (Q5 A). Every new data module still gets
  tests for its happy path and at least two error or edge cases.
- Tests use no network and no display: every call to a game service uses a
  saved sample response, and tests never open the tkinter window (feasibility
  constraint C8).
- Test targets are the data modules (`LeagueTracker.py` and the new Deadlock
  and Dota 2 modules) and pure formatting helpers. The tkinter window itself is
  not unit tested.
- Existing League behaviour must keep working after each change.

## Guard Policy

<!-- Affirmed by the team. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless project.md or the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

There is no server and no hosted environment. The app is a Windows desktop
program that runs on the developer's PC, and friends may run it too.

- **Build**: by hand on the developer's PC with PyInstaller, from
  `src/SabreTracker3.spec` only (Q8). The root `SabreTracker3.spec` and
  `src/TrackerUI.spec` are deleted, and the build command is written in the
  README.
- **Release**: each new version is uploaded by hand to a GitHub Release with a
  version number (Q7). Built `.exe` files and PyInstaller `build/` and `dist/`
  folders are never committed to git.
- **Secrets**: no API key or `.env` file is ever bundled into the `.exe` or
  committed (Q9; see `discovered-rules.md`). The app reads keys at runtime
  from a file next to the `.exe` or from the user's own settings. The current
  spec copies `.env` into the bundle, so that line has to go.
- **Rollback**: download the previous version from GitHub Releases, or check
  out its commit and rebuild from `src/SabreTracker3.spec`.
- **Smoke check before uploading a Release**: start the built `.exe`, look up a
  player on each available tab, and check that tiles, cards and charts appear.

## Code Style

- **Formatter**: Black.
- **Linter**: Ruff.
- Both run on GitHub on every push and pull request, and a formatting or lint
  problem fails the run, which blocks the pull request (Q10 A). Their settings
  live in the project's own config (for example `pyproject.toml`).
- Naming follows Python convention: snake_case functions and variables,
  UPPER_SNAKE constants. camelCase is used only where a parameter mirrors an
  external API field name (`gameName`, `tagLine`, `matchId`).
- Helpers carry short docstrings.
- Network work runs off the Tk main thread and hands results back with
  `root.after`.
- Cache files are written atomically: write a temporary file, then replace.
- New game modules follow the `LeagueTracker.py` pattern: a shared session,
  retries with timeouts, a per-game disk cache folder, and one DataFrame row
  per match.
## Forbidden

<!-- Team-specific forbidden patterns -->

## Mandated

<!-- Team-specific mandates -->

## Corrections

<!-- Self-learning loop appends here. -->
