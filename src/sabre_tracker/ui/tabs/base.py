"""GameTab and SteamTab: everything the game tabs do the same way.

``GameTab`` has the header, the results page (banner, tiles, match cards, charts) and the
page that covers it for the start text, loading, errors and the player list. ``SteamTab``
adds finding a player by Steam name or ID, the remembered player and the mode filter.

Network work runs on a daemon thread and comes back to the Tk main thread with ``after``.
Only one search runs at a time. Errors are shown on the tab itself, never in a pop-up.
"""

import logging
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from sabre_tracker.http import ApiError
from sabre_tracker.libraries import LibraryError
from sabre_tracker.players import (
    NoPlayersFound,
    box_text,
    describe_search_error,
    load_then_remember,
    player_to_load,
    search_name,
)
from sabre_tracker.settings import SavedPlayer, SteamIdError, load_player
from sabre_tracker.ui import charts, theme
from sabre_tracker.ui.backdrop import Backdrop
from sabre_tracker.ui.format import current_streak, format_duration, streak_text, time_ago
from sabre_tracker.ui.game_window import GameWindow
from sabre_tracker.ui.widgets import (
    AVATAR_SIZE,
    ROW_AVATAR_SIZE,
    MessageView,
    PlayerBanner,
    PlayerPicker,
    ScrollList,
    SearchHeader,
    StatTile,
    call_on_main,
    clear,
)

log = logging.getLogger(__name__)

PICTURE_WORKERS = 8
DEFAULT_GAMES = 10
TOP_HEROES = 10
MODES_PER_ROW = 5
CARDS_MIN_WIDTH = 596
CHART_MIN_WIDTH = 440


def download_pictures(jobs):
    """Download ``{key: (url, size)}`` in parallel as ``{key: (url, PIL image or None)}``."""
    if not jobs:
        return {}
    with ThreadPoolExecutor(max_workers=PICTURE_WORKERS) as pool:
        images = pool.map(lambda job: theme.load_image(*job), jobs.values())
        return {
            key: (url, image) for (key, (url, _)), image in zip(jobs.items(), images, strict=True)
        }


def details_line(*parts):
    """Join the parts that are not empty with a dot between them."""
    return " · ".join(part for part in parts if part)


def when_line(duration, started):
    """How long a game took and how long ago it was; missing parts are left out."""
    length = format_duration(duration) if duration is not None else ""
    return details_line(length, time_ago(started))


def draw_heroes_chart(page, palette, stats):
    """Games played per hero as bars labelled with the win rate, from a ``hero_stats`` table."""
    top = stats.head(TOP_HEROES)
    games = top["games"].tolist()
    rates = top["win_rate"].tolist()
    labels = [f"{g} · {rate:.0%} WR" for g, rate in zip(games, rates, strict=True)]
    names = top["hero"].tolist()
    caption, style = "Games played · win rate", charts.BarStyle(labels=labels)
    charts.bar_chart(page, palette, "Heroes played", names, games, caption, style)


def error_text(error, describe):
    """``describe(error)``, except that a part of the app that did not load says so itself."""
    if isinstance(error, LibraryError):
        return error.message, error.next_step
    return describe(error)


class GameTab(tk.Frame):
    """One game's page. Subclasses fill in the class values and the methods below."""

    palette = theme.LEAGUE
    title = ""
    tagline = ""
    fields = ()  # search boxes as (key, caption, hint, width)
    game_limits = (1, 20)
    start_heading = ""
    start_text = ""
    chart_titles = ()  # (key, title) per chart page
    character_size = (38, 38)  # hero or champion pictures on the game screen
    # Others are logged with their traceback; a LibraryError was logged where it happened.
    expected_errors = (ApiError, ValueError, LibraryError)

    def __init__(self, parent):
        super().__init__(parent, bg=self.palette.page)
        self._busy = False
        self._loaded = None
        self._cover = None
        self._message = (self.start_heading, self.start_text, "search")
        self._game_windows = {}  # match ID -> its open game screen
        self.header = SearchHeader(
            self,
            self.title,
            self.tagline,
            self.fields,
            (*self.game_limits, DEFAULT_GAMES),
            self.search,
            self.palette,
        )
        self.header.pack(fill="x")
        self._hint = tk.Label(
            self,
            bg=self.palette.raised,
            fg=theme.WARN,
            font=(theme.FONT, 10, "bold"),
            pady=7,
        )
        self._body = tk.Frame(self, bg=self.palette.page, padx=20, pady=12)
        self._body.pack(fill="both", expand=True)
        self._backdrop = Backdrop(self._body, self.palette)
        self._build_results()
        self._show_message(*self._message)

    # -------------------------------
    # What each game fills in
    # -------------------------------
    def search(self):
        """Read the boxes and start a search (nothing happens while one is running)."""
        raise NotImplementedError

    def describe_error(self, error):
        """Return ``(message, next_step)`` for a search that failed."""
        raise NotImplementedError

    def tiles(self, frame):
        """Return the ``StatTile`` arguments of each tile, left to right."""
        raise NotImplementedError

    def build_card(self, parent, row):
        """Return the ``MatchCard`` of one game."""
        raise NotImplementedError

    def chart_drawers(self, frame):
        """Return ``{chart key: function(page)}`` for the shown games."""
        raise NotImplementedError

    def lobby_loader(self, match_id):
        """Return a function that loads the ``Lobby`` of one shown game on a worker thread."""
        raise NotImplementedError

    def describe_lobby_error(self, error):
        """Return ``(message, next_step)`` for a game screen that could not be loaded."""
        raise NotImplementedError

    def open_game(self, match_id, heading, details, won):
        """Open the screen of one game, or bring it to the front when it is already open."""
        window = self._game_windows.get(match_id)
        if window is not None and window.winfo_exists():
            window.bring_to_front()
            return
        load = self.lobby_loader(match_id)

        def work():
            lobby = load()
            jobs = {p.icon_url: (p.icon_url, self.character_size) for p in lobby.players}
            return lobby, download_pictures(jobs)

        self._game_windows[match_id] = GameWindow(
            self,
            self.palette,
            (heading, details, won),
            self.character_size,
            work,
            lambda error: error_text(error, self.describe_lobby_error),
        )

    # -------------------------------
    # Layout
    # -------------------------------
    def _build_results(self):
        p = self.palette
        self._results = tk.Frame(self._body, bg=p.page)
        self._notice = tk.Label(
            self._results, bg=p.page, fg=theme.WARN, font=(theme.FONT, 10), anchor="w"
        )
        self._banner = PlayerBanner(self._results, p)
        self._banner.pack(fill="x")
        self._tiles = tk.Frame(self._results, bg=p.page)
        self._tiles.pack(fill="x", pady=10)

        content = tk.Frame(self._results, bg=p.page)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=3, minsize=CARDS_MIN_WIDTH)
        content.columnconfigure(1, weight=2, minsize=CHART_MIN_WIDTH)
        content.rowconfigure(0, weight=1)
        for frame in (self._results, content):
            self._backdrop.fill(frame)
        left = tk.Frame(content, bg=p.page)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self._filter = tk.Frame(left, bg=p.page)
        self._cards = ScrollList(left, p)
        self._cards.pack(fill="both", expand=True)

        self._charts = charts.ChartPanel(content, p, self.chart_titles)
        self._charts.grid(row=0, column=1, sticky="nsew")

    # -------------------------------
    # Running a search
    # -------------------------------
    def read_count(self, validate):
        """Return the Games box as a number. Raises ``ValueError`` with a message to show."""
        try:
            return validate(int(self.header.count_box.get().strip()))
        except ValueError:
            low, high = self.game_limits
            raise ValueError(f"Games must be a number from {low} to {high}.") from None

    def show_hint(self, text):
        """Show a problem with what was typed, under the header. Empty text removes it."""
        self._hint.config(text=text)
        if text:
            self._hint.pack(fill="x", after=self.header)
        else:
            self._hint.pack_forget()

    def run_search(self, heading, text, work, done, describe):
        """Run ``work`` on a worker thread, then ``done(result)`` here, or show the error."""
        self._busy = True
        self.header.set_busy(True)
        self.show_hint("")
        self._show_cover(MessageView(self._body, self.palette, heading, text, "loading"))

        def worker():
            try:
                result = work()
            except Exception as e:
                if not isinstance(e, self.expected_errors):
                    log.exception("%s search failed", self.title)
                self._to_main(self._failed, *error_text(e, describe))
            else:
                self._to_main(self._finished, done, result)

        threading.Thread(target=worker, daemon=True).start()

    def _to_main(self, function, *args):
        """Call a function on the Tk main thread. Does nothing once the window is closed."""
        call_on_main(self, function, *args)

    def _set_idle(self):
        self._busy = False
        self.header.set_busy(False)

    def _finished(self, done, result):
        self._set_idle()
        done(result)

    def _failed(self, message, next_step):
        """Forget the player shown before, so nothing old looks like the new search."""
        self._set_idle()
        self._loaded = None
        self._show_message(message, next_step, "warning")

    # -------------------------------
    # Pages
    # -------------------------------
    def _show_cover(self, view):
        """Show ``view`` in place of the results, which stay as they are underneath."""
        if self._cover:
            self._cover.destroy()
        self._results.pack_forget()
        self._cover = view
        view.pack(fill="both", expand=True)

    def _show_message(self, heading, text, kind):
        self._message = (heading, text, kind)
        self._show_cover(MessageView(self._body, self.palette, heading, text, kind))

    def _uncover(self):
        """Go back to the results, or to the last message when there are none."""
        if self._loaded is None:
            self._show_message(*self._message)
            return
        if self._cover:
            self._cover.destroy()
            self._cover = None
        self._results.pack(fill="both", expand=True)

    def show_notice(self, text):
        """Show a line above the banner about these results. Empty text removes it."""
        self._notice.config(text=text)
        if text:
            self._notice.pack(fill="x", pady=(0, 8), before=self._banner)
        else:
            self._notice.pack_forget()

    def show_games(self, frame, results, name, detail, avatar=None, animate=True):
        """Draw the banner, tiles, cards and charts for a table of games, newest first."""
        won, length = current_streak(results)
        self._banner.show(name, detail, streak_text(won, length), won, avatar)
        clear(self._tiles)
        self._backdrop.fill(self._tiles)
        for column, tile in enumerate(self.tiles(frame)):
            widget = StatTile(self._tiles, self.palette, animate=animate, **tile)
            widget.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 10, 0))
            self._tiles.columnconfigure(column, weight=1, uniform="tiles")
        clear(self._cards.inner)
        for _, row in frame.iterrows():
            self.build_card(self._cards.inner, row).pack(fill="x")
        self._cards.to_top()
        self._charts.reset(self.chart_drawers(frame) if len(frame) else {})
        self._uncover()

    def show_no_cards(self, text):
        """Show text where the match cards would be."""
        tk.Label(
            self._cards.inner,
            text=text,
            bg=self.palette.page,
            fg=self.palette.ink_2,
            font=(theme.FONT, 11),
        ).pack(pady=40)

    # -------------------------------
    # Charts
    # -------------------------------
    def show_chart_text(self, page, text):
        """Show text in place of a chart."""
        self._charts.show_text(page, text)

    def draw_trend(self, page, title, name, values, results, fmt):
        """Draw one measure per game, or say that these games do not have it."""
        if not charts.trend_chart(page, self.palette, title, name, values, results, fmt):
            self.show_chart_text(page, "No data for these games")


@dataclass
class SteamGames:
    """Everything one Steam search loaded, handed from the worker to the main thread."""

    player: SavedPlayer
    frame: object
    stale: bool
    saved_at: float | None
    pictures: dict  # {("hero" or "item", id): (url, PIL image or None)}
    items: dict = field(default_factory=dict)
    avatar: object = None
    warning: str | None = None


class SteamTab(GameTab):
    """A game whose players are found by Steam name, friend code or 17-digit Steam ID."""

    game = None  # the game's data module
    service = ""  # what the player search is called in messages
    down_text = ""  # the notice when saved games are shown, up to their age
    expected_errors = (*GameTab.expected_errors, NoPlayersFound)
    fields = (("player", "Steam name or ID", "Steam name, friend code or Steam ID", 320),)

    def __init__(self, parent):
        self._modes = {}
        self._picker = None
        super().__init__(parent)
        self._entry = self.header.entries["player"]
        self._filled = load_player()  # the player whose name the app put in the box
        if self._filled:
            self._entry.set_value(box_text(self._filled))

    def load_games(self, player, count):
        """Worker thread: load a player's games as ``SteamGames``."""
        raise NotImplementedError

    def describe_error(self, error):
        """The game's own message for a failed load."""
        return self.game.describe_error(error)

    # -------------------------------
    # Finding the player
    # -------------------------------
    def search(self):
        """Load a known player or ID at once, or look the typed name up first."""
        if self._busy:
            return
        text = self._entry.value()
        filled = None if self._entry.edited else self._filled
        try:
            player = player_to_load(text, filled, load_player())
            name = search_name(text) if player is None else ""
            count = self.read_count(self.game.validate_count)
        except (ValueError, SteamIdError) as e:
            self.show_hint(str(e))
            return
        self._picker = None
        if player is not None:
            self._load(player, count)
            return
        self.run_search(
            f"Searching for “{name}”",
            f"Asking {self.service} who plays under that name.",
            lambda: self.game.search_players(name),
            lambda players: self._show_picker(players, name, count),
            lambda error: describe_search_error(error, self.service),
        )

    def _show_picker(self, players, name, count):
        def choose(match):
            self._picker = None
            player = SavedPlayer(match.account_id, match.name, match.avatar_url)
            self._filled = player
            self._entry.set_value(box_text(player))
            self._load(player, count)

        picker = PlayerPicker(self._body, self.palette, players, name, choose, self._close_picker)
        self._picker = picker
        self._show_cover(picker)

        def fetch(index):
            url = players[index].avatar_url
            if self._picker is picker:  # skip the rest once the list is closed
                image = theme.load_image(url, ROW_AVATAR_SIZE)
                if image is not None:
                    self._to_main(self._set_row_picture, picker, index, url, image)

        def fetch_all():
            with ThreadPoolExecutor(max_workers=PICTURE_WORKERS) as pool:
                list(pool.map(fetch, range(len(players))))

        threading.Thread(target=fetch_all, daemon=True).start()

    def _set_row_picture(self, picker, index, url, image):
        if self._picker is picker:
            photo = theme.photo_image(url, image, ROW_AVATAR_SIZE, self.palette)
            picker.set_picture(index, photo)

    def _close_picker(self):
        """Cancel: leave the results as they were."""
        self._picker = None
        self._uncover()
        self._entry.focus_set()

    # -------------------------------
    # Loading and showing games
    # -------------------------------
    def _load(self, player, count):
        def work():
            loaded, warning = load_then_remember(player, lambda: self.load_games(player, count))
            loaded.warning = warning
            loaded.avatar = theme.load_image(player.avatar_url, AVATAR_SIZE)
            return loaded

        self.run_search(
            f"Loading {count} game{'' if count == 1 else 's'}",
            f"for {player.name or f'Steam account {player.account_id}'}",
            work,
            self._show_loaded,
            self.describe_error,
        )

    def _show_loaded(self, loaded):
        self._loaded = loaded
        notices = [loaded.warning] if loaded.warning else []
        if loaded.stale:
            age = time_ago(loaded.saved_at) or "earlier"
            notices.append(f"{self.down_text} {age}; they may be out of date.")
        self.show_notice("\n".join(notices))
        self._build_mode_filter(self.game.modes(loaded.frame))
        self._render(animate=True)

    def _build_mode_filter(self, names):
        """One checkbox per mode found, all ticked after a search."""
        p = self.palette
        clear(self._filter)
        self._backdrop.fill(self._filter)
        self._modes = {name: tk.BooleanVar(self, value=True) for name in names}
        self._filter.pack_forget()
        if not names:
            return
        self._filter.pack(fill="x", padx=(8, 0), before=self._cards)
        tk.Label(self._filter, text="Modes", bg=p.page, fg=p.ink_2, font=(theme.FONT, 9)).grid(
            row=0, column=0, padx=(0, 6)
        )
        for index, (name, ticked) in enumerate(self._modes.items()):
            tk.Checkbutton(
                self._filter,
                text=name,
                variable=ticked,
                command=self._render,
                bg=p.page,
                fg=theme.INK,
                selectcolor=p.raised,
                activebackground=p.raised,
                activeforeground=theme.INK,
                font=(theme.FONT, 9),
                highlightthickness=1,
                highlightbackground=p.page,
                highlightcolor=p.accent,
                bd=0,
            ).grid(row=index // MODES_PER_ROW, column=1 + index % MODES_PER_ROW, sticky="w", padx=2)

    def _render(self, animate=False):
        """Draw the games in the ticked modes, from what is already loaded."""
        loaded = self._loaded
        ticked = [name for name, value in self._modes.items() if value.get()]
        frame = self.game.filter_modes(loaded.frame, ticked)
        player, total = loaded.player, len(loaded.frame)
        shown = f"Last {total} games" if total == len(frame) else f"{len(frame)} of {total} games"
        account = f"Steam account {player.account_id}"
        detail = details_line(
            shown + (" (saved)" if loaded.stale else ""), account if player.name else ""
        )
        avatar = theme.photo_image(
            player.avatar_url, loaded.avatar, AVATAR_SIZE, self.palette, "person"
        )
        results = frame["won"].tolist()
        self.show_games(frame, results, player.name or account, detail, avatar, animate)
        if frame.empty:
            self.show_no_cards("No games in the selected modes.\nTick a mode above.")

    def picture(self, kind, key, size, stand_in="icon"):
        """The Tk image of a loaded hero or item picture, or a placeholder."""
        url, image = self._loaded.pictures.get((kind, key), (None, None))
        return theme.photo_image(url, image, size, self.palette, stand_in)
