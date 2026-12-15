# Constraint Register: Deadlock and Dota 2 Tabs

## Technical

| ID | Constraint | Source | Impact |
|----|-----------|--------|--------|
| C1 | Built in Python with tkinter, in the same window as the League tab | Q5 | New tabs reuse the app's language, UI toolkit and look |
| C2 | Players are identified by Steam account ID, saved once in a local settings file | Q1 | Needs a settings file and a first-run path when no ID is saved |
| C3 | Deadlock tab loads at most 20 games | Q3 | Caps per-game item calls at 20 |
| C4 | Deadlock items bought come from per-match details, one call per game | Live API check | Item loading is slower than the rest of the tab and can partly fail |
| C5 | Deadlock match details fetched fresh from Steam are limited to 2 per hour per IP | Deadlock API rate-limit table | Very recent games may have no item data yet |
| C6 | When some games lack item details, show all games and count items over the loaded games only, saying how many | Q4 | Most-bought items carry an "n of m games" note |
| C7 | OpenDota only sees matches for accounts that share match data | OpenDota behaviour | Dota 2 tab is tested with a public account for now (Q8) |
| C8 | Tests must run on GitHub on every push without network access | Intent success measure 3 | Service calls must be mockable; tests use saved sample responses |
| C9 | New tabs match the League tab's tiles, match cards and charts | Intent success measure 4 | League UI helpers need to become shared |

## Organizational

| ID | Constraint | Source | Impact |
|----|-----------|--------|--------|
| C10 | One developer decides scope; friends give feedback only | Intent capture Q9 | No outside sign-off |
| C11 | No deadline and no known blockers | Q7 | Work can be sequenced for quality: Deadlock first, then Dota 2 |
| C12 | Valorant stays paused | Intent capture Q1, Q8 | `ValorantTracker.py` is not touched |

## Cost and access

| ID | Constraint | Source | Impact |
|----|-----------|--------|--------|
| C13 | Free services; free API keys are acceptable if they help | Q6 | Optional key read from the local `.env` at runtime |
| C14 | Secrets must never be bundled into the `.exe` or committed | Construction guardrail (no hardcoded secrets) | The existing PyInstaller specs bundle `.env` today; this must not extend to new keys |

## Regulatory

| ID | Constraint | Source | Impact |
|----|-----------|--------|--------|
| C15 | None identified: a personal, single-user desktop app that reads public game data | Intent capture Q3 | No compliance work |

## Assumptions & Open Questions

None.
