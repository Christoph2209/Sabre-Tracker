"""DeadlockData: match history and hero assets from the community Deadlock API.

Network calls go through ``sabre_tracker.http`` and run on worker threads only. The
pure functions (``to_frame``, ``summary``) hold the stats logic, so the tab only draws.
The public API needs no key.
"""

import logging
import threading
from dataclasses import dataclass

import pandas as pd

from sabre_tracker import http
from sabre_tracker.http import ApiError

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


_heroes_cache = None
_heroes_lock = threading.Lock()


def validate_count(count):
    """Return ``count`` when it is a whole number from 1 to 20, else raise ``ValueError``."""
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError(f"Games must be a whole number from {MIN_GAMES} to {MAX_GAMES}.")
    if not MIN_GAMES <= count <= MAX_GAMES:
        raise ValueError(f"Games must be from {MIN_GAMES} to {MAX_GAMES}.")
    return count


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


def _to_row(entry, heroes):
    """Map one raw match-history entry to a table row."""
    row = {column: entry.get(field) for column, field in HISTORY_FIELDS.items()}
    for column in ("kills", "deaths", "assists", "net_worth", "duration_s", "start_time"):
        row[column] = int(row[column] or 0)
    row["hero_id"] = int(row["hero_id"] or 0)
    row["hero"] = hero_for(row["hero_id"], heroes).name
    team, result = entry.get(TEAM_FIELD), entry.get(RESULT_FIELD)
    row["won"] = team is not None and team == result
    return row


def to_frame(history, heroes):
    """Return a DataFrame with one row per match, newest first, in ``COLUMNS`` order."""
    rows = [_to_row(entry, heroes) for entry in history]
    return pd.DataFrame(rows, columns=COLUMNS)


def summary(frame):
    """Return games, wins, losses and win rate (0 to 1). An empty frame gives zeros."""
    games = len(frame)
    wins = int(frame["won"].sum()) if games else 0
    return {
        "games": games,
        "wins": wins,
        "losses": games - wins,
        "win_rate": wins / games if games else 0.0,
    }
