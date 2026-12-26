"""DotaData: recent Dota 2 matches and the hero list from OpenDota.

Network calls go through ``sabre_tracker.http`` and run on worker threads only. The
pure functions (``to_frame``, ``summary`` and the other stats helpers) hold the stats
logic, so the tab only draws. OpenDota's public API needs no key.

All of a player's games come from one ``players/{id}/matches`` call that asks only for
the fields the tab shows. Dota 2 has no item data in this app (FR5.7).
"""

import logging
import threading
from dataclasses import dataclass
from datetime import UTC, datetime

from sabre_tracker import http, libraries
from sabre_tracker.cache import MatchCache
from sabre_tracker.games.lobby import LobbyPlayer, make_lobby, whole_number
from sabre_tracker.http import ApiError, ServiceDelayed, ServiceError, ServiceUnavailable
from sabre_tracker.players import parse_players, search_name
from sabre_tracker.settings import clean_name
from sabre_tracker.ui.format import time_ago

log = logging.getLogger(__name__)

API_BASE = "https://api.opendota.com/api"
# Hero images: OpenDota's hero list gives a path (``img``) on Valve's Steam CDN.
HERO_IMAGE_HOST = "https://cdn.cloudflare.steamstatic.com"
MIN_GAMES = 1
MAX_GAMES = 20
# Player slots 0-127 are Radiant, 128 and up are Dire.
DIRE_SLOT_START = 128

# The one place that maps OpenDota match fields to our column names. Each OpenDota field
# here is also asked for with ``project=``, so the reply carries nothing else we need.
MATCH_FIELDS = {
    "match_id": "match_id",
    "hero_id": "hero_id",
    "kills": "kills",
    "deaths": "deaths",
    "assists": "assists",
    "gold_per_min": "gold_per_min",
    "xp_per_min": "xp_per_min",
    "last_hits": "last_hits",
    "mode": "game_mode",
    "duration_s": "duration",
    "start_time": "start_time",
}
# The result comes from the player's slot and which side won.
RADIANT_WIN_FIELD = "radiant_win"
PLAYER_SLOT_FIELD = "player_slot"
PROJECT_FIELDS = (*MATCH_FIELDS.values(), RADIANT_WIN_FIELD, PLAYER_SLOT_FIELD)
NUMBER_COLUMNS = (
    "kills",
    "deaths",
    "assists",
    "gold_per_min",
    "xp_per_min",
    "last_hits",
    "duration_s",
    "start_time",
)
# Hero list (/constants/heroes): an object keyed by hero ID as text.
HERO_ID_FIELD = "id"
HERO_NAME_FIELD = "localized_name"
HERO_IMAGE_FIELD = "img"
# Player search (/search): when the player's last known match was, as ISO text.
SEARCH_LAST_MATCH_FIELD = "last_match_time"
# Match details (/matches/{match_id}): how far Radiant is ahead in gold at each minute (only
# for games OpenDota has read in full), and players[]. Only these fields are saved.
LOBBY_LEAD_FIELD = "radiant_gold_adv"
LOBBY_PLAYER_FIELDS = (
    "account_id",
    "personaname",
    "hero_id",
    "kills",
    "deaths",
    "assists",
    "hero_damage",
    "net_worth",
    "rank_tier",
    PLAYER_SLOT_FIELD,
)
# rank_tier: the medal in the tens and its stars in the ones. Immortal has no stars.
MEDAL_NAMES = {
    1: "Herald",
    2: "Guardian",
    3: "Crusader",
    4: "Archon",
    5: "Legend",
    6: "Ancient",
    7: "Divine",
    8: "Immortal",
}
# game_mode numbers, from OpenDota's public constants (/api/constants/game_mode). 22 is
# OpenDota's "all draft", the mode the Dota 2 client calls All Pick (ranked and
# unranked); 1 is the older All Pick. Unknown numbers show as "Mode <n>".
# Turbo (23) is not listed: the matches call keeps OpenDota's default significant=1,
# which leaves Turbo and other non-standard games out, by the person's choice.
MODE_NAMES = {
    1: "All Pick (classic)",
    2: "Captains Mode",
    3: "Random Draft",
    4: "Single Draft",
    5: "All Random",
    12: "Least Played",
    16: "Captains Draft",
    18: "Ability Draft",
    20: "All Random Deathmatch",
    21: "1v1 Mid",
    22: "All Pick",
}

COLUMNS = [
    "match_id",
    "hero_id",
    "hero",
    "kills",
    "deaths",
    "assists",
    "gold_per_min",
    "xp_per_min",
    "last_hits",
    "won",
    "mode",
    "mode_name",
    "duration_s",
    "start_time",
]

NO_PUBLIC_MATCHES_TEXT = "No public Dota 2 matches found for this Steam ID."
EXPOSE_DATA_TEXT = (
    'In Dota 2, turn on "Expose Public Match Data" (Settings > Options > Social), '
    "play a game, then search again."
)


class NoPublicMatches(Exception):
    """OpenDota has no public matches for the player (private data or no games)."""

    def __init__(self, message=f"{NO_PUBLIC_MATCHES_TEXT} {EXPOSE_DATA_TEXT}"):
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class DotaHero:
    """A hero's display name and icon URL (``None`` when the hero list has no image)."""

    hero_id: int
    name: str
    icon_url: str | None


@dataclass(frozen=True)
class LoadResult:
    """Games to show: fresh from the service, or a saved list (``stale``) with its time."""

    history: list
    stale: bool = False
    saved_at: float | None = None


_heroes_cache = None
_heroes_lock = threading.Lock()


def validate_count(count):
    """Return ``count`` when it is a whole number from 1 to 20, else raise ``ValueError``."""
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError(f"Games must be a whole number from {MIN_GAMES} to {MAX_GAMES}.")
    if not MIN_GAMES <= count <= MAX_GAMES:
        raise ValueError(f"Games must be from {MIN_GAMES} to {MAX_GAMES}.")
    return count


def _last_played(entry):
    """Activity text for a player search row, or ``""`` when the time is missing or broken."""
    try:
        played = datetime.fromisoformat(entry.get(SEARCH_LAST_MATCH_FIELD))
    except (TypeError, ValueError):
        return ""
    if played.tzinfo is None:
        played = played.replace(tzinfo=UTC)
    return f"last played {time_ago(played.timestamp())}"


def search_players(name, get_json=http.get_json):
    """Return the ``PlayerMatch`` rows for a Steam name, in OpenDota's order.

    Raises ``ValueError`` for an empty name, ``NoPlayersFound`` when nobody matches and an
    ``ApiError`` subclass when the call fails.
    """
    name = search_name(name)
    reply = get_json(f"{API_BASE}/search", params={"q": name})
    return parse_players(reply, name, _last_played)


def fetch_matches(account_id, count, get_json=http.get_json):
    """Return the newest ``count`` raw OpenDota matches for a 32-bit account ID, newest first.

    One call, asking only for the fields in ``PROJECT_FIELDS``. Raises ``ValueError`` for
    a bad count, ``NoPublicMatches`` for an empty reply and an ``ApiError`` subclass when
    the call fails.
    """
    validate_count(count)
    url = f"{API_BASE}/players/{int(account_id)}/matches"
    params = {"limit": count, "project": list(PROJECT_FIELDS)}
    reply = get_json(url, params=params)
    if not isinstance(reply, list):
        raise ApiError("The Dota 2 service sent an unexpected reply.")
    matches = [m for m in reply if isinstance(m, dict) and m.get("match_id") is not None]
    if not matches:
        raise NoPublicMatches()
    matches.sort(key=lambda m: m.get("start_time") or 0, reverse=True)
    return matches[:count]


def load_games(account_id, count, cache=None, get_json=http.get_json):
    """Load the newest ``count`` games, saving them so they can be shown when offline.

    On success the game list is saved through MatchCache and a fresh ``LoadResult`` is
    returned. When OpenDota is down or delayed and a saved list exists, that list is
    returned trimmed to ``count``, with ``stale=True`` and the time it was saved. Any
    other error (bad count, no public matches, other service errors) is raised.
    """
    validate_count(count)
    cache = cache or MatchCache("dota")
    try:
        matches = fetch_matches(account_id, count, get_json=get_json)
    except (ServiceUnavailable, ServiceDelayed):
        saved = cache.load_player_games(int(account_id))
        if not saved or not saved[0]:
            raise
        matches, saved_at = saved
        log.info("Dota 2 service unavailable; showing games saved at %s", saved_at)
        matches = sorted(matches, key=lambda m: m.get("start_time") or 0, reverse=True)
        return LoadResult(matches[:count], stale=True, saved_at=saved_at)
    try:
        cache.save_player_games(int(account_id), matches)
    except OSError as e:
        log.warning("Could not save the Dota 2 game list: %s", e)
    return LoadResult(matches)


def describe_error(error):
    """Return ``(message, next_step)`` for the tab to show when a search fails."""
    if isinstance(error, ServiceUnavailable):
        return (
            "The Dota 2 service (OpenDota) can't be reached right now.",
            "Check your internet connection, then try again later.",
        )
    if isinstance(error, ServiceDelayed):
        return (
            "The Dota 2 service (OpenDota) is busy, so results are delayed.",
            "Wait a minute, then try again soon.",
        )
    if isinstance(error, NoPublicMatches):
        return (NO_PUBLIC_MATCHES_TEXT, EXPOSE_DATA_TEXT)
    if isinstance(error, ServiceError) and error.status == 404:
        return (
            "No Dota 2 player found for this Steam ID.",
            "Check the Steam ID (your Steam friend code) and try again.",
        )
    if isinstance(error, ServiceError):
        return (
            f"The Dota 2 service answered with an error (HTTP {error.status}).",
            "Check the Steam ID, then try again later.",
        )
    if isinstance(error, ApiError):
        return (error.message, "Try again later.")
    return (
        "Something went wrong loading your games.",
        "Try again. If it keeps happening, restart the app.",
    )


def parse_heroes(constants):
    """Turn OpenDota's ``/constants/heroes`` object into ``{hero_id: DotaHero}``."""
    heroes = {}
    for entry in constants.values() if isinstance(constants, dict) else []:
        if not isinstance(entry, dict):
            continue
        try:
            hero_id = int(entry[HERO_ID_FIELD])
        except (KeyError, TypeError, ValueError):
            continue
        name = entry.get(HERO_NAME_FIELD) or f"Hero {hero_id}"
        image = entry.get(HERO_IMAGE_FIELD)
        icon_url = f"{HERO_IMAGE_HOST}{image}" if isinstance(image, str) and image else None
        heroes[hero_id] = DotaHero(hero_id, name, icon_url)
    return heroes


def fetch_heroes(get_json=http.get_json):
    """Return ``{hero_id: DotaHero}``, loaded once per run and kept in memory.

    A failed call raises an ``ApiError`` subclass and is retried on the next call.
    """
    global _heroes_cache
    with _heroes_lock:
        if _heroes_cache is None:
            _heroes_cache = parse_heroes(get_json(f"{API_BASE}/constants/heroes"))
        return _heroes_cache


def hero_for(hero_id, heroes):
    """Return the hero for an ID, or a ``Hero <id>`` fallback with no icon."""
    hero = heroes.get(hero_id)
    return hero if hero else DotaHero(hero_id, f"Hero {hero_id}", None)


def mode_name(mode):
    """Return the display name for a ``game_mode`` number, or ``Mode <n>`` when unknown."""
    try:
        number = int(mode)
    except (TypeError, ValueError):
        return f"Mode {mode}"
    return MODE_NAMES.get(number, f"Mode {number}")


def match_won(player_slot, radiant_win):
    """Return whether the player won, or ``None`` when the result is unknown.

    A slot below 128 is Radiant. A missing ``radiant_win`` (an abandoned game) or a
    missing slot gives ``None``, so the game does not count towards the win rate.
    """
    if radiant_win is None or player_slot is None:
        return None
    try:
        radiant = int(player_slot) < DIRE_SLOT_START
    except (TypeError, ValueError):
        return None
    return radiant == bool(radiant_win)


# -------------------------------
# One game's lobby
# -------------------------------
def medal_name(rank_tier):
    """``Legend 3`` for a ``rank_tier`` of 53, or ``""`` when there is no medal."""
    tier = whole_number(rank_tier)
    if tier is None or tier // 10 not in MEDAL_NAMES:
        return ""
    name, stars = MEDAL_NAMES[tier // 10], tier % 10
    return f"{name} {stars}" if stars and name != "Immortal" else name


def _lobby_data(reply):
    """The part of a match reply the game screen uses, or ``None`` for the wrong shape."""
    players = reply.get("players") if isinstance(reply, dict) else None
    entries = [
        {field: p.get(field) for field in LOBBY_PLAYER_FIELDS}
        for p in (players if isinstance(players, list) else [])
        if isinstance(p, dict) and whole_number(p.get(PLAYER_SLOT_FIELD)) is not None
    ]
    if not entries:
        return None
    lead = reply.get(LOBBY_LEAD_FIELD)
    return {
        RADIANT_WIN_FIELD: reply.get(RADIANT_WIN_FIELD),
        LOBBY_LEAD_FIELD: lead if isinstance(lead, list) else None,
        "players": entries,
    }


def parse_lobby(data, account_id, heroes):
    """Turn a match reply (or its saved part) into a ``Lobby``.

    Raises ``ApiError`` when it has no players. Someone with a private profile has no
    account ID or name; their numbers still count.
    """
    data = _lobby_data(data)
    if data is None:
        raise ApiError("OpenDota sent no players for this game.")
    players, hidden = [], 0
    for entry in data["players"]:
        hero = hero_for(whole_number(entry["hero_id"]) or 0, heroes)
        account, name = whole_number(entry["account_id"]), clean_name(entry["personaname"])
        hidden += not name
        players.append(
            LobbyPlayer(
                team=int(whole_number(entry[PLAYER_SLOT_FIELD]) >= DIRE_SLOT_START),
                character=hero.name,
                name=name,
                is_you=account == int(account_id),
                kills=whole_number(entry["kills"]),
                deaths=whole_number(entry["deaths"]),
                assists=whole_number(entry["assists"]),
                damage=whole_number(entry["hero_damage"]),
                wealth=whole_number(entry["net_worth"]),
                medal=medal_name(entry["rank_tier"]),
                icon_url=hero.icon_url,
            )
        )
    radiant_win = data[RADIANT_WIN_FIELD]
    radiant_won = None if radiant_win is None else bool(radiant_win)
    teams = {
        0: ("Radiant", radiant_won),
        1: ("Dire", None if radiant_won is None else not radiant_won),
    }
    first = next((p.team for p in players if p.is_you), 0)
    sign = 1 if first == 0 else -1
    gold = [whole_number(value) for value in data[LOBBY_LEAD_FIELD] or []]
    lead = [(60 * i, sign * value) for i, value in enumerate(gold) if value is not None]
    notes = []
    if hidden:
        notes.append(f"{hidden} of {len(players)} players keep their name private.")
    if not any(p.medal for p in players):
        notes.append("OpenDota has no ranked medals for this game.")
    missing = "" if lead else "OpenDota has no gold over time for this game."
    return make_lobby(players, teams, "Net worth", lead, missing, notes)


def fetch_lobby(match_id, account_id, heroes, cache=None, get_json=http.get_json):
    """Return everyone in one game as a ``Lobby``. OpenDota is asked once per game.

    Only the fields the game screen uses are saved. Raises an ``ApiError`` subclass when the
    call fails or the reply has no players.
    """
    cache = cache or MatchCache("dota", "lobbies")
    data = _lobby_data(cache.get(match_id))
    if data is None:
        data = _lobby_data(get_json(f"{API_BASE}/matches/{int(match_id)}"))
        if data is not None:
            try:
                cache.put(match_id, data)
            except OSError as e:
                log.warning("Could not save Dota 2 match %s: %s", match_id, e)
    return parse_lobby(data, account_id, heroes)


def _number(value):
    """An int from a reply field, or ``None`` when the field is missing or not a number."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_row(entry, heroes):
    """Map one raw OpenDota match to a table row. Missing fields are left empty."""
    row = {column: entry.get(field) for column, field in MATCH_FIELDS.items()}
    for column in NUMBER_COLUMNS:
        row[column] = _number(row[column])
    row["hero_id"] = _number(row["hero_id"]) or 0
    row["hero"] = hero_for(row["hero_id"], heroes).name
    row["mode"] = _number(row["mode"])
    row["mode_name"] = mode_name(row["mode"])
    row["won"] = match_won(entry.get(PLAYER_SLOT_FIELD), entry.get(RADIANT_WIN_FIELD))
    return row


def to_frame(matches, heroes):
    """Return a DataFrame with one row per match, newest first, in ``COLUMNS`` order.

    ``won`` is True, False or ``None`` (result unknown). A number missing from the reply
    is left empty rather than shown as zero.
    """
    rows = [_to_row(entry, heroes) for entry in matches]
    rows.sort(key=lambda r: r["start_time"] or 0, reverse=True)
    frame = libraries.pandas().DataFrame(rows, columns=COLUMNS)
    frame["won"] = frame["won"].astype(object)
    return frame


def _known(won):
    """The known results in a ``won`` column as bools, skipping empty ones."""
    # NaN is the only value unequal to itself.
    return [bool(value) for value in won if value is not None and value == value]


def _wins(won):
    """Number of games won in a ``won`` column."""
    return sum(_known(won))


def _decided(won):
    """Number of games with a known result in a ``won`` column."""
    return len(_known(won))


def _kda(kills, deaths, assists):
    """(kills + assists) / deaths, counting zero deaths as one."""
    return (kills + assists) / max(deaths, 1)


def _mean(column):
    """Average of a number column, skipping empty values; 0.0 when nothing is left."""
    values = libraries.pandas().to_numeric(column, errors="coerce").dropna()
    return float(values.mean()) if len(values) else 0.0


def hero_stats(frame):
    """Return one row per hero with games, wins and win rate, most played first.

    Ties are broken by wins, then by hero name. The win rate counts only games with a
    known result. Columns: hero_id, hero, games, wins, win_rate (0 to 1).
    """
    pd = libraries.pandas()
    columns = ["hero_id", "hero", "games", "wins", "win_rate"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    for (hero_id, hero), group in frame.groupby(["hero_id", "hero"]):
        wins, decided = _wins(group["won"]), _decided(group["won"])
        rows.append(
            {
                "hero_id": int(hero_id),
                "hero": hero,
                "games": len(group),
                "wins": wins,
                "win_rate": wins / decided if decided else 0.0,
            }
        )
    stats = pd.DataFrame(rows, columns=columns)
    stats = stats.sort_values(["games", "wins", "hero"], ascending=[False, False, True])
    return stats.reset_index(drop=True)


def summary(frame):
    """Return the tile numbers for a table of games. An empty frame gives zeros.

    Keys: games (all shown), wins, losses and win_rate (0 to 1, decided games only),
    avg_kda (per-game average, zero deaths counted as one), avg_gpm, avg_xpm,
    avg_last_hits, and the most played hero as top_hero (name or ``None``),
    top_hero_games and top_hero_win_rate.
    """
    games = len(frame)
    wins = _wins(frame["won"]) if games else 0
    decided = _decided(frame["won"]) if games else 0
    result = {
        "games": games,
        "wins": wins,
        "losses": decided - wins,
        "win_rate": wins / decided if decided else 0.0,
        "avg_kda": 0.0,
        "avg_gpm": 0.0,
        "avg_xpm": 0.0,
        "avg_last_hits": 0.0,
        "top_hero": None,
        "top_hero_games": 0,
        "top_hero_win_rate": 0.0,
    }
    if not games:
        return result
    to_numeric = libraries.pandas().to_numeric
    numbers = frame[["kills", "deaths", "assists"]].apply(to_numeric, errors="coerce")
    kdas = [
        _kda(int(k), int(d), int(a))
        for k, d, a in numbers.dropna().itertuples(index=False, name=None)
    ]
    result["avg_kda"] = sum(kdas) / len(kdas) if kdas else 0.0
    result["avg_gpm"] = _mean(frame["gold_per_min"])
    result["avg_xpm"] = _mean(frame["xp_per_min"])
    result["avg_last_hits"] = _mean(frame["last_hits"])
    top = hero_stats(frame).iloc[0]
    result["top_hero"] = str(top["hero"])
    result["top_hero_games"] = int(top["games"])
    result["top_hero_win_rate"] = float(top["win_rate"])
    return result


def modes(frame):
    """Return the mode names found in the table, sorted by name."""
    return sorted(frame["mode_name"].dropna().unique().tolist()) if len(frame) else []


def filter_modes(frame, selected):
    """Return only the games whose mode name is in ``selected``. No new calls are made.

    Selecting no modes gives an empty table with the same columns.
    """
    return frame[frame["mode_name"].isin(list(selected))].reset_index(drop=True)
