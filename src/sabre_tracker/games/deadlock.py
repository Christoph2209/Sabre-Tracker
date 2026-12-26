"""DeadlockData: match history, items and hero assets from the community Deadlock API.

Network calls go through ``sabre_tracker.http`` and run on worker threads only. The
pure functions (``to_frame``, ``summary`` and the other stats helpers) hold the stats
logic, so the tab only draws. The public API needs no key.

Item details come from one match-metadata call per game, cached on disk through
MatchCache, so each game is fetched at most once.
"""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from sabre_tracker import http, libraries
from sabre_tracker.cache import MatchCache
from sabre_tracker.games.lobby import LobbyPlayer, make_lobby, team_lead, whole_number
from sabre_tracker.http import ApiError, ServiceDelayed, ServiceError, ServiceUnavailable
from sabre_tracker.players import parse_players, search_name

log = logging.getLogger(__name__)

API_BASE = "https://api.deadlock-api.com"
MIN_GAMES = 1
MAX_GAMES = 20

# The one place that maps Deadlock API match-history field names to our column names.
HISTORY_FIELDS = {
    "match_id": "match_id",
    "account_id": "account_id",
    "hero_id": "hero_id",
    "kills": "player_kills",
    "deaths": "player_deaths",
    "assists": "player_assists",
    "net_worth": "net_worth",
    "mode": "match_mode",
    "duration_s": "match_duration_s",
    "start_time": "start_time",
}
# A match is won when the winning team (match_result) is the player's team.
RESULT_FIELD = "match_result"
TEAM_FIELD = "player_team"
# Hero assets: id, name, and the small icon under images.
HERO_ID_FIELD = "id"
HERO_NAME_FIELD = "name"
HERO_IMAGES_FIELD = "images"
HERO_ICON_FIELD = "icon_image_small"
# Item assets (/v1/assets/items): a shop item has type "upgrade" and shopable true.
# Abilities share the list (type "ability") and are not shop items.
ITEM_ID_FIELD = "id"
ITEM_NAME_FIELD = "name"
ITEM_TYPE_FIELD = "type"
ITEM_SHOPABLE_FIELD = "shopable"
ITEM_SHOP_TYPE = "upgrade"
ITEM_ICON_FIELDS = ("shop_image", "image")  # first one present wins
# Match metadata (/v1/matches/{match_id}/metadata): match_info.players[], each with an
# account_id and an items[] list of purchases (item_id, game_time_s). The list holds
# ability upgrades too, and it is not always in time order.
META_INFO_FIELD = "match_info"
META_PLAYERS_FIELD = "players"
META_ACCOUNT_FIELD = "account_id"
META_ITEMS_FIELD = "items"
META_ITEM_ID_FIELD = "item_id"
META_ITEM_TIME_FIELD = "game_time_s"
# For the game screen: winning_team in match_info; per player the team and final numbers,
# and stats[], readings taken during the game with the souls and damage so far.
META_WINNER_FIELD = "winning_team"
META_TEAM_FIELD = "team"
META_STATS_FIELD = "stats"
META_STAT_TIME_FIELD = "time_stamp_s"
META_WEALTH_FIELD = "net_worth"
META_DAMAGE_FIELD = "player_damage"
ITEM_WORKERS = 6
# Player search (/v1/players/steam-search): games played in the last 30 days.
SEARCH_RECENT_FIELD = "matches_played_last_30d"
# match_mode numbers, from the ActiveMatchMode list in the Deadlock API's OpenAPI spec
# (https://api.deadlock-api.com/openapi.json). Unknown numbers show as "Mode <n>".
MODE_NAMES = {
    1: "Unranked",
    2: "Private Lobby",
    3: "Bot Match",
    4: "Ranked",
    5: "Server Test",
    6: "Tutorial",
    7: "Hero Labs",
    8: "New Player Placement",
}

COLUMNS = [
    "match_id",
    "account_id",
    "hero_id",
    "hero",
    "kills",
    "deaths",
    "assists",
    "net_worth",
    "won",
    "mode",
    "duration_s",
    "start_time",
    "items",
    "items_loaded",
]


class NoGamesFound(Exception):
    """The player has no Deadlock games to show."""

    def __init__(self, message="No Deadlock games found for this Steam ID."):
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class DeadlockHero:
    """A hero's display name and icon URL (``None`` when the API has no icon)."""

    hero_id: int
    name: str
    icon_url: str | None


@dataclass(frozen=True)
class LoadResult:
    """Games to show: fresh from the service, or a saved list (``stale``) with its time."""

    history: list
    stale: bool = False
    saved_at: float | None = None


@dataclass(frozen=True)
class DeadlockItem:
    """An item's display name, icon URL (or ``None``) and whether it is bought in the shop."""

    item_id: int
    name: str
    icon_url: str | None
    is_shop_item: bool


_heroes_cache = None
_heroes_lock = threading.Lock()
_items_cache = None
_items_lock = threading.Lock()


def validate_count(count):
    """Return ``count`` when it is a whole number from 1 to 20, else raise ``ValueError``."""
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError(f"Games must be a whole number from {MIN_GAMES} to {MAX_GAMES}.")
    if not MIN_GAMES <= count <= MAX_GAMES:
        raise ValueError(f"Games must be from {MIN_GAMES} to {MAX_GAMES}.")
    return count


def _recent_games(entry):
    """Activity text for a player search row, or ``""`` when the reply has no count."""
    games = entry.get(SEARCH_RECENT_FIELD)
    if isinstance(games, bool) or not isinstance(games, int) or games < 0:
        return ""
    return f"{games} game{'' if games == 1 else 's'} in the last 30 days"


def search_players(name, get_json=http.get_json):
    """Return the ``PlayerMatch`` rows for a Steam name, in the service's order.

    Raises ``ValueError`` for an empty name, ``NoPlayersFound`` when nobody matches and an
    ``ApiError`` subclass when the call fails.
    """
    name = search_name(name)
    reply = get_json(f"{API_BASE}/v1/players/steam-search", params={"search_query": name})
    return parse_players(reply, name, _recent_games)


def fetch_match_history(account_id, count, get_json=http.get_json):
    """Return the newest ``count`` raw match-history entries for a 32-bit account ID.

    Raises ``ValueError`` for a bad count, ``NoGamesFound`` for an empty history and an
    ``ApiError`` subclass when the call fails.
    """
    validate_count(count)
    url = f"{API_BASE}/v1/players/{int(account_id)}/match-history"
    history = get_json(url)
    if not isinstance(history, list):
        raise ApiError("The Deadlock service sent an unexpected reply.")
    matches = [m for m in history if isinstance(m, dict) and m.get("match_id") is not None]
    if not matches:
        raise NoGamesFound()
    matches.sort(key=lambda m: m.get("start_time") or 0, reverse=True)
    return matches[:count]


def load_games(account_id, count, cache=None, get_json=http.get_json):
    """Load the newest ``count`` games, saving them so they can be shown when offline.

    On success the game list is saved through MatchCache and a fresh ``LoadResult`` is
    returned. When the service is down or delayed and a saved list exists, that list is
    returned trimmed to ``count``, with ``stale=True`` and the time it was saved. Any
    other error (bad count, no games, other service errors) is raised as before.
    """
    validate_count(count)
    cache = cache or MatchCache("deadlock")
    try:
        history = fetch_match_history(account_id, count, get_json=get_json)
    except (ServiceUnavailable, ServiceDelayed):
        saved = cache.load_player_games(int(account_id))
        if not saved or not saved[0]:
            raise
        matches, saved_at = saved
        log.info("Deadlock service unavailable; showing games saved at %s", saved_at)
        matches = sorted(matches, key=lambda m: m.get("start_time") or 0, reverse=True)
        return LoadResult(matches[:count], stale=True, saved_at=saved_at)
    try:
        cache.save_player_games(int(account_id), history)
    except OSError as e:
        log.warning("Could not save the Deadlock game list: %s", e)
    return LoadResult(history)


def describe_error(error):
    """Return ``(message, next_step)`` for the tab to show when a search fails."""
    if isinstance(error, ServiceUnavailable):
        return (
            "The Deadlock service can't be reached right now.",
            "Check your internet connection, then try again later.",
        )
    if isinstance(error, ServiceDelayed):
        return (
            "The Deadlock service is busy, so results are delayed.",
            "Wait a minute, then try again soon.",
        )
    if isinstance(error, NoGamesFound):
        return (
            "No Deadlock games found for this Steam ID.",
            "Check the Steam ID (your Steam friend code) and try again.",
        )
    if isinstance(error, ServiceError):
        return (
            f"The Deadlock service answered with an error (HTTP {error.status}).",
            "Check the Steam ID, then try again later.",
        )
    if isinstance(error, ApiError):
        return (error.message, "Try again later.")
    return (
        "Something went wrong loading your games.",
        "Try again. If it keeps happening, restart the app.",
    )


def parse_heroes(assets):
    """Turn the ``/v1/assets/heroes`` list into ``{hero_id: DeadlockHero}``."""
    heroes = {}
    for entry in assets if isinstance(assets, list) else []:
        try:
            hero_id = int(entry[HERO_ID_FIELD])
        except (KeyError, TypeError, ValueError):
            continue
        images = entry.get(HERO_IMAGES_FIELD) or {}
        name = entry.get(HERO_NAME_FIELD) or f"Hero {hero_id}"
        heroes[hero_id] = DeadlockHero(hero_id, name, images.get(HERO_ICON_FIELD) or None)
    return heroes


def fetch_heroes(get_json=http.get_json):
    """Return ``{hero_id: DeadlockHero}``, loaded once per run and kept in memory.

    A failed call raises an ``ApiError`` subclass and is retried on the next call.
    """
    global _heroes_cache
    with _heroes_lock:
        if _heroes_cache is None:
            _heroes_cache = parse_heroes(get_json(f"{API_BASE}/v1/assets/heroes"))
        return _heroes_cache


def hero_for(hero_id, heroes):
    """Return the hero for an ID, or a ``Hero <id>`` fallback with no icon."""
    hero = heroes.get(hero_id)
    return hero if hero else DeadlockHero(hero_id, f"Hero {hero_id}", None)


def parse_items(assets):
    """Turn the ``/v1/assets/items`` list into ``{item_id: DeadlockItem}``."""
    items = {}
    for entry in assets if isinstance(assets, list) else []:
        try:
            item_id = int(entry[ITEM_ID_FIELD])
        except (KeyError, TypeError, ValueError):
            continue
        name = entry.get(ITEM_NAME_FIELD) or f"Item {item_id}"
        icon = next((entry.get(f) for f in ITEM_ICON_FIELDS if entry.get(f)), None)
        is_shop = (
            entry.get(ITEM_TYPE_FIELD) == ITEM_SHOP_TYPE and entry.get(ITEM_SHOPABLE_FIELD) is True
        )
        items[item_id] = DeadlockItem(item_id, name, icon, is_shop)
    return items


def fetch_items(get_json=http.get_json):
    """Return ``{item_id: DeadlockItem}``, loaded once per run and kept in memory.

    A failed call raises an ``ApiError`` subclass and is retried on the next call.
    """
    global _items_cache
    with _items_lock:
        if _items_cache is None:
            _items_cache = parse_items(get_json(f"{API_BASE}/v1/assets/items"))
        return _items_cache


def item_for(item_id, items):
    """Return the item for an ID, or an ``Item <id>`` fallback with no icon."""
    item = items.get(item_id)
    return item if item else DeadlockItem(item_id, f"Item {item_id}", None, False)


def shop_item_ids(item_ids, items):
    """Keep the shop items from a list of bought item IDs, in order.

    Known abilities and non-shop upgrades are dropped. An ID missing from the item
    assets is kept, so it still shows as ``Item <id>`` when the assets could not load.
    """
    return [i for i in item_ids if i not in items or items[i].is_shop_item]


def _player_items(metadata, account_id):
    """Return the player's bought item IDs in purchase order, once each.

    Returns ``None`` when the reply has the wrong shape or does not include the player.
    """
    info = metadata.get(META_INFO_FIELD) if isinstance(metadata, dict) else None
    players = info.get(META_PLAYERS_FIELD) if isinstance(info, dict) else None
    if not isinstance(players, list):
        return None
    for player in players:
        if not isinstance(player, dict) or player.get(META_ACCOUNT_FIELD) != int(account_id):
            continue
        purchases = []
        for index, entry in enumerate(player.get(META_ITEMS_FIELD) or []):
            if not isinstance(entry, dict):
                continue
            try:
                item_id = int(entry[META_ITEM_ID_FIELD])
            except (KeyError, TypeError, ValueError):
                continue
            purchases.append((entry.get(META_ITEM_TIME_FIELD) or 0, index, item_id))
        purchases.sort()
        return list(dict.fromkeys(item_id for _, _, item_id in purchases))
    return None


def fetch_match_items(match_id, account_id, cache, get_json=http.get_json):
    """Return one player's bought item IDs for a game, in purchase order.

    Reads the game from ``cache`` first. On a miss it calls the match-metadata endpoint
    once and saves the reply, so the game is read from disk next time. Raises an
    ``ApiError`` subclass when the call fails or the reply has no items for the player.
    """
    cached = cache.get(match_id)
    if cached is not None:
        found = _player_items(cached, account_id)
        if found is not None:
            return found
        log.warning("Cached Deadlock match %s has no items for the player; refetching", match_id)
    metadata = get_json(f"{API_BASE}/v1/matches/{int(match_id)}/metadata")
    found = _player_items(metadata, account_id)
    if found is None:
        raise ApiError("The Deadlock service sent no item data for this game.")
    try:
        cache.put(match_id, metadata)
    except OSError as e:
        log.warning("Could not cache Deadlock match %s: %s", match_id, e)
    return found


def load_items(history, account_id, cache, get_json=http.get_json, workers=ITEM_WORKERS):
    """Return ``{match_id: [item_ids] or None}`` for every game, using a small thread pool.

    A game whose items fail to load becomes ``None`` and the other games still load.
    """

    def one(match_id):
        try:
            return match_id, fetch_match_items(match_id, account_id, cache, get_json)
        except ApiError as e:
            log.warning("No item data for Deadlock match %s: %s", match_id, e.message)
        except Exception:
            log.exception("Loading items for Deadlock match %s failed", match_id)
        return match_id, None

    match_ids = [entry.get("match_id") for entry in history if entry.get("match_id") is not None]
    if not match_ids:
        return {}
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(match_ids)))) as pool:
        return dict(pool.map(one, match_ids))


# -------------------------------
# One game's lobby
# -------------------------------
def _lobby_entries(metadata):
    """Return ``(match_info, players with a team)``, or ``None`` for the wrong shape."""
    info = metadata.get(META_INFO_FIELD) if isinstance(metadata, dict) else None
    players = info.get(META_PLAYERS_FIELD) if isinstance(info, dict) else None
    entries = [
        p
        for p in (players if isinstance(players, list) else [])
        if isinstance(p, dict) and whole_number(p.get(META_TEAM_FIELD)) is not None
    ]
    return (info, entries) if entries else None


def _readings(player, field):
    """A player's ``[(seconds, value), ...]`` for one field of ``stats[]``, oldest first."""
    stats = player.get(META_STATS_FIELD)
    found = [
        (whole_number(entry.get(META_STAT_TIME_FIELD)), whole_number(entry.get(field)))
        for entry in (stats if isinstance(stats, list) else [])
        if isinstance(entry, dict)
    ]
    return sorted(pair for pair in found if None not in pair)


def parse_lobby(metadata, account_id, heroes):
    """Turn a match-metadata reply into a ``Lobby``. Raises ``ApiError`` when it cannot."""
    found = _lobby_entries(metadata)
    if found is None:
        raise ApiError("The Deadlock service sent no players for this game.")
    info, entries = found
    players, series = [], []
    for entry in entries:
        hero = hero_for(whole_number(entry.get("hero_id")) or 0, heroes)
        damage = _readings(entry, META_DAMAGE_FIELD)
        team = whole_number(entry[META_TEAM_FIELD])
        series.append((team, _readings(entry, META_WEALTH_FIELD)))
        players.append(
            LobbyPlayer(
                team=team,
                character=hero.name,
                is_you=whole_number(entry.get(META_ACCOUNT_FIELD)) == int(account_id),
                kills=whole_number(entry.get("kills")),
                deaths=whole_number(entry.get("deaths")),
                assists=whole_number(entry.get("assists")),
                damage=damage[-1][1] if damage else None,  # the last reading is the total
                wealth=whole_number(entry.get(META_WEALTH_FIELD)),
                icon_url=hero.icon_url,
            )
        )
    winner = whole_number(info.get(META_WINNER_FIELD))
    numbers = sorted({p.team for p in players})
    teams = {n: (f"Team {n + 1}", None if winner is None else n == winner) for n in numbers}
    first = next((p.team for p in players if p.is_you), numbers[0])
    lead = team_lead(series, first)
    return make_lobby(
        players,
        teams,
        "Souls",
        lead,
        "" if lead else "Deadlock's data has no souls over time for this game.",
        ("Deadlock's data has no player names or ranked medals.",),
    )


def fetch_lobby(match_id, account_id, heroes, cache=None, get_json=http.get_json):
    """Return everyone in one game as a ``Lobby``, from the match saved on disk.

    A game that was not saved is fetched once and saved. Raises an ``ApiError`` subclass
    when the call fails or the reply has no players.
    """
    cache = cache or MatchCache("deadlock")
    saved = cache.get(match_id)
    if _lobby_entries(saved) is not None:
        return parse_lobby(saved, account_id, heroes)
    metadata = get_json(f"{API_BASE}/v1/matches/{int(match_id)}/metadata")
    lobby = parse_lobby(metadata, account_id, heroes)
    try:
        cache.put(match_id, metadata)
    except OSError as e:
        log.warning("Could not cache Deadlock match %s: %s", match_id, e)
    return lobby


def _to_row(entry, heroes, items_by_match):
    """Map one raw match-history entry to a table row."""
    row = {column: entry.get(field) for column, field in HISTORY_FIELDS.items()}
    for column in ("kills", "deaths", "assists", "net_worth", "duration_s", "start_time"):
        row[column] = int(row[column] or 0)
    row["hero_id"] = int(row["hero_id"] or 0)
    row["hero"] = hero_for(row["hero_id"], heroes).name
    row["mode"] = mode_name(row["mode"])
    team, result = entry.get(TEAM_FIELD), entry.get(RESULT_FIELD)
    row["won"] = team is not None and team == result
    bought = (items_by_match or {}).get(row["match_id"])
    row["items"] = list(bought) if bought is not None else []
    row["items_loaded"] = bought is not None
    return row


def to_frame(history, heroes, items_by_match=None):
    """Return a DataFrame with one row per match, newest first, in ``COLUMNS`` order.

    ``items_by_match`` maps match IDs to bought item IDs (or ``None`` when a game's items
    did not load). Without it every row has empty ``items`` and ``items_loaded`` False.
    """
    rows = [_to_row(entry, heroes, items_by_match) for entry in history]
    return libraries.pandas().DataFrame(rows, columns=COLUMNS)


def mode_name(mode):
    """Return the display name for a ``match_mode`` number, or ``Mode <n>`` when unknown."""
    try:
        number = int(mode)
    except (TypeError, ValueError):
        return f"Mode {mode}"
    return MODE_NAMES.get(number, f"Mode {number}")


def _kda(kills, deaths, assists):
    """(kills + assists) / deaths, counting zero deaths as one."""
    return (kills + assists) / max(deaths, 1)


def hero_stats(frame):
    """Return one row per hero with games, wins and win rate, most played first.

    Ties are broken by wins, then by hero name. Columns: hero_id, hero, games, wins,
    win_rate (0 to 1).
    """
    columns = ["hero_id", "hero", "games", "wins", "win_rate"]
    if frame.empty:
        return libraries.pandas().DataFrame(columns=columns)
    grouped = frame.groupby(["hero_id", "hero"], as_index=False).agg(
        games=("won", "size"), wins=("won", "sum")
    )
    grouped["wins"] = grouped["wins"].astype(int)
    grouped["win_rate"] = grouped["wins"] / grouped["games"]
    grouped = grouped.sort_values(["games", "wins", "hero"], ascending=[False, False, True])
    return grouped[columns].reset_index(drop=True)


def summary(frame):
    """Return the tile numbers for a table of games. An empty frame gives zeros.

    Keys: games, wins, losses, win_rate (0 to 1), avg_kda (per-game average, zero deaths
    counted as one), avg_souls (average ``net_worth``), and the most played hero as
    top_hero (name or ``None``), top_hero_games and top_hero_win_rate.
    """
    games = len(frame)
    wins = int(frame["won"].sum()) if games else 0
    result = {
        "games": games,
        "wins": wins,
        "losses": games - wins,
        "win_rate": wins / games if games else 0.0,
        "avg_kda": 0.0,
        "avg_souls": 0.0,
        "top_hero": None,
        "top_hero_games": 0,
        "top_hero_win_rate": 0.0,
    }
    if not games:
        return result
    kdas = [
        _kda(int(k), int(d), int(a))
        for k, d, a in zip(frame["kills"], frame["deaths"], frame["assists"], strict=True)
    ]
    result["avg_kda"] = sum(kdas) / games
    result["avg_souls"] = float(frame["net_worth"].mean())
    top = hero_stats(frame).iloc[0]
    result["top_hero"] = str(top["hero"])
    result["top_hero_games"] = int(top["games"])
    result["top_hero_win_rate"] = float(top["win_rate"])
    return result


def item_counts(frame, items, top=10):
    """Count how many games each shop item was bought in, over games whose items loaded.

    Returns ``{"counts": [(item_id, name, games), ...], "loaded": N, "total": M}``, with
    the ``top`` most bought first (ties by name), for the "items from N of M games" note.
    """
    loaded = frame[frame["items_loaded"].astype(bool)] if len(frame) else frame
    counts = {}
    for bought in loaded["items"]:
        for item_id in set(shop_item_ids(bought, items)):
            counts[item_id] = counts.get(item_id, 0) + 1
    named = [(i, item_for(i, items).name, n) for i, n in counts.items()]
    named.sort(key=lambda entry: (-entry[2], entry[1]))
    return {"counts": named[:top], "loaded": len(loaded), "total": len(frame)}


def modes(frame):
    """Return the mode names found in the table, sorted by name."""
    return sorted(frame["mode"].dropna().unique().tolist()) if len(frame) else []


def filter_modes(frame, selected):
    """Return only the games whose mode is in ``selected``. No new calls are made.

    Selecting no modes gives an empty table with the same columns.
    """
    return frame[frame["mode"].isin(list(selected))].reset_index(drop=True)
