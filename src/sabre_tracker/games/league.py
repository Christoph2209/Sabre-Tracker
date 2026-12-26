"""LeagueData: Riot account and match data, champion and item names, and League stats.

Moved from the old ``LeagueTracker.py``. Riot calls go through ``sabre_tracker.http``
with the key in the ``X-Riot-Token`` header (never in a URL or a log line) and run on
worker threads only. Match details are cached on disk through ``MatchCache("league")``.

A table row reads only the LeagueMatch fields. Runes, team side and objectives are never
read, so a game mode without them (such as Arena) still becomes a row; a missing field
is left empty. The pure functions (``to_row``, ``to_frame``, ``summary``,
``item_counts``) hold the stats logic, so the tab only draws.
"""

import logging
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from sabre_tracker import http, libraries, settings
from sabre_tracker.cache import MatchCache
from sabre_tracker.games.lobby import LobbyPlayer, make_lobby, team_lead, whole_number
from sabre_tracker.http import ApiError, ServiceDelayed, ServiceError, ServiceUnavailable
from sabre_tracker.settings import RIOT_KEY_NAME, MissingApiKey, clean_name

log = logging.getLogger(__name__)

RIOT_BASE = "https://americas.api.riotgames.com"
CDRAGON = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default"
CHAMPIONS_URL = f"{CDRAGON}/v1/champion-summary.json"
ITEMS_URL = f"{CDRAGON}/v1/items.json"
CDRAGON_ASSET_PREFIX = "/lol-game-data/assets/"

MIN_GAMES = 1
MAX_GAMES = 100
MATCH_WORKERS = 10  # Riot personal keys allow about 20 requests a second
ITEM_SLOTS = 7  # item0 to item6

COLUMNS = [
    "match_id",
    "win",
    "kills",
    "deaths",
    "assists",
    "champion_id",
    "champion",
    "role",
    "queue_id",
    "minions",
    "total_damage_dealt",
    "items",
    "game_duration",
    "game_end",
]

# Moved unchanged from the old TrackerUI.py.
ROLE_NAMES = {
    "TOP": "Top",
    "JUNGLE": "Jungle",
    "MIDDLE": "Mid",
    "BOTTOM": "Bot",
    "UTILITY": "Support",
}
QUEUE_NAMES = {
    420: "Ranked Solo",
    440: "Ranked Flex",
    400: "Normal Draft",
    430: "Normal Blind",
    490: "Quickplay",
    450: "ARAM",
    1700: "Arena",
    1900: "URF",
    900: "ARURF",
    0: "Custom",
}
TEAM_NAMES = {100: "Blue team", 200: "Red team"}
# Only Arena puts players in small groups; elsewhere this field is missing or zero.
ARENA_TEAM_FIELD = "playerSubteamId"
# Wards and trinkets are left out of the "most bought" chart.
IGNORED_ITEMS = {2055, 3340, 3363, 3364}
TOP_ITEMS = 12

RIOT_ID_ERROR = "Enter both your Riot ID and tagline (the part after #)."
KEY_REJECTED_MESSAGE = (
    "Riot did not accept the API key: it is missing, wrong or expired. "
    "Personal development keys expire every 24 hours."
)


class PlayerNotFound(ApiError):
    """Riot has no account with this Riot ID and tagline."""

    def __init__(self, game_name, tag_line):
        super().__init__(f"Couldn't find {game_name}#{tag_line}. Check the spelling and tagline.")


class RiotKeyRejected(ApiError):
    """Riot answered 401 or 403: the key is missing, wrong or expired."""

    def __init__(self, message=KEY_REJECTED_MESSAGE):
        super().__init__(message)


class NoGamesFound(Exception):
    """The player has no recent League games to show."""

    def __init__(self, message="No recent League of Legends games found for this player."):
        super().__init__(message)
        self.message = message


_champions_cache = None
_champions_lock = threading.Lock()
_items_cache = None
_items_lock = threading.Lock()


# -------------------------------
# Input checks
# -------------------------------
def validate_count(count):
    """Return ``count`` when it is a whole number from 1 to 100, else raise ``ValueError``."""
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError(f"Games must be a whole number from {MIN_GAMES} to {MAX_GAMES}.")
    if not MIN_GAMES <= count <= MAX_GAMES:
        raise ValueError(f"Games must be from {MIN_GAMES} to {MAX_GAMES}.")
    return count


def parse_riot_id(game_name, tag_line):
    """Return the trimmed ``(game_name, tag_line)``, dropping a leading ``#`` from the tag.

    Raises ``ValueError`` when either part is empty.
    """
    name = (game_name or "").strip()
    tag = (tag_line or "").strip().lstrip("#").strip()
    if not name or not tag:
        raise ValueError(RIOT_ID_ERROR)
    return name, tag


# -------------------------------
# Riot calls
# -------------------------------
def _riot_get(url, key, get_json, params=None):
    """Call Riot with the key in the header; map 401 and 403 to ``RiotKeyRejected``."""
    try:
        return get_json(url, params=params, headers={"X-Riot-Token": key})
    except ServiceError as e:
        if e.status in (401, 403):
            raise RiotKeyRejected() from e
        raise


def fetch_puuid(game_name, tag_line, key, get_json=http.get_json):
    """Return the PUUID for a Riot ID.

    Raises ``PlayerNotFound`` on a 404, ``RiotKeyRejected`` on a 401 or 403, and another
    ``ApiError`` subclass when the call fails or the reply has no PUUID.
    """
    url = (
        f"{RIOT_BASE}/riot/account/v1/accounts/by-riot-id/"
        f"{quote(game_name, safe='')}/{quote(tag_line, safe='')}"
    )
    try:
        data = _riot_get(url, key, get_json)
    except ServiceError as e:
        if e.status == 404:
            raise PlayerNotFound(game_name, tag_line) from e
        raise
    puuid = data.get("puuid") if isinstance(data, dict) else None
    if not puuid:
        raise ApiError("Riot sent an account reply without a player ID.")
    return puuid


def fetch_match_ids(puuid, count, key, get_json=http.get_json):
    """Return up to ``count`` match IDs for the player, newest first (Riot's order)."""
    validate_count(count)
    url = f"{RIOT_BASE}/lol/match/v5/matches/by-puuid/{quote(puuid, safe='')}/ids"
    ids = _riot_get(url, key, get_json, params={"start": 0, "count": count})
    if not isinstance(ids, list):
        raise ApiError("Riot sent an unexpected match list.")
    return [str(i) for i in ids if i][:count]


def _is_match(data):
    """True when ``data`` looks like a match-v5 reply (has metadata and info)."""
    return (
        isinstance(data, dict)
        and isinstance(data.get("metadata"), dict)
        and isinstance(data.get("info"), dict)
    )


def fetch_match(match_id, key, cache, get_json=http.get_json):
    """Return one match's details, from ``cache`` when saved before.

    On a miss (or a broken cache file) the match is fetched once and saved atomically.
    Raises an ``ApiError`` subclass when the call fails or the reply is not a match.
    """
    cached = cache.get(match_id)
    if _is_match(cached):
        return cached
    if cached is not None:
        log.warning("Cached League match %s has the wrong shape; refetching", match_id)
    data = _riot_get(f"{RIOT_BASE}/lol/match/v5/matches/{quote(match_id, safe='')}", key, get_json)
    if not _is_match(data):
        raise ApiError("Riot sent an unexpected match reply.")
    try:
        cache.put(match_id, data)
    except OSError as e:
        log.warning("Could not cache League match %s: %s", match_id, e)
    return data


def load_matches(match_ids, key, cache, get_json=http.get_json, workers=MATCH_WORKERS):
    """Return every match's details in ``match_ids`` order, using a thread pool.

    The first failing match raises its ``ApiError`` (the search fails, as before).
    """
    if not match_ids:
        return []
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(match_ids)))) as pool:
        return list(pool.map(lambda m: fetch_match(m, key, cache, get_json), match_ids))


# -------------------------------
# Rows and table
# -------------------------------
def _int_or_none(value):
    """Return ``value`` as an int, or ``None`` when missing or not a number."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _find_player(match_json, puuid):
    """Return the participant dict for ``puuid``, or ``None`` when the player is not in it."""
    players = match_json.get("info", {}).get("participants") or []
    for player in players:
        if isinstance(player, dict) and player.get("puuid") == puuid:
            return player
    # Older replies may lack puuid on participants: fall back to the metadata order.
    order = match_json.get("metadata", {}).get("participants") or []
    if puuid in order:
        index = order.index(puuid)
        if index < len(players) and isinstance(players[index], dict):
            return players[index]
    return None


def to_row(match_json, puuid):
    """Map one match-v5 reply to a LeagueMatch row, or ``None`` when the player is absent.

    Only the entity's fields are read. A missing number is ``None`` and a missing role is
    ``""``. ``minions`` is lane plus neutral minions, ``items`` the non-zero ``item0`` to
    ``item6``, and ``game_end`` is in Unix seconds (Riot sends milliseconds).
    """
    if not _is_match(match_json):
        return None
    player = _find_player(match_json, puuid)
    if player is None:
        return None
    info = match_json["info"]

    lane, neutral = (
        _int_or_none(player.get("totalMinionsKilled")),
        _int_or_none(player.get("neutralMinionsKilled")),
    )
    minions = None if lane is None and neutral is None else (lane or 0) + (neutral or 0)

    items = []
    for slot in range(ITEM_SLOTS):
        item_id = _int_or_none(player.get(f"item{slot}"))
        if item_id:
            items.append(item_id)

    end_ms = _int_or_none(info.get("gameEndTimestamp"))
    duration = _int_or_none(info.get("gameDuration"))
    if duration is not None and end_ms is None:
        # Before patch 11.20 Riot sent gameDuration in milliseconds and no end time.
        duration //= 1000

    return {
        "match_id": match_json["metadata"].get("matchId"),
        "win": bool(player.get("win")),
        "kills": _int_or_none(player.get("kills")),
        "deaths": _int_or_none(player.get("deaths")),
        "assists": _int_or_none(player.get("assists")),
        "champion_id": _int_or_none(player.get("championId")),
        "champion": "",
        "role": player.get("teamPosition") or "",
        "queue_id": _int_or_none(info.get("queueId")),
        "minions": minions,
        "total_damage_dealt": _int_or_none(player.get("totalDamageDealtToChampions")),
        "items": items,
        "game_duration": duration,
        "game_end": None if end_ms is None else end_ms // 1000,
    }


def champion_name(champion_id, champions):
    """Return the champion's name, or ``Champion <id>`` when it is not in ``champions``."""
    name = champions.get(champion_id) if champion_id is not None else None
    return name or f"Champion {champion_id if champion_id is not None else '?'}"


def to_frame(matches, puuid, champions):
    """Return a DataFrame with one row per match, newest first, in ``COLUMNS`` order.

    A match that does not include the player is skipped with a warning.
    """
    rows = []
    for match_json in matches:
        row = to_row(match_json, puuid)
        if row is None:
            log.warning("Skipping a League match without the player's data")
            continue
        row["champion"] = champion_name(row["champion_id"], champions)
        rows.append(row)
    # Newest first; rows with no end time keep their order at the end.
    rows.sort(key=lambda r: (r["game_end"] is None, -(r["game_end"] or 0)))
    return libraries.pandas().DataFrame(rows, columns=COLUMNS)


# -------------------------------
# One game's lobby
# -------------------------------
def _gold_readings(timeline):
    """The gold in a timeline reply as ``[[seconds, {participant ID: gold}], ...]``.

    Raises ``ApiError`` when the reply is not a timeline.
    """
    info = timeline.get("info") if isinstance(timeline, dict) else None
    frames = info.get("frames") if isinstance(info, dict) else None
    readings = []
    for frame in frames if isinstance(frames, list) else []:
        moment = whole_number(frame.get("timestamp")) if isinstance(frame, dict) else None
        players = frame.get("participantFrames") if moment is not None else None
        if not isinstance(players, dict):
            continue
        gold = {
            number: whole_number(entry.get("totalGold"))
            for number, entry in players.items()
            if isinstance(entry, dict)
        }
        readings.append([moment // 1000, gold])
    if not readings:
        raise ApiError("Riot sent no gold over time for this game.")
    return readings


def _saved_gold(saved):
    """The saved gold readings, or ``None`` when missing or the wrong shape."""
    readings = saved.get("gold") if isinstance(saved, dict) else None
    if not isinstance(readings, list) or not readings:
        return None
    good = all(
        isinstance(r, list) and len(r) == 2 and isinstance(r[0], int) and isinstance(r[1], dict)
        for r in readings
    )
    return readings if good else None


def fetch_gold(match_id, cache=None, get_json=http.get_json):
    """Return a game's gold over time (see ``_gold_readings``), asking Riot once per game.

    Only the gold is saved: a whole timeline is over a megabyte. Raises ``MissingApiKey`` or
    an ``ApiError`` subclass.
    """
    cache = cache or MatchCache("league", "timelines")
    readings = _saved_gold(cache.get(match_id))
    if readings is not None:
        return readings
    key = settings.require_api_key(RIOT_KEY_NAME)
    url = f"{RIOT_BASE}/lol/match/v5/matches/{quote(match_id, safe='')}/timeline"
    readings = _gold_readings(_riot_get(url, key, get_json))
    try:
        cache.put(match_id, {"gold": readings})
    except OSError as e:
        log.warning("Could not save the timeline of League match %s: %s", match_id, e)
    return readings


def _lobby_team(participant):
    """The number of a participant's team, and its name."""
    group = whole_number(participant.get(ARENA_TEAM_FIELD))
    if group:
        return group, f"Team {group}"
    team = whole_number(participant.get("teamId")) or 0
    return team, TEAM_NAMES.get(team, "Players")


def parse_lobby(match_json, puuid, champions, readings=(), lead_missing=""):
    """Turn a match-v5 reply into a ``Lobby``. Raises ``ApiError`` when it has no players.

    ``readings`` is the gold over time from ``fetch_gold``, or empty with ``lead_missing``
    saying why there is none.
    """
    listed = match_json["info"].get("participants") if _is_match(match_json) else None
    entries = [p for p in listed if isinstance(p, dict)] if isinstance(listed, list) else []
    if not entries:
        raise ApiError("Riot sent no players for this game.")
    you = _find_player(match_json, puuid)
    players, teams, numbers = [], {}, {}
    for position, entry in enumerate(entries, start=1):
        team, team_name = _lobby_team(entry)
        champion_id = whole_number(entry.get("championId"))
        won = entry.get("win")
        teams[team] = (team_name, won if isinstance(won, bool) else None)
        numbers[str(entry.get("participantId") or position)] = team
        players.append(
            LobbyPlayer(
                team=team,
                character=champion_name(champion_id, champions),
                # Before Riot IDs, players had one summoner name.
                name=clean_name(entry.get("riotIdGameName") or entry.get("summonerName")),
                is_you=entry is you,
                kills=whole_number(entry.get("kills")),
                deaths=whole_number(entry.get("deaths")),
                assists=whole_number(entry.get("assists")),
                damage=whole_number(entry.get("totalDamageDealtToChampions")),
                wealth=whole_number(entry.get("goldEarned")),
                icon_url=champion_icon_url(champion_id),
            )
        )
    lead = []
    if len(teams) == 2:
        first = next((p.team for p in players if p.is_you), min(teams))
        series = []
        for number, team in numbers.items():
            gold = [(seconds, whole_number(values.get(number))) for seconds, values in readings]
            series.append((team, [reading for reading in gold if reading[1] is not None]))
        lead = team_lead(series, first)
    else:
        lead_missing = "A team lead needs exactly two teams, and this game mode has others."
    if not lead and not lead_missing:
        lead_missing = "Riot sent no gold over time for this game."
    notes = ("Riot's match data has no ranked medals.",)
    return make_lobby(players, teams, "Gold", lead, lead_missing, notes)


def fetch_lobby(match_id, puuid, champions, cache=None, timelines=None, get_json=http.get_json):
    """Return everyone in one game as a ``Lobby``, from the match saved on disk.

    A match that was not saved is fetched. The gold over time is one more call the first
    time a game is opened; when it fails, the rest is still returned and says why. Raises
    ``MissingApiKey`` or an ``ApiError`` subclass when the match itself cannot be read.
    """
    cache = cache or MatchCache("league")
    match_json = cache.get(match_id)
    if not _is_match(match_json):
        key = settings.require_api_key(RIOT_KEY_NAME)
        match_json = fetch_match(match_id, key, cache, get_json)
    if len(parse_lobby(match_json, puuid, champions).teams) != 2:
        return parse_lobby(match_json, puuid, champions)  # no lead, so no call for one
    try:
        readings, missing = fetch_gold(match_id, timelines, get_json), ""
    except (ApiError, MissingApiKey) as e:
        log.warning("No gold over time for League match %s: %s", match_id, e.message)
        readings, missing = (), f"The gold over time could not be loaded. {e.message}"
    return parse_lobby(match_json, puuid, champions, readings, missing)


# -------------------------------
# CommunityDragon names and icons
# -------------------------------
def parse_champions(summary_json):
    """Turn ``champion-summary.json`` into ``{champion_id: name}`` (skipping the -1 "None")."""
    champions = {}
    for entry in summary_json if isinstance(summary_json, list) else []:
        champion_id = _int_or_none(entry.get("id")) if isinstance(entry, dict) else None
        if champion_id is None or champion_id < 0 or not entry.get("name"):
            continue
        champions[champion_id] = entry["name"]
    return champions


def fetch_champions(get_json=http.get_json):
    """Return ``{champion_id: name}``, loaded once per run and kept in memory.

    A failed call raises an ``ApiError`` subclass and is retried on the next call.
    """
    global _champions_cache
    with _champions_lock:
        if _champions_cache is None:
            _champions_cache = parse_champions(get_json(CHAMPIONS_URL))
        return _champions_cache


def icon_url(icon_path):
    """Build a CommunityDragon URL from an ``iconPath`` (lower case, as the CDN needs)."""
    if not icon_path:
        return None
    path = icon_path.replace(CDRAGON_ASSET_PREFIX, "").lstrip("/").lower()
    return f"{CDRAGON}/{path}"


def parse_items(items_json):
    """Turn ``items.json`` into ``{item_id: (name, icon URL or None)}``."""
    items = {}
    for entry in items_json if isinstance(items_json, list) else []:
        item_id = _int_or_none(entry.get("id")) if isinstance(entry, dict) else None
        if item_id is None:
            continue
        items[item_id] = (entry.get("name") or f"Item {item_id}", icon_url(entry.get("iconPath")))
    return items


def fetch_items(get_json=http.get_json):
    """Return ``{item_id: (name, icon URL)}``, loaded once per run and kept in memory.

    A failed call raises an ``ApiError`` subclass and is retried on the next call.
    """
    global _items_cache
    with _items_lock:
        if _items_cache is None:
            _items_cache = parse_items(get_json(ITEMS_URL))
        return _items_cache


def item_name(item_id, items):
    """Return the item's name, or ``Item <id>`` when it is unknown."""
    entry = items.get(item_id)
    return entry[0] if entry else f"Item {item_id}"


def item_icon_url(item_id, items):
    """Return the item's icon URL, or ``None`` when it is unknown."""
    entry = items.get(item_id)
    return entry[1] if entry else None


def champion_icon_url(champion_id):
    """Return the CommunityDragon square icon URL for a champion, or ``None``."""
    champion_id = _int_or_none(champion_id)
    return None if champion_id is None else f"{CDRAGON}/v1/champion-icons/{champion_id}.png"


# -------------------------------
# Loading for the tab
# -------------------------------
def load_player(
    game_name,
    tag_line,
    count,
    cache=None,
    get_json=http.get_json,
    champions=None,
):
    """Load a player's newest ``count`` games as a LeagueMatch table (see ``load_games``)."""
    return load_games(game_name, tag_line, count, cache, get_json, champions)[1]


def load_games(
    game_name,
    tag_line,
    count,
    cache=None,
    get_json=http.get_json,
    champions=None,
):
    """Return ``(PUUID, LeagueMatch table)`` for a player's newest ``count`` games.

    The Riot key is checked first, so a missing key raises ``MissingApiKey`` before any
    call. Raises ``ValueError`` for bad input, ``PlayerNotFound``, ``NoGamesFound`` or an
    ``ApiError`` subclass. Champion names fall back to ``Champion <id>`` when the
    CommunityDragon list cannot be loaded.
    """
    key = settings.require_api_key(RIOT_KEY_NAME)
    game_name, tag_line = parse_riot_id(game_name, tag_line)
    validate_count(count)
    cache = cache or MatchCache("league")
    puuid = fetch_puuid(game_name, tag_line, key, get_json)
    match_ids = fetch_match_ids(puuid, count, key, get_json)
    if not match_ids:
        raise NoGamesFound()
    matches = load_matches(match_ids, key, cache, get_json)
    if champions is None:
        try:
            champions = fetch_champions(get_json)
        except ApiError as e:
            log.warning("Champion names unavailable, showing IDs: %s", e.message)
            champions = {}
    frame = to_frame(matches, puuid, champions)
    if frame.empty:
        raise NoGamesFound()
    return puuid, frame


def describe_error(error):
    """Return ``(message, next_step)`` for the tab to show when a search fails."""
    if isinstance(error, MissingApiKey):
        return (error.message, "Add the key, then press Search again. No restart is needed.")
    if isinstance(error, RiotKeyRejected):
        return (error.message, f"Put a fresh key in {settings.key_file_path()}, then try again.")
    if isinstance(error, PlayerNotFound):
        return (error.message, "Use the Riot ID shown in your League client, then try again.")
    if isinstance(error, NoGamesFound):
        return (error.message, "Play a game or check the Riot ID, then try again.")
    if isinstance(error, ServiceUnavailable):
        return (
            "Riot's service can't be reached right now.",
            "Check your internet connection, then try again later.",
        )
    if isinstance(error, ServiceDelayed):
        return (
            "Riot is limiting requests, so results are delayed.",
            "Wait a minute, or search fewer games, then try again.",
        )
    if isinstance(error, ServiceError):
        return (
            f"Riot answered with an error (HTTP {error.status}).",
            "Check the Riot ID, then try again later.",
        )
    if isinstance(error, ApiError):
        return (error.message, "Try again later.")
    if isinstance(error, ValueError):
        return (str(error), "Fix the search box, then press Search.")
    return (
        "Something went wrong loading your games.",
        "Try again. If it keeps happening, restart the app.",
    )


# -------------------------------
# Stats
# -------------------------------
def _total(frame, column):
    """Sum a column, skipping empty values."""
    return float(frame[column].sum(skipna=True)) if len(frame) else 0.0


def _mean(frame, column):
    """Average a column over the games that have a value, or 0.0 when none do."""
    if not len(frame):
        return 0.0
    value = frame[column].mean(skipna=True)
    return 0.0 if libraries.pandas().isna(value) else float(value)


def summary(frame):
    """Return the tile numbers for a table of games. An empty frame gives zeros.

    Keys: games, wins, losses, win_rate (0 to 1); kda from the totals (zero deaths
    counted as one) with avg_kills, avg_deaths and avg_assists per game; cs_per_min and
    cs_per_game; damage_per_game and damage_per_min; and the most played champion as
    top_champion (name or ``None``), top_champion_games and top_champion_win_rate.
    Empty values (a field missing from a game) are skipped.
    """
    games = len(frame)
    wins = int(frame["win"].astype(bool).sum()) if games else 0
    result = {
        "games": games,
        "wins": wins,
        "losses": games - wins,
        "win_rate": wins / games if games else 0.0,
        "kda": 0.0,
        "avg_kills": 0.0,
        "avg_deaths": 0.0,
        "avg_assists": 0.0,
        "cs_per_min": 0.0,
        "cs_per_game": 0.0,
        "damage_per_game": 0.0,
        "damage_per_min": 0.0,
        "top_champion": None,
        "top_champion_games": 0,
        "top_champion_win_rate": 0.0,
    }
    if not games:
        return result
    kills, deaths, assists = (_total(frame, c) for c in ("kills", "deaths", "assists"))
    minutes = max(_total(frame, "game_duration") / 60, 1)
    result.update(
        kda=(kills + assists) / max(deaths, 1),
        avg_kills=kills / games,
        avg_deaths=deaths / games,
        avg_assists=assists / games,
        cs_per_min=_total(frame, "minions") / minutes,
        cs_per_game=_mean(frame, "minions"),
        damage_per_game=_mean(frame, "total_damage_dealt"),
        damage_per_min=_total(frame, "total_damage_dealt") / minutes,
    )
    played = frame.assign(win=frame["win"].astype(bool)).groupby("champion", as_index=False)
    stats = played.agg(games=("win", "size"), wins=("win", "sum"))
    stats = stats.sort_values(["games", "wins", "champion"], ascending=[False, False, True])
    top = stats.iloc[0]
    result["top_champion"] = str(top["champion"])
    result["top_champion_games"] = int(top["games"])
    result["top_champion_win_rate"] = int(top["wins"]) / int(top["games"])
    return result


def item_counts(frame, top=TOP_ITEMS):
    """Return ``[(item_id, times bought), ...]``, most bought first, at most ``top``.

    Every slot counts, as before. Wards and trinkets (``IGNORED_ITEMS``) and empty slots
    are left out.
    """
    counts = Counter()
    for bought in frame["items"] if len(frame) else []:
        for item_id in bought or []:
            if item_id and int(item_id) not in IGNORED_ITEMS:
                counts[int(item_id)] += 1
    return counts.most_common(top)


def queue_name(queue_id):
    """Return the display name for a queue ID, or ``Game`` when unknown (as before)."""
    return QUEUE_NAMES.get(queue_id, "Game")


def role_name(role):
    """Return the display name for a ``teamPosition``, or ``""`` when there is none."""
    return ROLE_NAMES.get(role, "")
