"""DeadlockTab: what is particular to Deadlock's page (items, souls and its messages).

The stats come from ``games.deadlock``; finding players, layout and drawing are shared in
``base``, ``widgets`` and ``charts``.
"""

import logging

from sabre_tracker import http
from sabre_tracker.cache import MatchCache
from sabre_tracker.games import deadlock
from sabre_tracker.games.lobby import describe_error
from sabre_tracker.http import ApiError, ServiceUnavailable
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

HERO_SIZE = (76, 76)
ITEM_SIZE = (26, 26)
TOP_ITEMS = 10


def _offline_get_json(url, **kwargs):
    """Used while showing saved games: answer only from the disk cache, never the network."""
    raise ServiceUnavailable()


def _fetch_assets(fetch, what):
    """Fetch hero or item assets; on failure log it and fall back to IDs."""
    try:
        return fetch()
    except ApiError as e:
        log.warning("%s unavailable, showing IDs: %s", what, e.message)
        return {}


class DeadlockTab(SteamTab):
    """The Deadlock page."""

    palette = theme.DEADLOCK
    game = deadlock
    service = "Deadlock"
    title = "Deadlock"
    tagline = "Heroes, souls and items"
    game_limits = (deadlock.MIN_GAMES, deadlock.MAX_GAMES)
    start_heading = "Who are we looking up?"
    start_text = (
        "Type a Steam name, friend code or Steam ID above, then press Search\n"
        "to see recent Deadlock games and how the K/D/A is trending."
    )
    down_text = "The Deadlock service is down. Showing your saved games from"
    chart_titles = (("kda", "K/D/A"), ("souls", "Souls"), ("items", "Items"), ("heroes", "Heroes"))
    expected_errors = (*SteamTab.expected_errors, deadlock.NoGamesFound)

    def load_games(self, player, count):
        """Worker thread: games, hero and item names, items bought and pictures."""
        cache = MatchCache("deadlock")
        result = deadlock.load_games(player.account_id, count, cache)
        heroes = _fetch_assets(deadlock.fetch_heroes, "Hero names")
        items = _fetch_assets(deadlock.fetch_items, "Item names")
        # Saved games are shown when the service is down: read items from disk only.
        get_json = _offline_get_json if result.stale else http.get_json
        by_match = deadlock.load_items(result.history, player.account_id, cache, get_json=get_json)
        frame = deadlock.to_frame(result.history, heroes, by_match)
        jobs = {
            ("hero", int(h)): (deadlock.hero_for(int(h), heroes).icon_url, HERO_SIZE)
            for h in frame["hero_id"].unique()
        }
        for bought in frame["items"]:
            for item_id in deadlock.shop_item_ids(bought, items):
                jobs["item", item_id] = (deadlock.item_for(item_id, items).icon_url, ITEM_SIZE)
        pictures = download_pictures(jobs)
        return SteamGames(player, frame, result.stale, result.saved_at, pictures, items)

    def tiles(self, frame):
        """Win rate, KDA, souls and the most played hero."""
        stats = deadlock.summary(frame)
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
                "detail": f"{stats['wins']}W  {stats['losses']}L",
                "bar": (stats["wins"], stats["losses"]),
            },
            {
                "title": "Average KDA",
                "value": stats["avg_kda"],
                "fmt": "{:.2f}".format,
                "detail": "(K + A) / D per game",
            },
            {
                "title": "Average souls",
                "value": stats["avg_souls"],
                "fmt": compact,
                "detail": "souls per game",
            },
            {
                "title": "Most played hero",
                "value": stats["top_hero"] or "—",
                "detail": hero_detail,
            },
        ]

    def build_card(self, parent, row):
        """One game, with the shop items bought or a note when there is no item data."""
        items, icons, note = self._loaded.items, [], None
        if not bool(row["items_loaded"]):
            note = "No item data"
        else:
            for item_id in deadlock.shop_item_ids(row["items"], items):
                photo = self.picture("item", item_id, ITEM_SIZE)
                icons.append((photo, deadlock.item_for(item_id, items).name))
            note = None if icons else "No items bought"
        won = bool(row["won"])
        k, d, a = int(row["kills"]), int(row["deaths"]), int(row["assists"])
        hero = str(row["hero"])
        details = details_line(str(row["mode"]), when_line(row["duration_s"], row["start_time"]))
        return MatchCard(
            parent,
            self.palette,
            won,
            "Win" if won else "Loss",
            hero,
            self.picture("hero", int(row["hero_id"]), HERO_SIZE),
            [details],
            [
                (f"{k} / {d} / {a}", f"{kda_ratio(k, d, a):.2f} KDA", 112),
                (compact(row["net_worth"]), "souls", 72),
            ],
            icons,
            note,
            command=lambda: self.open_game(int(row["match_id"]), hero, details, won),
        )

    def lobby_loader(self, match_id):
        """Everyone in one game, from the match saved when the games were loaded."""
        account_id = self._loaded.player.account_id

        def load():
            heroes = _fetch_assets(deadlock.fetch_heroes, "Hero names")
            return deadlock.fetch_lobby(match_id, account_id, heroes)

        return load

    def describe_lobby_error(self, error):
        """The message on a game screen that could not be loaded."""
        return describe_error(error, "The Deadlock service")

    def chart_drawers(self, frame):
        """K/D/A, souls, most-bought items and heroes."""
        rows = frame.iloc[::-1].reset_index(drop=True)  # oldest -> newest
        results = [bool(w) for w in rows["won"]]
        columns = (rows[c].tolist() for c in ("kills", "deaths", "assists"))
        games = list(zip(*columns, strict=True))
        souls = rows["net_worth"].tolist()

        def describe(index):
            k, d, a = games[index]
            result = charts.RESULT_NAMES[results[index]]
            return f"Game {index + 1} · {result} · {rows['hero'][index]}\nK/D/A: {k} / {d} / {a}"

        return {
            "kda": lambda page: charts.kda_chart(page, self.palette, games, results, describe),
            "souls": lambda page: self.draw_trend(
                page, "Souls per game", "Souls", souls, results, compact
            ),
            "items": lambda page: self._draw_items(page, frame),
            "heroes": lambda page: draw_heroes_chart(
                page, self.palette, deadlock.hero_stats(frame)
            ),
        }

    def _draw_items(self, page, frame):
        """The most-bought shop items, saying how many games had item data."""
        counted = deadlock.item_counts(frame, self._loaded.items, top=TOP_ITEMS)
        coverage = f"items from {counted['loaded']} of {counted['total']} games"
        if not counted["counts"]:
            self.show_chart_text(page, f"No item data for these games ({coverage})")
            return
        names = [name for _, name, _ in counted["counts"]]
        values = [number for _, _, number in counted["counts"]]
        caption = f"Games bought in · {coverage}"
        charts.bar_chart(page, self.palette, "Most-bought items", names, values, caption)
