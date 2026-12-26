"""DotaTab: what is particular to Dota 2's page (farm numbers, games with no result).

The stats come from ``games.dota``; finding players, layout and drawing are shared in
``base``, ``widgets`` and ``charts``. There is no item data for Dota 2 (FR5.7).
"""

import logging
import math

from sabre_tracker.cache import MatchCache
from sabre_tracker.games import dota
from sabre_tracker.games.lobby import describe_error
from sabre_tracker.http import ApiError
from sabre_tracker.ui import charts, theme
from sabre_tracker.ui.format import compact, kda_ratio
from sabre_tracker.ui.tabs.base import (
    SteamGames,
    SteamTab,
    details_line,
    download_pictures,
    draw_heroes_chart,
    when_line,
)
from sabre_tracker.ui.widgets import MatchCard

log = logging.getLogger(__name__)

HERO_SIZE = (100, 56)  # OpenDota hero images are wide (256 x 144)


def _value(value):
    """An int for a shown number, or ``None`` when the game's reply did not have it."""
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else int(number)


def _text(value):
    """A number as text, or a dash when it is missing."""
    number = _value(value)
    return "—" if number is None else f"{number:,}"


def _result(won):
    """``True``, ``False`` or ``None`` (no result) from a ``won`` cell."""
    if won is None or (isinstance(won, float) and math.isnan(won)):
        return None
    return bool(won)


def _fetch_heroes():
    """Fetch the hero list; on failure log it and fall back to ``Hero <id>``."""
    try:
        return dota.fetch_heroes()
    except ApiError as e:
        log.warning("Hero names unavailable, showing IDs: %s", e.message)
        return {}


class DotaTab(SteamTab):
    """The Dota 2 page."""

    palette = theme.DOTA
    character_size = (64, 36)
    game = dota
    service = "Dota 2 (OpenDota)"
    title = "Dota 2"
    tagline = "Heroes, gold and experience"
    game_limits = (dota.MIN_GAMES, dota.MAX_GAMES)
    start_heading = "Who are we looking up?"
    start_text = (
        "Type a Steam name, friend code or Steam ID above, then press Search\n"
        "to see recent Dota 2 games and how the K/D/A is trending."
    )
    down_text = "The Dota 2 service (OpenDota) is down. Showing your saved games from"
    chart_titles = (
        ("kda", "K/D/A"),
        ("gpm", "GPM"),
        ("xpm", "XPM"),
        ("last_hits", "Last hits"),
        ("heroes", "Heroes"),
    )
    expected_errors = (*SteamTab.expected_errors, dota.NoPublicMatches)

    def load_games(self, player, count):
        """Worker thread: games, hero names and hero pictures."""
        result = dota.load_games(player.account_id, count, MatchCache("dota"))
        heroes = _fetch_heroes()
        frame = dota.to_frame(result.history, heroes)
        jobs = {
            ("hero", int(h)): (dota.hero_for(int(h), heroes).icon_url, HERO_SIZE)
            for h in frame["hero_id"].unique()
        }
        return SteamGames(player, frame, result.stale, result.saved_at, download_pictures(jobs))

    def tiles(self, frame):
        """Win rate, KDA, farm and the most played hero."""
        stats = dota.summary(frame)
        undecided = stats["games"] - stats["wins"] - stats["losses"]
        record = f"{stats['wins']}W  {stats['losses']}L"
        if undecided:
            record += f"  ·  {undecided} no result"
        hero_detail = (
            f"{stats['top_hero_games']} games · {stats['top_hero_win_rate']:.0%} win rate"
            if stats["top_hero"]
            else "no games"
        )
        return [
            {
                "title": "Win rate",
                "value": stats["win_rate"],
                "fmt": "{:.0%}".format,
                "detail": record,
                "bar": (stats["wins"], stats["losses"]),
            },
            {
                "title": "Average KDA",
                "value": stats["avg_kda"],
                "fmt": "{:.2f}".format,
                "detail": "(K + A) / D per game",
            },
            {
                "title": "Average GPM",
                "value": stats["avg_gpm"],
                "fmt": "{:,.0f}".format,
                "detail": f"{stats['avg_xpm']:,.0f} XPM · {stats['avg_last_hits']:,.0f} last hits",
            },
            {
                "title": "Most played hero",
                "value": stats["top_hero"] or "—",
                "detail": hero_detail,
            },
        ]

    def build_card(self, parent, row):
        """One game; a game with no result gets a neutral edge."""
        won = _result(row["won"])
        k, d, a = (_value(row[c]) for c in ("kills", "deaths", "assists"))
        ratio = "—" if None in (k, d, a) else f"{kda_ratio(k, d, a):.2f}"
        hero, mode = str(row["hero"]), str(row["mode_name"])
        when = when_line(_value(row["duration_s"]), _value(row["start_time"]))
        details = details_line(mode, when)
        return MatchCard(
            parent,
            self.palette,
            won,
            charts.RESULT_NAMES[won],
            hero,
            self.picture("hero", int(row["hero_id"]), HERO_SIZE),
            [mode, when],
            [
                (" / ".join(_text(v) for v in (k, d, a)), f"{ratio} KDA", 104),
                (
                    f"{_text(row['gold_per_min'])} / {_text(row['xp_per_min'])}",
                    f"GPM / XPM · {_text(row['last_hits'])} LH",
                    122,
                ),
            ],
            command=lambda: self.open_game(int(row["match_id"]), hero, details, won),
        )

    def lobby_loader(self, match_id):
        """Everyone in one game. OpenDota is asked the first time a game is opened."""
        account_id = self._loaded.player.account_id
        return lambda: dota.fetch_lobby(match_id, account_id, _fetch_heroes())

    def describe_lobby_error(self, error):
        """The message on a game screen that could not be loaded."""
        return describe_error(error, "The Dota 2 service (OpenDota)")

    def chart_drawers(self, frame):
        """K/D/A, the three farm measures and heroes."""
        rows = frame.iloc[::-1].reset_index(drop=True)  # oldest -> newest
        results = [_result(w) for w in rows["won"]]
        columns = ([_value(v) for v in rows[c]] for c in ("kills", "deaths", "assists"))
        games = list(zip(*columns, strict=True))

        def describe(index):
            row, result = rows.iloc[index], charts.RESULT_NAMES[results[index]]
            return (
                f"Game {index + 1} · {result} · {row['hero']}\n"
                f"K/D/A: {' / '.join(_text(v) for v in games[index])}\n"
                f"GPM/XPM: {_text(row['gold_per_min'])} / {_text(row['xp_per_min'])}"
            )

        def trend(title, name, column):
            values = [_value(v) for v in rows[column]]
            return lambda page: self.draw_trend(page, title, name, values, results, compact)

        return {
            "kda": lambda page: charts.kda_chart(page, self.palette, games, results, describe),
            "gpm": trend("Gold per minute per game", "GPM", "gold_per_min"),
            "xpm": trend("Experience per minute per game", "XPM", "xp_per_min"),
            "last_hits": trend("Last hits per game", "Last hits", "last_hits"),
            "heroes": lambda page: draw_heroes_chart(page, self.palette, dota.hero_stats(frame)),
        }
