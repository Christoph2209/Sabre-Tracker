# API Documentation: Sabre Tracker

The app exposes no inbound API (no server, no command-line arguments). It consumes external HTTP APIs and offers an internal Python function surface between its modules.

## External APIs Consumed

### Riot Games API (used by `src/LeagueTracker.py`)

All calls go through `_riot_get(url, key=None)`: GET on the shared `requests.Session`, header `X-Riot-Token: <key>` (the `key` argument, else module `api_key` from `riot_api_key` in `.env`), `timeout=10`. On HTTP 429 it sleeps `Retry-After` seconds (default `2**attempt`) and retries, at most 3 retries (`MAX_RETRIES`). Host is fixed: `https://americas.api.riotgames.com/`.

| Function | Method and path | Parameters | Success | Failure handling |
|---|---|---|---|---|
| `get_puuid(gameName, tagLine)` | GET `riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}` | path params URL-quoted | 200 JSON, returns `data["puuid"]` | non-200 or no `puuid`: prints and returns `None` |
| `get_puuid(summonerId=...)` | GET `lol/summoner/v4/summoners/{summonerId}` | path param URL-quoted | as above | as above. Note: summoner-v4 is platform-routed (for example `na1`), so on the `americas` host this branch does not work; the UI never uses it |
| `get_match_history(puuid, start=0, count=20)` | GET `lol/match/v5/matches/by-puuid/{puuid}/ids?start={start}&count={count}` | `count` 1-100 from the UI | 200 JSON list of match id strings | non-200: raises `RuntimeError` with status and body |
| `get_match_data_from_id(matchId)` | GET `lol/match/v5/matches/{matchId}` | disk cache checked first | 200 JSON match (`metadata`, `info`); written to cache | non-200: raises `RuntimeError`; unreadable cache file ignored; cache write failure printed |

Match-v5 fields read by `process_match_json`: `metadata.matchId`, `metadata.participants`; `info.participants[i]` (`teamId`, `teamPosition`, `role`, `champLevel`, `championId`, `championTransform`, `kills`, `deaths`, `assists`, `firstBloodKill`, `gameEndedInEarlySurrender`, `gameEndedInSurrender`, `goldEarned`, `item0`..`item6`, `neutralMinionsKilled`, `totalMinionsKilled`, `summonerId`, `riotIdGameName`, `totalDamageDealtToChampions`, `totalDamageShieldedOnTeammates`, `totalDamageTaken`, `totalHealsOnTeammates`, `totalTimeCCDealt`, `wardsPlaced`, `wardsKilled`, `visionScore`, `win`, `objectivesStolen`, `objectivesStolenAssists`, `perks.statPerks`, `perks.styles`); `info.gameCreation`, `gameDuration`, `gameStartTimestamp`, `gameEndTimestamp`, `gameVersion`, `queueId`, `teams[].objectives`.

### Riot Games API (used by `src/ValorantTracker.py`, prototype)

Key passed as `?api_key=` query parameter, plain `requests.get`, no timeout, no retry.

| Function | Path |
|---|---|
| `get_name_from_puuid(puuid, api_key)` | `riot/account/v1/accounts/by-puuid/{puuid}` |
| `get_puuid(gameName, tagLine, api_key)` | `riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}` (not URL-quoted) |
| `get_puuid(summonerId, api_key)` | `lol/summoner/v4/summoners/{summonerId}` |
| `get_match_history(puuid, start=0, count=5)` | `val/match/v5/matches/by-puuid/{puuid}/ids` (path as written in the code, not verified against Riot's documentation by this scan; this module is paused and untouched) |

### CommunityDragon (static game data, no key)

Base: `https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default`

| Resource | Path | Used by | Purpose |
|---|---|---|---|
| Champion summary | `/v1/champion-summary.json` | `LeagueTracker.make_it_pretty` | `id` -> `name` map (via `json_extract`) |
| Item list | `/v1/items.json` | `LeagueTracker.get_item_data` | item `id`, `name`, `iconPath` |
| Item icon | `/{iconPath without /lol-game-data/assets/, lowercased}` | `LeagueTracker._get_item_icon_urls` | 26x26 icons on match cards |
| Champion icon | `/v1/champion-icons/{championId}.png` | `TrackerUI.champion_icon_url` | 44x44 icon on match cards |

Data Dragon (`ddragon.leagueoflegends.com`) is not used anywhere.

## Internal Function Surface

### `LeagueTracker` (imported by `TrackerUI`)

| Symbol | Signature | Returns | Used by UI |
|---|---|---|---|
| `get_puuid` | `(summonerId=None, gameName=None, tagLine=None, api_key=None)` | `str` or `None` | yes |
| `get_player_stats` | `(puuid, match_count=1)` | `pd.DataFrame`, one row per match, empty if no matches | yes |
| `get_item_icons` | `(data_frame)` row or dict with `item0..item6` | `list[(item_id, url)]` | yes |
| `get_item_data` | `()` | CommunityDragon item list or `[]` | yes |
| `session` | `requests.Session` | shared HTTP session | yes (image downloads) |
| `make_it_pretty` | `(df)` | df with `champion` ids replaced by names | yes (lazy import in `preload_data`) |
| `get_match_history`, `get_match_data_from_id`, `process_match_json`, `get_images`, `json_extract` | see above | | internal |

### DataFrame contract consumed by the UI

Columns read by `TrackerUI`: `win`, `kills`, `deaths`, `assists`, `minions`, `total_damage_dealt`, `game_duration`, `game_end`, `champion` (name), `champion_id`, `role`, `queue_id`, `item0`..`item6`. Rows are newest first (Riot order); trend charts reverse them.

### `TrackerUI` reusable helpers (module-level, not importable without opening a window)

`compact(value)`, `format_duration(seconds)`, `time_ago(timestamp_ms)`, `ToolTip(widget, text)`, `download_image(url, size)`, `prefetch_images(urls, size)`, `load_image_from_url(url, size)`, `placeholder_image(size)`, `style_axes(ax, title)`, `embed(fig, parent)`, `make_annotation(ax)`, `create_trend_chart(df, parent, column, title, value_name, fmt, derive=None)`, `stat_tile(parent, label, value, sub, column)`, `win_loss_bar(parent, wins, losses)`, `PlaceholderEntry(master, placeholder, width)`.
