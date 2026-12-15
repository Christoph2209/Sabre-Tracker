# Feasibility Assessment: Deadlock and Dota 2 Tabs

**Verdict: Feasible.** Both tabs can be built in the existing Python and tkinter app with free, keyless services. Each success measure in the intent statement can be met. One part, Deadlock item and hero names and icons, still needs its source confirmed.

## How this was checked

On 2026-12-15 I called each service directly from this computer:

| Check | Result |
|-------|--------|
| Deadlock: `GET api.deadlock-api.com/v1/players/{account_id}/match-history` | 200. Each entry has `player_kills`, `player_deaths`, `player_assists`, `hero_id`, `net_worth`, `match_result`/`player_match_outcome`, `match_duration_s`, `start_time` |
| Deadlock: `GET api.deadlock-api.com/v1/matches/{match_id}/metadata` | 200. Each player has an `items` list (`item_id`, `game_time_s`, `sold_time_s`, `upgrade_id`, `flags`) plus K/D/A, `net_worth`, `last_hits` |
| Deadlock: published rate limits (from the service's OpenAPI document) | Match details: 100 requests/s from cache, 100 per 10 s from stored copies, **2 per hour** per IP when the match must be fetched fresh from Steam. Match history draws on a shared query budget |
| Deadlock: `assets.deadlock-api.com` (hero and item names and icons) | Did not resolve from this computer (DNS failure) |
| Dota 2: `GET api.opendota.com/api/players/{id}/matches?project=...` | 200. One call returned `kills`, `deaths`, `assists`, `hero_id`, `gold_per_min`, `xp_per_min`, `last_hits`, `duration`, `radiant_win`, `player_slot` per match |
| Dota 2: OpenDota response headers | `X-Rate-Limit-Remaining-Minute` and `X-Rate-Limit-Remaining-Day` present on keyless calls |

## Success measures against what the services offer

Measured against the four success measures in `intent-statement.md`.

| Intent success measure | Stat | Source and how | Feasible? |
|---|---|---|---|
| 1. Deadlock tab | K/D/A per game, trend chart | match-history, one call for all games | Yes |
| 1. Deadlock tab | Heroes played, win rate per hero | match-history `hero_id` + result; hero names need a lookup | Yes, names pending (R2) |
| 1. Deadlock tab | Souls (net worth) per game | match-history `net_worth` | Yes |
| 1. Deadlock tab | Most-bought items | metadata `items`, one call per game (up to 20, Q3); must filter out ability upgrades, which share the list | Yes, with partial-load handling (Q4) and names pending (R2) |
| 2. Dota 2 tab | K/D/A per game, trend chart | OpenDota matches, one call | Yes |
| 2. Dota 2 tab | Heroes played, win rate per hero | OpenDota `hero_id` + `radiant_win`/`player_slot`; names from OpenDota's hero list | Yes |
| 2. Dota 2 tab | GPM, XPM, last hits | OpenDota matches, same call | Yes |
| 3. Tests on GitHub on push | — | The app has no tests today; service calls must be mockable so tests never hit the network | Yes, new work |
| 4. Match the League tab's look | Tiles, match cards, charts | The League tab's helpers live inside `TrackerUI.py` and are tied to League data | Yes, after the League helpers are shared (R4) |

## Technical approach (feasibility level only)

- **Stay in Python and tkinter**, in the same window as the League tab (Q5).
- **Player lookup**: the user's Steam account ID is saved once in a local settings file and both tabs load it on start (Q1). Deadlock uses the 32-bit account ID; OpenDota accepts the same number.
- **Dota 2 testing**: the developer does not play much Dota 2, so the Dota 2 tab is built and tested against a public account's matches for now (Q8).
- **Deadlock items**: load up to 20 games (Q3). If some games' details fail or are rate limited, show every game and count most-bought items over the games that loaded, saying how many (Q4). The app already caches League match details on disk; the same approach means a game's details are fetched only once.
- **Keys**: no key is needed. A free key may be added later if limits bite (Q6); it must be read at runtime, never bundled into the `.exe`.

## Overall risk

**Low to medium.** The services work today and the code fits the app's existing shape. The main risks are third-party (community-run services can change or go down) and the missing Deadlock name and icon source. See `raid-log.md`.

## Assumptions & Open Questions

- [assumption] The developer's own Deadlock games are in the Deadlock API's stored history; history is fullest when the account is friends with one of the service's bots, which this assessment did not check.
- Open: where Deadlock hero and item names and icons come from (R2), to settle before design.
