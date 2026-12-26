# API Documentation

The app serves no API. It is a client of the services below; every call is a GET.

## External endpoints used

| Service | Endpoint | Used for | Key |
|---|---|---|---|
| Deadlock API (`https://api.deadlock-api.com`) | `/v1/players/{account_id}/match-history` | Game list; the app sorts and trims it | None |
| | `/v1/matches/{match_id}/metadata` | Items per game; cached on disk | None |
| | `/v1/assets/heroes` | Hero names and `images.icon_image_small` | None |
| | `/v1/assets/items` | Item names, icons and type | None |
| OpenDota (`https://api.opendota.com/api`) | `/players/{account_id}/matches?limit=&project=` | Game list with only the fields needed | None |
| | `/constants/heroes` | Hero names and `img` paths | None |
| Riot (`https://americas.api.riotgames.com`) | `/riot/account/v1/accounts/by-riot-id/{name}/{tag}` | Riot ID to PUUID | `X-Riot-Token` header |
| | `/lol/match/v5/matches/by-puuid/{puuid}/ids?start=&count=` | Match IDs | Same |
| | `/lol/match/v5/matches/{match_id}` | Match details; cached on disk | Same |
| CommunityDragon (`raw.communitydragon.org`) | `champion-summary.json`, `items.json`, icon files | League names and icons | None |
| Steam CDN (`cdn.cloudflare.steamstatic.com`) | Hero image paths from OpenDota | Dota 2 hero images | None |

## External capability seen, not used by the app

Checked live by the workflow coordinator on 2026-12-26. Both answered HTTP 200 without a key. No code calls them, and no saved sample exists in `tests/fixtures/`.

| Endpoint | Reply: a list of objects with |
|---|---|
| `GET https://api.deadlock-api.com/v1/players/steam-search?search_query=<name>` | `account_id`, `personaname`, `profileurl`, `avatar`, `avatarmedium`, `avatarfull`, `realname`, `countrycode`, `last_updated`, `friends`, `matches_played_last_30d` |
| `GET https://api.opendota.com/api/search?q=<name>` | `account_id`, `avatarfull`, `personaname`, `last_match_time`, `sml` |

Names are not unique, so a reply can hold several players. `account_id` is the same 32-bit number the app already uses. Rate limits, result limits and ordering were not checked.

## Internal contracts

### ApiClient (`http.py`)

| Function | Returns | Notes |
|---|---|---|
| `get_json(url, params=None, headers=None, timeout=15, sleep=time.sleep)` | Parsed JSON | `params` is encoded by `requests`, so a name with spaces or symbols is safe there |
| `get_bytes(url, timeout=15, sleep=time.sleep)` | Raw bytes | Used for images |

Behaviour: worker threads only; one shared session; timeout capped at 15 s; up to 3 retries on HTTP 429, waiting `Retry-After` or 2 s, at most 10 s each. Other statuses and connection errors are not retried. A 429 or an error writes the URL to the log, without `params`.

### Error types

| Type | Raised when |
|---|---|
| `ApiError(message)` | Base class; also used for an unreadable or unexpected reply |
| `ServiceUnavailable` | Offline, refused or timed out |
| `ServiceDelayed` | Still 429 after the retries |
| `ServiceError(status)` | Any other non-2xx status |
| `PlayerNotFound`, `RiotKeyRejected` (`league.py`) | Riot 404, and 401 or 403; subclasses of `ApiError` |
| `deadlock.NoGamesFound`, `league.NoGamesFound`, `dota.NoPublicMatches` | Empty game list; **not** subclasses of `ApiError` |
| `SteamIdError` (a `ValueError`), `SettingsError`, `MissingApiKey` (`settings.py`) | Bad Steam ID; failed save; no key |

Each data module's `describe_error(error)` returns `(message, next_step)` for the tab. There is no "Steam name not found" or "several players match" type today.

### Data module functions the tabs call

| Module | Load | Names and icons | Statistics |
|---|---|---|---|
| `deadlock` | `load_games(account_id, count, cache, get_json)` → `LoadResult`; `load_items(history, account_id, cache, get_json)` | `fetch_heroes`, `fetch_items`, `hero_for`, `item_for`, `shop_item_ids` | `to_frame`, `summary`, `hero_stats`, `item_counts`, `modes`, `filter_modes` |
| `dota` | `load_games(...)` → `LoadResult` | `fetch_heroes`, `hero_for` | `to_frame`, `summary`, `hero_stats`, `modes`, `filter_modes` |
| `league` | `load_player(name, tag, count, ...)` → DataFrame | `fetch_items`, `item_name`, `item_icon_url`, `champion_icon_url` | `summary`, `item_counts`, `queue_name`, `role_name` |

`LoadResult` holds `history`, `stale` and `saved_at`. Saved games are used only for `ServiceUnavailable` and `ServiceDelayed`, and are found by account ID, so with the service down a name alone cannot reach them.
