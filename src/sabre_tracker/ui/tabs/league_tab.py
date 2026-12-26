"""LeagueTab: Riot ID search, summary tiles, match cards with items, and four charts.

Network work runs on a daemon thread and results come back to the Tk main thread with
``after``. Errors are shown on this tab only, never in a pop-up. The stats come from
LeagueData; this module only draws. When no Riot key is set, the tab says where the key
goes instead of searching.
"""

import logging
import math
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator

from sabre_tracker.games import league
from sabre_tracker.http import ApiError
from sabre_tracker.settings import MissingApiKey
from sabre_tracker.ui import theme
from sabre_tracker.ui.format import compact, format_duration, kda_ratio, time_ago

log = logging.getLogger(__name__)

CHAMP_ICON_SIZE = (44, 44)
ITEM_ICON_SIZE = (26, 26)
ICON_WORKERS = 8
DEFAULT_GAMES = 10
EMPTY_TEXT = (
    "Enter a Riot ID and tagline above, then press Search\n"
    "to see recent games, trends and the items you build most."
)
NO_GAMES_TEXT = "No recent games to show."
CHART_PAGES = (
    ("kd", "K/D"),
    ("damage", "Damage"),
    ("cs", "CS"),
    ("items", "Items"),
)


@dataclass
class _Loaded:
    """Everything one search loaded, handed from the worker thread to the main thread."""

    riot_id: str
    frame: object
    items: dict
    champion_icons: dict
    item_icons: dict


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


class LeagueTab(tk.Frame):
    """The League of Legends tab, built inside its own notebook page."""

    def __init__(self, parent):
        super().__init__(parent, bg=theme.PAGE)
        self._busy = False
        self._photos = []  # keep Tk images alive while their cards are shown
        self._loaded = None
        self._render_token = 0
        self._build_search_bar()
        tk.Frame(self, bg=theme.BORDER, height=1).pack(fill="x")
        self._build_body()
        self._show_empty(EMPTY_TEXT)
        self._show_chart_message("Charts appear here after a search")

    # -------------------------------
    # Layout
    # -------------------------------
    def _build_search_bar(self):
        bar = tk.Frame(self, bg=theme.PAGE, padx=20, pady=14)
        bar.pack(fill="x")
        search = tk.Frame(bar, bg=theme.PAGE)
        search.pack(side="right")

        self.name_entry = theme.PlaceholderEntry(search, "Riot ID", width=18)
        self.name_entry.pack(side="left", ipady=6)
        tk.Label(search, text="#", bg=theme.PAGE, fg=theme.INK_2, font=(theme.FONT, 12)).pack(
            side="left", padx=4
        )
        self.tag_entry = theme.PlaceholderEntry(search, "Tag", width=7)
        self.tag_entry.pack(side="left", ipady=6)

        tk.Label(search, text="Games", bg=theme.PAGE, fg=theme.INK_2, font=(theme.FONT, 9)).pack(
            side="left", padx=(14, 6)
        )
        self.count_box = tk.Spinbox(
            search,
            from_=league.MIN_GAMES,
            to=league.MAX_GAMES,
            width=4,
            bg=theme.RAISED,
            fg=theme.INK,
            insertbackground=theme.INK,
            buttonbackground=theme.RAISED,
            relief="flat",
            font=(theme.FONT, 10),
            highlightthickness=1,
            highlightbackground=theme.BORDER,
            highlightcolor=theme.ACCENT,
            justify="center",
        )
        self.count_box.delete(0, "end")
        self.count_box.insert(0, str(DEFAULT_GAMES))
        self.count_box.pack(side="left", ipady=5)

        self.search_btn = tk.Button(
            search,
            text="Search",
            command=self.search,
            bg=theme.BUTTON,
            fg="#ffffff",
            activebackground=theme.BUTTON_HOVER,
            activeforeground="#ffffff",
            disabledforeground=theme.INK_2,
            relief="flat",
            bd=0,
            padx=18,
            pady=6,
            font=(theme.FONT, 10, "bold"),
            cursor="hand2",
        )
        self.search_btn.pack(side="left", padx=(12, 0))
        self.search_btn.bind("<Enter>", lambda e: self._hover_button(True))
        self.search_btn.bind("<Leave>", lambda e: self._hover_button(False))
        for widget in (self.name_entry, self.tag_entry, self.count_box):
            widget.bind("<Return>", self.search)

    def _build_body(self):
        main = tk.Frame(self, bg=theme.PAGE, padx=20, pady=16)
        main.pack(fill="both", expand=True)

        title_row = tk.Frame(main, bg=theme.PAGE)
        title_row.pack(fill="x")
        self.player_label = tk.Label(
            title_row,
            text="Search for a player",
            bg=theme.PAGE,
            fg=theme.INK,
            font=(theme.FONT, 14, "bold"),
        )
        self.player_label.pack(side="left")
        self.games_label = tk.Label(
            title_row, text="", bg=theme.PAGE, fg=theme.INK_2, font=(theme.FONT, 10)
        )
        self.games_label.pack(side="left", padx=10, pady=(4, 0))
        self.status_label = tk.Label(
            title_row, text="", bg=theme.PAGE, fg=theme.INK_2, font=(theme.FONT, 9)
        )
        self.status_label.pack(side="right")

        self.summary_frame = tk.Frame(main, bg=theme.PAGE)
        self.summary_frame.pack(fill="x", pady=(12, 16))

        content = tk.Frame(main, bg=theme.PAGE)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=5)
        content.columnconfigure(1, weight=3, minsize=440)
        content.rowconfigure(0, weight=1)
        self._build_match_list(content)
        self._build_chart_notebook(content)

    def _build_match_list(self, content):
        column = tk.Frame(content, bg=theme.PAGE)
        column.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        self.list_canvas = tk.Canvas(column, bg=theme.PAGE, highlightthickness=0)
        scrollbar = ttk.Scrollbar(column, orient="vertical", command=self.list_canvas.yview)
        self.results_frame = tk.Frame(self.list_canvas, bg=theme.PAGE)
        window = self.list_canvas.create_window((0, 0), window=self.results_frame, anchor="nw")
        self.results_frame.bind(
            "<Configure>",
            lambda e: self.list_canvas.configure(scrollregion=self.list_canvas.bbox("all")),
        )
        self.list_canvas.bind(
            "<Configure>", lambda e: self.list_canvas.itemconfigure(window, width=e.width)
        )
        self.list_canvas.configure(yscrollcommand=scrollbar.set)
        self.list_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=(8, 0))
        # Scroll the match list with the mouse wheel while the pointer is over it.
        column.bind("<Enter>", lambda e: self.list_canvas.bind_all("<MouseWheel>", self._on_wheel))
        column.bind("<Leave>", lambda e: self.list_canvas.unbind_all("<MouseWheel>"))

    def _build_chart_notebook(self, content):
        panel = tk.Frame(content, bg=theme.SURFACE)
        panel.grid(row=0, column=1, sticky="nsew")
        self.chart_book = ttk.Notebook(panel)
        self.chart_book.pack(fill="both", expand=True)
        self.chart_pages = {}
        for key, title in CHART_PAGES:
            page = tk.Frame(self.chart_book, bg=theme.SURFACE, padx=8, pady=8)
            self.chart_book.add(page, text=title)
            self.chart_pages[key] = page

    def _on_wheel(self, event):
        self.list_canvas.yview_scroll(int(-event.delta / 120), "units")

    def _hover_button(self, inside):
        if not self._busy:
            self.search_btn.config(bg=theme.BUTTON_HOVER if inside else theme.BUTTON)

    # -------------------------------
    # Search
    # -------------------------------
    def search(self, event=None):
        """Check the inputs, then load the player's games on a worker thread."""
        if self._busy:
            return
        try:
            name, tag = league.parse_riot_id(self.name_entry.value(), self.tag_entry.value())
        except ValueError as e:
            self._set_status(str(e), theme.WARN)
            return
        try:
            count = league.validate_count(int(self.count_box.get().strip()))
        except ValueError:
            self._set_status(
                f"Games must be a number from {league.MIN_GAMES} to {league.MAX_GAMES}.",
                theme.WARN,
            )
            return

        self._set_busy(True)
        self._set_status("", theme.INK_2)
        self._render_token += 1  # drop any chart drawing still waiting
        self._show_empty(f"Loading {count} games for {name}#{tag}…\nThis can take a moment.")
        self._show_chart_message("Loading…")
        threading.Thread(target=self._load, args=(name, tag, count), daemon=True).start()

    def _load(self, name, tag, count):
        """Worker thread: load games, item names and icons, then hand back to the main thread."""
        try:
            frame = league.load_player(name, tag, count)
            items = self._fetch_items()
            champion_icons, item_icons = self._download_icons(frame, items)
            loaded = _Loaded(f"{name}#{tag}", frame, items, champion_icons, item_icons)
        except (ApiError, MissingApiKey, league.NoGamesFound, ValueError) as e:
            error = e
            self.after(0, lambda: self._show_error(error))
            return
        except Exception as e:
            log.exception("League search failed")
            error = e
            self.after(0, lambda: self._show_error(error))
            return
        self.after(0, lambda: self._show_results(loaded))

    @staticmethod
    def _fetch_items():
        """Item names and icons; on failure log it and fall back to IDs."""
        try:
            return league.fetch_items()
        except ApiError as e:
            log.warning("Item names unavailable, showing IDs: %s", e.message)
            return {}

    @staticmethod
    def _download_icons(frame, items):
        """Return champion and item icons as ``{id: (url, PIL image or None)}``, in parallel."""
        champion_urls = {}
        for champion_id in frame["champion_id"]:
            number = _number(champion_id)
            if number is not None:
                champion_urls[number] = league.champion_icon_url(number)
        item_urls = {}
        for bought in frame["items"]:
            for item_id in bought:
                item_urls[item_id] = league.item_icon_url(item_id, items)

        jobs = [("champion", k, url, CHAMP_ICON_SIZE) for k, url in champion_urls.items()]
        jobs += [("item", k, url, ITEM_ICON_SIZE) for k, url in item_urls.items()]
        champion_icons, item_icons = {}, {}
        if not jobs:
            return champion_icons, item_icons
        with ThreadPoolExecutor(max_workers=ICON_WORKERS) as pool:
            images = pool.map(lambda job: theme.load_image(job[2], job[3]), jobs)
            for (kind, key, url, _), image in zip(jobs, images, strict=True):
                (champion_icons if kind == "champion" else item_icons)[key] = (url, image)
        return champion_icons, item_icons

    # -------------------------------
    # Views
    # -------------------------------
    def _set_busy(self, busy):
        self._busy = busy
        self.search_btn.config(
            state="disabled" if busy else "normal",
            text="Loading…" if busy else "Search",
            bg=theme.RAISED if busy else theme.BUTTON,
        )

    def _set_status(self, text, colour):
        self.status_label.config(text=text, fg=colour)

    def _clear_results(self):
        self._loaded = None
        self._render_token += 1  # drop any chart drawing still waiting
        self._set_busy(False)
        self._set_status("", theme.INK_2)
        self.games_label.config(text="")
        theme.clear(self.summary_frame)

    def _show_error(self, error):
        """Show what went wrong and what to do next, on this tab only."""
        message, next_step = league.describe_error(error)
        self._clear_results()
        if isinstance(error, MissingApiKey):
            self.player_label.config(text="No Riot API key")
            self._show_no_key(message, next_step)
            self._show_chart_message("Add a Riot API key to see charts")
            return
        if isinstance(error, league.NoGamesFound):
            self._show_empty(f"{NO_GAMES_TEXT}\n{next_step}")
        else:
            self._show_empty(f"{message}\n{next_step}")
        self._show_chart_message("No chart to show")

    def _show_no_key(self, message, next_step):
        """The "no Riot key" view: says where the key goes and that no restart is needed."""
        theme.clear(self.results_frame)
        self._photos = []
        box = tk.Frame(self.results_frame, bg=theme.SURFACE, padx=20, pady=16)
        box.pack(fill="x", pady=(20, 0))
        tk.Label(
            box,
            text="A Riot API key is needed for League of Legends",
            bg=theme.SURFACE,
            fg=theme.WARN,
            font=(theme.FONT, 11, "bold"),
            anchor="w",
        ).pack(fill="x")
        for text in (
            message,
            "Get a key at developer.riotgames.com (sign in, then copy the development key).",
            next_step,
        ):
            tk.Label(
                box,
                text=text,
                bg=theme.SURFACE,
                fg=theme.INK,
                font=(theme.FONT, 10),
                anchor="w",
                justify="left",
                wraplength=620,
            ).pack(fill="x", pady=(8, 0))

    def _show_empty(self, text):
        theme.clear(self.results_frame)
        self._photos = []
        tk.Label(
            self.results_frame,
            text=text,
            bg=theme.PAGE,
            fg=theme.INK_2,
            font=(theme.FONT, 10),
            justify="center",
        ).pack(pady=60)

    def _show_page_message(self, key, text):
        page = self.chart_pages[key]
        theme.clear(page)
        tk.Label(page, text=text, bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 10)).pack(
            expand=True
        )

    def _show_chart_message(self, text):
        for key, _ in CHART_PAGES:
            self._show_page_message(key, text)

    def _show_results(self, loaded):
        self._loaded = loaded
        self._set_busy(False)
        self._set_status("", theme.INK_2)
        frame = loaded.frame
        self.player_label.config(text=loaded.riot_id)
        self.games_label.config(text=f"Last {len(frame)} games")
        self._build_tiles(league.summary(frame))

        theme.clear(self.results_frame)
        self._photos = []
        for _, row in frame.iterrows():
            self._build_match_card(row)
        self.list_canvas.yview_moveto(0)

        self._show_chart_message("Drawing chart…")
        self._render_token += 1
        token = self._render_token
        # Draw after the cards appear; skip if another search finished in the meantime.
        self.after(50, lambda: token == self._render_token and self._draw_charts(frame))

    # -------------------------------
    # Tiles
    # -------------------------------
    def _tile(self, title, column):
        tile = tk.Frame(self.summary_frame, bg=theme.SURFACE, padx=16, pady=12)
        tile.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
        tk.Label(tile, text=title, bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 9)).pack(
            anchor="w"
        )
        return tile

    @staticmethod
    def _tile_value(tile, value, detail):
        tk.Label(
            tile, text=value, bg=theme.SURFACE, fg=theme.INK, font=(theme.FONT, 18, "bold")
        ).pack(anchor="w")
        tk.Label(tile, text=detail, bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 9)).pack(
            anchor="w"
        )

    def _build_tiles(self, stats):
        theme.clear(self.summary_frame)
        tile = self._tile("Win rate", 0)
        self._tile_value(tile, f"{stats['win_rate']:.0%}", f"{stats['wins']}W  {stats['losses']}L")
        self._build_win_loss_bar(tile, stats["wins"], stats["losses"])

        self._tile_value(
            self._tile("KDA", 1),
            f"{stats['kda']:.2f}",
            f"{stats['avg_kills']:.1f} / {stats['avg_deaths']:.1f} / {stats['avg_assists']:.1f}",
        )
        self._tile_value(
            self._tile("CS per minute", 2),
            f"{stats['cs_per_min']:.1f}",
            f"{stats['cs_per_game']:.0f} CS per game",
        )
        self._tile_value(
            self._tile("Damage per game", 3),
            compact(stats["damage_per_game"]),
            f"{stats['damage_per_min']:,.0f} per minute",
        )
        tile = self._tile("Most played", 4)
        if stats["top_champion"]:
            self._tile_value(
                tile,
                stats["top_champion"],
                f"{stats['top_champion_games']} games · "
                f"{stats['top_champion_win_rate']:.0%} win rate",
            )
        else:
            self._tile_value(tile, "—", "no games")
        for column in range(5):
            self.summary_frame.columnconfigure(column, weight=1, uniform="tiles")

    @staticmethod
    def _build_win_loss_bar(parent, wins, losses):
        """A bar split into wins and losses, labelled "W" and "L" so colour is not the only cue."""
        width, height = 200, 16
        bar = tk.Canvas(parent, width=width, height=height, bg=theme.SURFACE, highlightthickness=0)
        bar.pack(anchor="w", pady=(8, 0))
        total = wins + losses
        if not total:
            return
        split = round(width * wins / total)
        if wins:
            bar.create_rectangle(0, 0, split, height, fill=theme.GOOD, width=0)
            bar.create_text(
                6, height / 2, text="W", anchor="w", fill="#000000", font=(theme.FONT, 8, "bold")
            )
        if losses:
            bar.create_rectangle(split, 0, width, height, fill=theme.BAD, width=0)
            bar.create_text(
                width - 6,
                height / 2,
                text="L",
                anchor="e",
                fill="#000000",
                font=(theme.FONT, 8, "bold"),
            )

    # -------------------------------
    # Match cards
    # -------------------------------
    def _build_match_card(self, row):
        won = bool(row["win"])
        card = tk.Frame(self.results_frame, bg=theme.SURFACE)
        card.pack(fill="x", pady=(0, 8))
        tk.Frame(card, bg=theme.GOOD if won else theme.BAD, width=4).pack(side="left", fill="y")

        body = tk.Frame(card, bg=theme.SURFACE, padx=12, pady=10)
        body.pack(side="left", fill="both", expand=True)
        body.columnconfigure(1, weight=1)

        champion_id = _number(row["champion_id"])
        url, pil_image = self._loaded.champion_icons.get(champion_id, (None, None))
        photo = theme.photo_image(url, pil_image, CHAMP_ICON_SIZE)
        self._photos.append(photo)
        icon = tk.Label(body, image=photo, bg=theme.SURFACE)
        icon.grid(row=0, column=0, rowspan=3, padx=(0, 12))
        theme.ToolTip(icon, str(row["champion"]))

        # Line 1: champion and result
        name_row = tk.Frame(body, bg=theme.SURFACE)
        name_row.grid(row=0, column=1, sticky="w")
        tk.Label(
            name_row,
            text=str(row["champion"]),
            bg=theme.SURFACE,
            fg=theme.INK,
            font=(theme.FONT, 11, "bold"),
        ).pack(side="left")
        tk.Label(
            name_row,
            text="●",
            bg=theme.SURFACE,
            fg=theme.GOOD if won else theme.BAD,
            font=(theme.FONT, 8),
        ).pack(side="left", padx=(10, 3))
        tk.Label(
            name_row,
            text="Win" if won else "Loss",
            bg=theme.SURFACE,
            fg=theme.INK,
            font=(theme.FONT, 9, "bold"),
        ).pack(side="left")

        # Lines 2 and 3: queue and role, then length and when it was played
        mode = " · ".join(
            p for p in (league.queue_name(row["queue_id"]), league.role_name(row["role"])) if p
        )
        duration = _number(row["game_duration"])
        when = " · ".join(
            p
            for p in (
                format_duration(duration) if duration is not None else "",
                time_ago(_number(row["game_end"])),
            )
            if p
        )
        tk.Label(body, text=mode, bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 9)).grid(
            row=1, column=1, sticky="w"
        )
        tk.Label(body, text=when, bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 9)).grid(
            row=2, column=1, sticky="w"
        )

        # K/D/A
        k, d, a = (_number(row[c]) for c in ("kills", "deaths", "assists"))
        kda = tk.Frame(body, bg=theme.SURFACE)
        kda.grid(row=0, column=2, rowspan=3, padx=10)
        tk.Label(
            kda,
            text=f"{_shown(k)} / {_shown(d)} / {_shown(a)}",
            bg=theme.SURFACE,
            fg=theme.INK,
            font=(theme.FONT, 12, "bold"),
        ).pack()
        ratio = "—" if None in (k, d, a) else f"{kda_ratio(k, d, a):.2f}"
        tk.Label(
            kda, text=f"{ratio} KDA", bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 9)
        ).pack()

        # CS
        minions = _number(row["minions"])
        minutes = max((duration or 0) / 60, 1)
        cs = tk.Frame(body, bg=theme.SURFACE)
        cs.grid(row=0, column=3, rowspan=3, padx=10)
        tk.Label(
            cs,
            text=f"{_shown(minions)} CS",
            bg=theme.SURFACE,
            fg=theme.INK,
            font=(theme.FONT, 11, "bold"),
        ).pack()
        per_min = "—" if minions is None else f"{minions / minutes:.1f}"
        tk.Label(
            cs, text=f"{per_min} / min", bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 9)
        ).pack()

        self._build_item_slots(body, row["items"])

    def _build_item_slots(self, body, bought):
        """Seven item slots with name tooltips; empty slots are dark squares."""
        strip = tk.Frame(body, bg=theme.SURFACE)
        strip.grid(row=0, column=4, rowspan=3, padx=(10, 0))
        slots = list(bought)[: league.ITEM_SLOTS]
        slots += [None] * (league.ITEM_SLOTS - len(slots))
        for index, item_id in enumerate(slots):
            url, pil_image = self._loaded.item_icons.get(item_id, (None, None))
            photo = theme.photo_image(url, pil_image, ITEM_ICON_SIZE)
            self._photos.append(photo)
            label = tk.Label(strip, image=photo, bg=theme.SURFACE, bd=0)
            label.pack(side="left", padx=(0, 3) if index < league.ITEM_SLOTS - 1 else 0)
            if item_id is not None:
                theme.ToolTip(label, league.item_name(item_id, self._loaded.items))

    # -------------------------------
    # Charts
    # -------------------------------
    def _draw_charts(self, frame):
        """Draw all four chart pages for the shown games."""
        rows = frame.iloc[::-1].reset_index(drop=True)  # oldest -> newest
        kd = [
            None if k is None or d is None else k / max(d, 1)
            for k, d in zip(
                (_number(v) for v in rows["kills"]),
                (_number(v) for v in rows["deaths"]),
                strict=True,
            )
        ]
        damage = [_number(v) for v in rows["total_damage_dealt"]]
        minions = [_number(v) for v in rows["minions"]]
        wins = [bool(w) for w in rows["win"]]
        self._draw_trend_chart("kd", kd, wins, "K/D ratio per game", "K/D", lambda v: f"{v:.2f}")
        self._draw_trend_chart("damage", damage, wins, "Damage to champions", "Damage", compact)
        self._draw_trend_chart("cs", minions, wins, "Creep score per game", "CS", "{:.0f}".format)
        self._draw_items_chart(frame)

    @staticmethod
    def _new_figure():
        fig = Figure(figsize=(4.8, 4.4), dpi=100, facecolor=theme.SURFACE)
        return fig, fig.add_subplot(111)

    @staticmethod
    def _show_figure(page, fig):
        theme.clear(page)
        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=page)
        widget = canvas.get_tk_widget()
        widget.configure(bg=theme.SURFACE, highlightthickness=0)
        widget.pack(fill="both", expand=True)
        canvas.draw()
        return canvas

    @staticmethod
    def _annotation(ax):
        annot = ax.annotate(
            "",
            xy=(0, 0),
            xytext=(12, 12),
            textcoords="offset points",
            bbox={"boxstyle": "round,pad=0.5", "fc": theme.RAISED, "ec": theme.BORDER},
            color=theme.INK,
            fontsize=9,
            zorder=20,
        )
        annot.set_visible(False)
        return annot

    def _draw_trend_chart(self, key, values, wins, title, value_name, fmt):
        """One line per stat, oldest game on the left, with an average line.

        Each game's marker shows the result: a green circle for a win, a red triangle for
        a loss. Games without the value are left out. Hover shows the game's number.
        """
        points = [
            (game, value, won)
            for game, (value, won) in enumerate(zip(values, wins, strict=True), start=1)
            if value is not None
        ]
        if not points:
            self._show_page_message(key, "No data for these games")
            return
        games = [g for g, _, _ in points]
        numbers = [v for _, v, _ in points]
        average = sum(numbers) / len(numbers)

        fig, ax = self._new_figure()
        theme.style_axes(ax, title)
        ax.plot(games, numbers, color=theme.ACCENT, linewidth=2, zorder=3)
        win_points = [(g, v) for g, v, w in points if w]
        loss_points = [(g, v) for g, v, w in points if not w]
        if win_points:
            ax.scatter(
                *zip(*win_points, strict=True),
                s=70,
                marker="o",
                c=theme.GOOD,
                edgecolors=theme.SURFACE,
                linewidths=2,
                zorder=5,
            )
        if loss_points:
            ax.scatter(
                *zip(*loss_points, strict=True),
                s=80,
                marker="v",
                c=theme.BAD,
                edgecolors=theme.SURFACE,
                linewidths=2,
                zorder=5,
            )

        # Average reference line, named at its end.
        ax.axhline(average, color=theme.INK_2, linestyle=(0, (6, 4)), linewidth=1.5, zorder=2)
        ax.annotate(
            f"Avg {fmt(average)}",
            xy=(1, average),
            xycoords=("axes fraction", "data"),
            xytext=(0, 4),
            textcoords="offset points",
            ha="right",
            va="bottom",
            color=theme.INK_2,
            fontsize=8,
        )
        ax.set_ylim(bottom=0, top=max(numbers + [average]) * 1.15 or 1)
        ax.set_xlim(0.5, len(values) + 0.5)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
        ax.set_xlabel("Games, oldest → newest", color=theme.INK_2, fontsize=8, labelpad=6)
        legend = [
            Line2D([], [], marker="o", linestyle="", color=theme.GOOD, markersize=8, label="Win"),
            Line2D([], [], marker="v", linestyle="", color=theme.BAD, markersize=8, label="Loss"),
            Line2D([], [], color=theme.INK_2, linestyle="--", label="Average"),
        ]
        ax.legend(
            handles=legend,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.16),
            ncol=3,
            frameon=False,
            fontsize=8,
            labelcolor=theme.INK_2,
        )
        canvas = self._show_figure(self.chart_pages[key], fig)
        self._connect_point_hover(canvas.figure, ax, points, value_name, fmt)

    def _connect_point_hover(self, fig, ax, points, value_name, fmt):
        """Show the nearest game's result and value while hovering near a point."""
        highlight = ax.scatter(
            [], [], s=220, facecolors="none", edgecolors=theme.INK, linewidths=1.5, zorder=6
        )
        highlight.set_visible(False)
        annot = self._annotation(ax)
        last_game = max(g for g, _, _ in points)

        def on_hover(event):
            if event.inaxes != ax:
                if annot.get_visible():
                    annot.set_visible(False)
                    highlight.set_visible(False)
                    fig.canvas.draw_idle()
                return
            closest, closest_dist = None, 24  # pixels
            for game, value, won in points:
                px, py = ax.transData.transform((game, value))
                dist = ((px - event.x) ** 2 + (py - event.y) ** 2) ** 0.5
                if dist < closest_dist:
                    closest, closest_dist = (game, value, won), dist
            if closest:
                game, value, won = closest
                highlight.set_offsets([[game, value]])
                highlight.set_visible(True)
                annot.xy = (game, value)
                result = "Win" if won else "Loss"
                annot.set_text(f"Game {game} · {result}\n{value_name}: {fmt(value)}")
                annot.set_position((-110, 12) if game > last_game * 0.6 else (12, 12))
                annot.set_visible(True)
            else:
                highlight.set_visible(False)
                annot.set_visible(False)
            fig.canvas.draw_idle()

        fig.canvas.mpl_connect("motion_notify_event", on_hover)

    def _draw_items_chart(self, frame):
        """Horizontal bars of the most-bought items (wards and trinkets not counted)."""
        counted = league.item_counts(frame, top=league.TOP_ITEMS)
        if not counted:
            self._show_page_message("items", "No items found")
            return
        items = self._loaded.items
        names = [league.item_name(item_id, items) for item_id, _ in counted]
        short = [n if len(n) <= 22 else n[:21] + "…" for n in names]
        values = [n for _, n in counted]

        fig, ax = self._new_figure()
        theme.style_axes(ax, "Most bought items")
        ax.yaxis.grid(False)
        ax.xaxis.grid(True, color=theme.GRID, linewidth=1)
        ax.spines["bottom"].set_visible(False)
        bars = ax.barh(range(len(values)), values, height=0.6, color=theme.ACCENT, zorder=3)
        ax.bar_label(bars, labels=[str(v) for v in values], padding=4, color=theme.INK, fontsize=8)
        ax.set_yticks(range(len(values)))
        ax.set_yticklabels(short, color=theme.INK, fontsize=8)
        ax.invert_yaxis()
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.set_xlim(0, max(values) * 1.15)
        ax.set_xlabel(
            "Times bought (wards and trinkets not counted)",
            color=theme.INK_2,
            fontsize=8,
            labelpad=6,
        )
        canvas = self._show_figure(self.chart_pages["items"], fig)

        annot = self._annotation(ax)
        total = len(frame)

        def on_hover(event):
            hit = None
            if event.inaxes == ax:
                hit = next((i for i, bar in enumerate(bars) if bar.contains(event)[0]), None)
            if hit is None:
                if annot.get_visible():
                    annot.set_visible(False)
                    canvas.draw_idle()
                return
            annot.xy = (values[hit], hit)
            annot.set_text(f"{names[hit]}\nBought {values[hit]} times in {total} games")
            annot.set_position((-150, 10) if values[hit] > max(values) * 0.5 else (12, 10))
            annot.set_visible(True)
            canvas.draw_idle()

        canvas.mpl_connect("motion_notify_event", on_hover)
