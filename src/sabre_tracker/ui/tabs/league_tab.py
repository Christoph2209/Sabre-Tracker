"""LeagueTab: Riot ID search and what is particular to League's page.

The stats come from ``games.league``; layout and drawing are shared in ``base``,
``widgets`` and ``charts``. When no Riot key is set, the tab says where the key goes
instead of searching.
"""

import logging
import math
from dataclasses import dataclass

from sabre_tracker.games import league
from sabre_tracker.games.lobby import describe_error
from sabre_tracker.http import ApiError
from sabre_tracker.settings import MissingApiKey
from sabre_tracker.ui import charts, theme
from sabre_tracker.ui.format import compact, kda_ratio
from sabre_tracker.ui.tabs.base import GameTab, details_line, download_pictures, when_line
from sabre_tracker.ui.widgets import MatchCard

log = logging.getLogger(__name__)

CHAMPION_SIZE = (76, 76)
ITEM_SIZE = (28, 28)


@dataclass
class _LeagueGames:
    """Everything one search loaded, handed from the worker thread to the main thread."""

    riot_id: str
    puuid: str
    frame: object
    items: dict
    pictures: dict  # {("champion" or "item", id): (url, PIL image or None)}


def _number(value):
    """Return ``value`` as an int, or ``None`` when it is empty (``None`` or NaN)."""
    if value is None:
        return None
    try:
        if isinstance(value, float) and math.isnan(value):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _shown(value):
    """Text for a number on a card: the number, or a dash when it is empty."""
    return "—" if value is None else str(value)


def _fetch_items():
    """Item names and icons; on failure log it and fall back to IDs."""
    try:
        return league.fetch_items()
    except ApiError as e:
        log.warning("Item names unavailable, showing IDs: %s", e.message)
        return {}


def _load(name, tag, count):
    """Worker thread: load games, item names and pictures."""
    puuid, frame = league.load_games(name, tag, count)
    items = _fetch_items()
    jobs = {}
    for champion_id in (_number(c) for c in frame["champion_id"]):
        if champion_id is not None:
            jobs["champion", champion_id] = (league.champion_icon_url(champion_id), CHAMPION_SIZE)
    for bought in frame["items"]:
        for item_id in bought:
            jobs["item", item_id] = (league.item_icon_url(item_id, items), ITEM_SIZE)
    return _LeagueGames(f"{name}#{tag}", puuid, frame, items, download_pictures(jobs))


def _fetch_champions():
    """Champion names; on failure log it and fall back to IDs."""
    try:
        return league.fetch_champions()
    except ApiError as e:
        log.warning("Champion names unavailable, showing IDs: %s", e.message)
        return {}


class LeagueTab(GameTab):
    """The League of Legends page."""

    palette = theme.LEAGUE
    title = "League of Legends"
    tagline = "Champions, damage and creep score"
    fields = (("name", "Riot ID", "Riot ID", 210), ("tag", "Tagline  #", "Tag", 100))
    game_limits = (league.MIN_GAMES, league.MAX_GAMES)
    start_heading = "Who are we looking up?"
    start_text = (
        "Enter a Riot ID and tagline above, then press Search\n"
        "to see recent games, trends and the items built most."
    )
    chart_titles = (("kd", "K/D"), ("damage", "Damage"), ("cs", "CS"), ("items", "Items"))
    expected_errors = (*GameTab.expected_errors, MissingApiKey, league.NoGamesFound)

    def search(self):
        """Check the boxes, then load the player's games on a worker thread."""
        if self._busy:
            return
        boxes = self.header.entries
        try:
            name, tag = league.parse_riot_id(boxes["name"].value(), boxes["tag"].value())
            count = self.read_count(league.validate_count)
        except ValueError as e:
            self.show_hint(str(e))
            return
        self.run_search(
            f"Loading {count} game{'' if count == 1 else 's'}",
            f"for {name}#{tag}. This can take a moment.",
            lambda: _load(name, tag, count),
            self._show_loaded,
            self.describe_error,
        )

    def describe_error(self, error):
        """League's message; without a Riot key, also where to get one."""
        message, next_step = league.describe_error(error)
        if isinstance(error, MissingApiKey):
            where = "Get a key at developer.riotgames.com (sign in, then copy the development key)."
            heading = "A Riot API key is needed for League of Legends"
            return heading, f"{message}\n\n{where}\n\n{next_step}"
        return message, next_step

    def _show_loaded(self, loaded):
        self._loaded = loaded
        frame = loaded.frame
        results = [bool(w) for w in frame["win"]]
        self.show_games(frame, results, loaded.riot_id, f"Last {len(frame)} games")

    def tiles(self, frame):
        """Win rate, KDA, creep score, damage and the most played champion."""
        stats = league.summary(frame)
        champion_detail = (
            f"{stats['top_champion_games']} games · {stats['top_champion_win_rate']:.0%} win rate"
            if stats["top_champion"]
            else "no games"
        )
        averages = (stats[f"avg_{name}"] for name in ("kills", "deaths", "assists"))
        return [
            {
                "title": "Win rate",
                "value": stats["win_rate"],
                "fmt": "{:.0%}".format,
                "detail": f"{stats['wins']}W  {stats['losses']}L",
                "bar": (stats["wins"], stats["losses"]),
            },
            {
                "title": "KDA",
                "value": stats["kda"],
                "fmt": "{:.2f}".format,
                "detail": " / ".join(f"{v:.1f}" for v in averages),
            },
            {
                "title": "CS per minute",
                "value": stats["cs_per_min"],
                "fmt": "{:.1f}".format,
                "detail": f"{stats['cs_per_game']:.0f} CS per game",
            },
            {
                "title": "Damage per game",
                "value": stats["damage_per_game"],
                "fmt": compact,
                "detail": f"{stats['damage_per_min']:,.0f} per minute",
            },
            {
                "title": "Most played",
                "value": stats["top_champion"] or "—",
                "detail": champion_detail,
            },
        ]

    def _picture(self, kind, key, size, stand_in="icon"):
        url, image = self._loaded.pictures.get((kind, key), (None, None))
        return theme.photo_image(url, image, size, self.palette, stand_in)

    def build_card(self, parent, row):
        """One game with its seven item slots; an empty slot is a quiet rounded shape."""
        won = bool(row["win"])
        items = self._loaded.items
        slots = [
            (self._picture("item", item_id, ITEM_SIZE), league.item_name(item_id, items))
            for item_id in list(row["items"])[: league.ITEM_SLOTS]
        ]
        empty = (self._picture("item", None, ITEM_SIZE, "slot"), None)
        slots += [empty] * (league.ITEM_SLOTS - len(slots))
        k, d, a = (_number(row[c]) for c in ("kills", "deaths", "assists"))
        ratio = "—" if None in (k, d, a) else f"{kda_ratio(k, d, a):.2f}"
        minions, duration = _number(row["minions"]), _number(row["game_duration"])
        minutes = max((duration or 0) / 60, 1)
        per_minute = "—" if minions is None else f"{minions / minutes:.1f}"
        mode = details_line(league.queue_name(row["queue_id"]), league.role_name(row["role"]))
        when, champion = when_line(duration, _number(row["game_end"])), str(row["champion"])
        details = details_line(mode, when)
        return MatchCard(
            parent,
            self.palette,
            won,
            "Win" if won else "Loss",
            champion,
            self._picture("champion", _number(row["champion_id"]), CHAMPION_SIZE),
            [mode, when],
            [
                (f"{_shown(k)} / {_shown(d)} / {_shown(a)}", f"{ratio} KDA", 112),
                (f"{_shown(minions)} CS", f"{per_minute} / min", 80),
            ],
            slots,
            command=lambda: self.open_game(str(row["match_id"]), champion, details, won),
        )

    def lobby_loader(self, match_id):
        """Everyone in one game, from the saved match. Riot is asked for the gold over time."""
        puuid = self._loaded.puuid
        return lambda: league.fetch_lobby(match_id, puuid, _fetch_champions())

    def describe_lobby_error(self, error):
        """The message on a game screen that could not be loaded."""
        if isinstance(error, league.RiotKeyRejected):
            return league.describe_error(error)
        return describe_error(error, "Riot's service")

    def chart_drawers(self, frame):
        """K/D ratio, damage, creep score and most bought items."""
        rows = frame.iloc[::-1].reset_index(drop=True)  # oldest -> newest
        results = [bool(w) for w in rows["win"]]
        numbers = {
            column: [_number(v) for v in rows[column]]
            for column in ("kills", "deaths", "total_damage_dealt", "minions")
        }
        ratios = [
            None if k is None or d is None else k / max(d, 1)
            for k, d in zip(numbers["kills"], numbers["deaths"], strict=True)
        ]

        def trend(title, name, values, fmt):
            return lambda page: self.draw_trend(page, title, name, values, results, fmt)

        damage, minions = numbers["total_damage_dealt"], numbers["minions"]
        return {
            "kd": trend("K/D ratio per game", "K/D", ratios, "{:.2f}".format),
            "damage": trend("Damage to champions", "Damage", damage, compact),
            "cs": trend("Creep score per game", "CS", minions, "{:.0f}".format),
            "items": lambda page: self._draw_items(page, frame),
        }

    def _draw_items(self, page, frame):
        """The most bought items (wards and trinkets not counted)."""
        counted = league.item_counts(frame, top=league.TOP_ITEMS)
        if not counted:
            self.show_chart_text(page, "No items found")
            return
        names = [league.item_name(item_id, self._loaded.items) for item_id, _ in counted]
        values = [number for _, number in counted]
        charts.bar_chart(
            page,
            self.palette,
            "Most bought items",
            names,
            values,
            "Times bought (wards and trinkets not counted)",
            charts.BarStyle(
                describe=lambda i: f"{names[i]}\nBought {values[i]} times in {len(frame)} games"
            ),
        )
