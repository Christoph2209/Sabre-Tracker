# Business Overview

## Purpose

Sabre Tracker is a free Windows desktop app that shows a player their recent games and trends across several online games. It is one developer's learning and portfolio project; friends may run it too. There is no server, no account and no payment.

## Users

| User | Needs |
|---|---|
| The developer | Look up their own games, learn, show the project |
| Friends | Run the `.exe`, look themselves up, give feedback |

## Games

| Tab | How a player is found today | Key needed | Games per search |
|---|---|---|---|
| League of Legends | Riot ID and tagline (a name) | Yes, a Riot API key | 1 to 100 |
| Deadlock | Steam friend code (account ID) or 17-digit Steam ID | No | 1 to 20 |
| Dota 2 | Steam friend code (account ID) or 17-digit Steam ID | No | 1 to 20 |

Valorant is paused: `src/ValorantTracker.py` is kept but is not part of the app.

## What a search gives

1. Summary tiles: win rate with a win/loss bar, average KDA, a game-specific average, and the most played character.
2. One card per match: character icon, result, mode, length, how long ago, K/D/A and game-specific numbers. League and Deadlock also show items.
3. Charts on the right: K/D/A or K/D, game-specific trends, items (League and Deadlock) and heroes (Deadlock and Dota 2).
4. Deadlock and Dota 2 only: mode checkboxes that recalculate everything, and saved games when the service is down.

## Rules the business logic applies

- Deadlock: a match is won when `match_result` equals the player's team.
- Dota 2: the result comes from the player's side and `radiant_win`. A game with no result does not count towards the win rate. Turbo games are left out on purpose.
- Zero deaths count as one in every KDA figure. League's KDA is taken from the totals; the other two average the per-game ratios.
- League's "most bought" chart leaves out wards and trinkets.
- Win and loss are always shown by a label or shape as well as a colour.

## Terms

| Term | Meaning |
|---|---|
| Account ID, friend code | The 32-bit Steam number both Steam tabs use everywhere |
| Steam64 ID | The 17-digit form; converted by subtracting 76561197960265728 |
| Steam display name | The name shown in Steam (`personaname`). Not unique and can change. The app does not use it today |
| Riot ID | Name plus tagline, unique for a Riot account |
| Stale games | Games saved earlier, shown when a service is down or busy |

## Privacy

The README promises that the user's data stays on their PC. Precisely: nothing is sent to the developer, but the account ID or Riot ID typed in is sent to the game's data service. A name search would send the typed name to the same third-party services.
