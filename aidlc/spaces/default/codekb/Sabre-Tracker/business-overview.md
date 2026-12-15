# Business Overview: Sabre Tracker

## Purpose

Sabre Tracker is a personal, single-user Windows desktop application that shows a player trends in their own online games. The README describes it as a multi-game tracker (win/loss record, characters played, rank, average K/D/A) whose data stays on the user's computer. Today only League of Legends works end to end; a Valorant module exists as an unwired prototype.

## Business Domain

- **Domain**: personal esports / gameplay statistics.
- **Actor**: one player running the app on their own machine with their own Riot developer API key.
- **Data sources**: the Riot Games API (account and match data) and CommunityDragon (champion names, item names, icons).
- **Data ownership**: everything is fetched to and cached on the local machine (`%LOCALAPPDATA%/SabreTracker/matches`); nothing is sent to any service other than the game-data APIs.

## Key Functionality (as built)

| Capability | Where | Notes |
|---|---|---|
| Look up a player by Riot ID and tagline | `src/TrackerUI.py` `fetch_data`, `src/LeagueTracker.py` `get_puuid` | Riot account-v1 by-riot-id |
| Choose how many recent games (1-100, default 10) | `src/TrackerUI.py` `match_entry` spinbox | Validated in `fetch_data` |
| Download and cache match data | `src/LeagueTracker.py` `get_match_history`, `get_match_data_from_id` | Parallel (10 workers), disk cache, 429 retry |
| Summary tiles: win rate with W/L bar, KDA, CS per minute, damage per game, most played champion | `src/TrackerUI.py` `build_summary` | Five tiles in one row |
| Match cards: champion icon, result, queue and role, duration and time ago, K/D/A, CS, seven item slots with tooltips | `src/TrackerUI.py` `create_match_card` | Scrollable list |
| Charts: K/D per game, damage to champions, creep score per game (trend lines with win/loss markers and average line), most bought items (bar chart) | `src/TrackerUI.py` `create_*_graph`, `common_item_graph` | Hover tooltips |
| Valorant: puuid and match-id lookup from a console prompt | `src/ValorantTracker.py` `__main__` | Not connected to the UI; paused |

## Current Business Context

The active intent (`deadlock-dota-tabs`) adds a Deadlock tab and then a Dota 2 tab with the same look as the League view (summary tiles, match cards, charts), plus automated tests that run on GitHub on every push. Valorant is paused. The project is a learning/portfolio project; the user is its only runner.

## Business Constraints Observed in Code

- Requires the user's own Riot API key in `src/.env` under the name `riot_api_key`; a personal Riot key expires and is rate limited (the code retries 429 responses).
- Region is fixed to the Americas routing host.
- The window is a single League view; there is no per-game navigation yet.
