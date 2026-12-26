"""Lobby: everyone in one game, in the same shape for all three games.

Each game module turns its own data into ``LobbyPlayer`` rows and calls ``make_lobby``,
which gives every player a score and a place. No network and no window code here.

The score is out of 10 and compares a player only with the others in the same game: 5.0 is
an average game for that lobby, and twice the average or more in a measure counts as full
marks for it.
"""

import logging
from dataclasses import dataclass, replace

from sabre_tracker.http import ApiError, ServiceDelayed, ServiceError, ServiceUnavailable
from sabre_tracker.settings import MissingApiKey
from sabre_tracker.ui.format import kda_ratio

log = logging.getLogger(__name__)

# How much each measure counts in the score.
SCORE_WEIGHTS = {"kda": 0.3, "damage": 0.3, "takedowns": 0.2, "wealth": 0.2}


@dataclass(frozen=True)
class LobbyPlayer:
    """One player in a game. A number the data does not have is ``None``."""

    team: int
    character: str  # hero or champion
    name: str = ""  # empty when the data has none
    is_you: bool = False
    kills: int | None = None
    deaths: int | None = None
    assists: int | None = None
    damage: int | None = None  # to heroes or champions
    wealth: int | None = None  # gold, net worth or souls
    medal: str = ""  # empty when the data has none
    icon_url: str | None = None
    score: float | None = None
    place: int | None = None


@dataclass(frozen=True)
class Lobby:
    """A whole game: your team first, and the best score first in each team."""

    players: tuple
    teams: dict  # {team number: (name, won or None)}, in the order to show
    wealth_name: str
    lead: tuple = ()  # (seconds, how far ``first_team`` is ahead), oldest first
    lead_missing: str = ""  # why there is no lead
    notes: tuple = ()  # other things the data does not have

    @property
    def you(self):
        """The player who was looked up, or ``None`` when they are not marked in the data."""
        return next((p for p in self.players if p.is_you), None)

    @property
    def first_team(self):
        """The team number of your team, or of the first team when you are not marked."""
        return next(iter(self.teams), None)

    def team_players(self, team):
        """The players of one team, best score first."""
        return [p for p in self.players if p.team == team]


@dataclass(frozen=True)
class Comparison:
    """One of your numbers beside the average of everyone in the game."""

    name: str
    yours: int
    average: float


def whole_number(value):
    """An int from a reply field, or ``None`` when it is missing or not a number."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _measures(player, team_kills):
    """A player's value for each part of the score; ``None`` when the data lacks it."""
    k, d, a = player.kills, player.deaths, player.assists
    kills = team_kills.get(player.team)
    return {
        "kda": None if None in (k, d, a) else kda_ratio(k, d, a),
        "takedowns": None if None in (k, a) else (k + a) / kills if kills else 0.0,
        "damage": player.damage,
        "wealth": player.wealth,
    }


def score_players(players):
    """Return the players with a ``score`` and a ``place``.

    A measure nobody has, or where everyone has zero, is left out for everyone. A player
    missing a measure the others have gets no score, because it would not be comparable.
    Equal scores share a place, and the next place is skipped (1, 1, 3).
    """
    team_kills = {}
    for player in players:
        team_kills[player.team] = team_kills.get(player.team, 0) + (player.kills or 0)
    rows = [_measures(player, team_kills) for player in players]
    averages = {}
    for name in SCORE_WEIGHTS:
        values = [row[name] for row in rows if row[name] is not None]
        average = sum(values) / len(values) if values else 0
        if average > 0:
            averages[name] = average
    total = sum(SCORE_WEIGHTS[name] for name in averages)

    def score(row):
        if not averages or any(row[name] is None for name in averages):
            return None
        parts = (
            SCORE_WEIGHTS[name] * min(max(row[name] / average / 2, 0), 1)
            for name, average in averages.items()
        )
        return round(10 * sum(parts) / total, 4)

    scores = [score(row) for row in rows]
    known = [s for s in scores if s is not None]
    return [
        replace(p, score=s, place=None if s is None else 1 + sum(other > s for other in known))
        for p, s in zip(players, scores, strict=True)
    ]


def make_lobby(players, teams, wealth_name, lead=(), lead_missing="", notes=()):
    """Return the ``Lobby`` with scores and places. ``teams`` is ``{number: (name, won)}``."""
    players = score_players(players)
    yours = next((p.team for p in players if p.is_you), None)
    numbers = sorted({p.team for p in players}, key=lambda team: (team != yours, team))
    teams = {n: teams.get(n, (f"Team {n}", None)) for n in numbers}
    order = {number: index for index, number in enumerate(numbers)}
    players.sort(key=lambda p: (order[p.team], p.score is None, -(p.score or 0)))
    if yours is None:
        notes = (*notes, "You are not marked in this game's data.")
    return Lobby(tuple(players), teams, wealth_name, tuple(lead), lead_missing, tuple(notes))


def team_lead(series, team):
    """How far ahead ``team`` is over time, as ``[(seconds, lead), ...]``.

    ``series`` holds ``(team, [(seconds, wealth), ...])`` per player. Between two readings a
    player keeps their last value. Returns an empty list when there is not one reading.
    """
    times = sorted({seconds for _, readings in series for seconds, _ in readings})
    if not times:
        return []
    lead = {seconds: 0 for seconds in times}
    for player_team, readings in series:
        sign = 1 if player_team == team else -1
        left, value = sorted(readings), 0
        for seconds in times:
            while left and left[0][0] <= seconds:
                value = left.pop(0)[1]
            lead[seconds] += sign * value
    points = list(lead.items())
    return points if points[0][0] == 0 else [(0, 0), *points]


def compare_with_lobby(lobby):
    """Your numbers beside the average of everyone in the game, you included.

    A number you do not have, or where everyone has zero, is left out.
    """
    you = lobby.you
    if you is None:
        return []
    found = []
    fields = ("kills", "deaths", "assists", "damage", "wealth")
    names = ("Kills", "Deaths", "Assists", "Damage", lobby.wealth_name)
    for field, name in zip(fields, names, strict=True):
        yours = getattr(you, field)
        values = [getattr(p, field) for p in lobby.players if getattr(p, field) is not None]
        average = sum(values) / len(values) if values else 0
        if yours is not None and average > 0:
            found.append(Comparison(name, yours, average))
    return found


def describe_error(error, service):
    """Return ``(message, next_step)`` when a game's details cannot be shown."""
    again = "Close this window and click the game again later."
    if isinstance(error, ServiceUnavailable):
        return (
            f"{service} can't be reached right now.",
            f"Check your internet connection. {again}",
        )
    if isinstance(error, ServiceDelayed):
        return (f"{service} is busy right now.", again)
    if isinstance(error, ServiceError) and error.status == 404:
        return (f"{service} has no details for this game.", "Very new or old games may be missing.")
    if isinstance(error, ServiceError):
        return (f"{service} answered with an error (HTTP {error.status}).", again)
    if isinstance(error, (ApiError, MissingApiKey)):
        return (error.message, again)
    return ("Something went wrong loading this game.", again)
