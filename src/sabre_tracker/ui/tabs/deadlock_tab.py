"""DeadlockTab: Steam ID search, summary tiles, match cards with items, and four charts.

Network work runs on a daemon thread and results come back to the Tk main thread with
``after``. Errors are shown on this tab only. The stats come from DeadlockData; this
module only draws. The mode filter recalculates everything from the loaded games with
no new calls.
"""

import logging
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from matplotlib.transforms import blended_transform_factory

from sabre_tracker import http
from sabre_tracker.cache import MatchCache
from sabre_tracker.games import deadlock
from sabre_tracker.http import ApiError, ServiceUnavailable
from sabre_tracker.settings import (
    SettingsError,
    SteamIdError,
    load_steam_id,
    parse_steam_id,
    save_steam_id,
)
from sabre_tracker.ui import theme
from sabre_tracker.ui.format import compact, format_duration, kda_ratio, time_ago

log = logging.getLogger(__name__)

HERO_ICON_SIZE = (44, 44)
ITEM_ICON_SIZE = (24, 24)
ICON_WORKERS = 6
DEFAULT_GAMES = 10
TOP_ITEMS = 10
TOP_HEROES = 10
STEAM_ID_HINT = "Steam account ID or friend code"
EMPTY_TEXT = (
    "Enter your Steam account ID (your Steam friend code) above, then press Search\n"
    "to see your recent Deadlock games and how your K/D/A is trending."
)
NO_MODES_TEXT = "No games in the selected modes.\nTick a mode above to see its games."
CHART_PAGES = (
    ("kda", "K/D/A"),
    ("souls", "Souls"),
    ("items", "Items"),
    ("heroes", "Heroes"),
)


@dataclass
class _Loaded:
    """Everything one search loaded, handed from the worker thread to the main thread."""

    account_id: int
    frame: object
    items: dict
    hero_icons: dict
    item_icons: dict
    stale: bool
    saved_at: float | None
    warning: str | None


def _offline_get_json(url, **kwargs):
    """Used while showing saved games: answer only from the disk cache, never the network."""
    raise ServiceUnavailable()


class DeadlockTab(tk.Frame):
    """The Deadlock tab, built inside its own notebook page."""

    def __init__(self, parent):
        super().__init__(parent, bg=theme.PAGE)
        self._busy = False
        self._photos = []  # keep Tk images alive while their cards are shown
        self._loaded = None
        self._mode_vars = {}
        self._render_token = 0
        self._build_search_bar()
        tk.Frame(self, bg=theme.BORDER, height=1).pack(fill="x")
        self._build_body()
        saved = load_steam_id()
        if saved:
            self.id_entry.set_value(str(saved))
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

        tk.Label(search, text="Steam ID", bg=theme.PAGE, fg=theme.INK_2, font=(theme.FONT, 9)).pack(
            side="left", padx=(0, 6)
        )
        self.id_entry = theme.PlaceholderEntry(search, STEAM_ID_HINT, width=30)
        self.id_entry.pack(side="left", ipady=6)

        tk.Label(search, text="Games", bg=theme.PAGE, fg=theme.INK_2, font=(theme.FONT, 9)).pack(
            side="left", padx=(14, 6)
        )
        self.count_box = tk.Spinbox(
            search,
            from_=deadlock.MIN_GAMES,
            to=deadlock.MAX_GAMES,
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
        for widget in (self.id_entry, self.count_box):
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

        # Shown only while saved games are on screen because the service is down.
        self.banner = tk.Label(
            main,
            text="",
            bg=theme.RAISED,
            fg=theme.WARN,
            font=(theme.FONT, 9, "bold"),
            anchor="w",
            padx=12,
            pady=6,
        )

        self.summary_frame = tk.Frame(main, bg=theme.PAGE)
        self.summary_frame.pack(fill="x", pady=(12, 8))

        self.filter_frame = tk.Frame(main, bg=theme.PAGE)
        self.filter_frame.pack(fill="x", pady=(0, 10))

        content = tk.Frame(main, bg=theme.PAGE)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=5)
        content.columnconfigure(1, weight=4, minsize=460)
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
        """Validate the inputs, save a changed Steam ID, and load games on a worker thread."""
        if self._busy:
            return
        try:
            account_id = parse_steam_id(self.id_entry.value())
        except SteamIdError as e:
            self._set_status(str(e), theme.WARN)
            return
        try:
            count = deadlock.validate_count(int(self.count_box.get().strip()))
        except ValueError:
            self._set_status(
                f"Games must be a number from {deadlock.MIN_GAMES} to {deadlock.MAX_GAMES}.",
                theme.WARN,
            )
            return

        warning = self._save_if_changed(account_id)
        self._set_busy(True)
        self._set_status(f"Loading {count} games…", theme.INK_2)
        threading.Thread(target=self._load, args=(account_id, count, warning), daemon=True).start()

    def _save_if_changed(self, account_id):
        """Save the Steam ID when it differs from the saved one. Returns a warning or ``None``."""
        if account_id == load_steam_id():
            return None
        try:
            save_steam_id(account_id)
        except SettingsError as e:
            log.warning("%s", e)
            return "Your Steam ID could not be saved, so it won't be filled in next time."
        return None

    def _load(self, account_id, count, warning):
        """Worker thread: fetch games, assets and items, build the table, download icons."""
        try:
            cache = MatchCache("deadlock")
            result = deadlock.load_games(account_id, count, cache)
            heroes = self._fetch_assets(deadlock.fetch_heroes, "Hero names")
            items = self._fetch_assets(deadlock.fetch_items, "Item names")
            # Saved games are shown when the service is down: read items from disk only.
            get_json = _offline_get_json if result.stale else http.get_json
            by_match = deadlock.load_items(result.history, account_id, cache, get_json=get_json)
            frame = deadlock.to_frame(result.history, heroes, by_match)
            hero_icons, item_icons = self._download_icons(frame, heroes, items)
            loaded = _Loaded(
                account_id,
                frame,
                items,
                hero_icons,
                item_icons,
                result.stale,
                result.saved_at,
                warning,
            )
        except (ApiError, deadlock.NoGamesFound) as e:
            error = e
            self.after(0, lambda: self._show_error(error))
            return
        except Exception as e:
            log.exception("Deadlock search failed")
            error = e
            self.after(0, lambda: self._show_error(error))
            return
        self.after(0, lambda: self._show_results(loaded))

    @staticmethod
    def _fetch_assets(fetch, what):
        """Fetch hero or item assets; on failure log it and fall back to IDs."""
        try:
            return fetch()
        except ApiError as e:
            log.warning("%s unavailable, showing IDs: %s", what, e.message)
            return {}

    @staticmethod
    def _download_icons(frame, heroes, items):
        """Return hero and item icons as ``{id: (url, PIL image or None)}``, in parallel."""
        hero_urls = {
            int(h): deadlock.hero_for(int(h), heroes).icon_url for h in frame["hero_id"].unique()
        }
        item_ids = set()
        for bought in frame["items"]:
            item_ids.update(deadlock.shop_item_ids(bought, items))
        item_urls = {i: deadlock.item_for(i, items).icon_url for i in item_ids}

        jobs = [("hero", k, url, HERO_ICON_SIZE) for k, url in hero_urls.items()]
        jobs += [("item", k, url, ITEM_ICON_SIZE) for k, url in item_urls.items()]
        hero_icons, item_icons = {}, {}
        if not jobs:
            return hero_icons, item_icons
        with ThreadPoolExecutor(max_workers=ICON_WORKERS) as pool:
            images = pool.map(lambda job: theme.load_image(job[2], job[3]), jobs)
            for (kind, key, url, _), image in zip(jobs, images, strict=True):
                (hero_icons if kind == "hero" else item_icons)[key] = (url, image)
        return hero_icons, item_icons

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

    def _show_banner(self, text):
        if text:
            self.banner.config(text=text)
            self.banner.pack(fill="x", pady=(10, 0), before=self.summary_frame)
        else:
            self.banner.pack_forget()

    def _show_error(self, error):
        message, next_step = deadlock.describe_error(error)
        self._loaded = None
        self._render_token += 1  # drop any chart drawing still waiting
        self._set_busy(False)
        self._set_status("", theme.INK_2)
        self._show_banner("")
        self.games_label.config(text="")
        theme.clear(self.summary_frame)
        theme.clear(self.filter_frame)
        self._mode_vars = {}
        self._show_empty(f"{message}\n{next_step}")
        self._show_chart_message("No chart to show")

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
        self._set_status(loaded.warning or "", theme.WARN if loaded.warning else theme.INK_2)
        self.player_label.config(text=f"Steam account {loaded.account_id}")
        if loaded.stale:
            self._show_banner(
                "The Deadlock service is down. Showing your saved games from "
                f"{time_ago(loaded.saved_at) or 'earlier'}; they may be out of date."
            )
        else:
            self._show_banner("")
        self._build_mode_filter(deadlock.modes(loaded.frame))
        self._render()

    def _build_mode_filter(self, mode_names):
        """One checkbox per mode found, all ticked after a search."""
        theme.clear(self.filter_frame)
        self._mode_vars = {}
        if not mode_names:
            return
        tk.Label(
            self.filter_frame, text="Modes", bg=theme.PAGE, fg=theme.INK_2, font=(theme.FONT, 9)
        ).pack(side="left", padx=(0, 8))
        for name in mode_names:
            var = tk.BooleanVar(value=True)
            self._mode_vars[name] = var
            tk.Checkbutton(
                self.filter_frame,
                text=name,
                variable=var,
                command=self._render,
                bg=theme.PAGE,
                fg=theme.INK,
                selectcolor=theme.RAISED,
                activebackground=theme.PAGE,
                activeforeground=theme.INK,
                font=(theme.FONT, 9),
                highlightthickness=0,
                bd=0,
            ).pack(side="left", padx=(0, 10))

    def _render(self):
        """Draw tiles, cards and charts for the games in the ticked modes (no new calls)."""
        loaded = self._loaded
        if loaded is None:
            return
        selected = [name for name, var in self._mode_vars.items() if var.get()]
        frame = deadlock.filter_modes(loaded.frame, selected)
        stats = deadlock.summary(frame)
        total = len(loaded.frame)
        shown = f"Last {total} games" if total == len(frame) else f"{len(frame)} of {total} games"
        self.games_label.config(text=shown + (" (saved)" if loaded.stale else ""))
        self._build_tiles(stats)

        if frame.empty:
            self._show_empty(NO_MODES_TEXT)
            self._show_chart_message("No games in the selected modes")
            return
        theme.clear(self.results_frame)
        self._photos = []
        for _, row in frame.iterrows():
            url, pil_image = loaded.hero_icons.get(int(row["hero_id"]), (None, None))
            self._build_match_card(row, theme.photo_image(url, pil_image, HERO_ICON_SIZE))
        self.list_canvas.yview_moveto(0)
        self._show_chart_message("Drawing chart…")
        self._render_token += 1
        token = self._render_token
        # Draw after the cards appear; skip if the filter changed again in the meantime.
        self.after(50, lambda: token == self._render_token and self._draw_charts(frame))

    # -------------------------------
    # Tiles
    # -------------------------------
    def _tile(self, title):
        tile = tk.Frame(self.summary_frame, bg=theme.SURFACE, padx=16, pady=12)
        tile.pack(side="left", padx=(0, 12), fill="y")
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
        tile = self._tile("Win rate")
        self._tile_value(tile, f"{stats['win_rate']:.0%}", f"{stats['wins']}W  {stats['losses']}L")
        self._build_win_loss_bar(tile, stats["wins"], stats["losses"])

        self._tile_value(
            self._tile("Average KDA"), f"{stats['avg_kda']:.2f}", "(K + A) / D per game"
        )
        self._tile_value(self._tile("Average souls"), compact(stats["avg_souls"]), "souls per game")
        tile = self._tile("Most played hero")
        if stats["top_hero"]:
            self._tile_value(
                tile,
                stats["top_hero"],
                f"{stats['top_hero_games']} games · {stats['top_hero_win_rate']:.0%} win rate",
            )
        else:
            self._tile_value(tile, "—", "no games")

    @staticmethod
    def _build_win_loss_bar(parent, wins, losses):
        """A bar split into wins and losses, labelled "W" and "L" so colour is not the only cue."""
        width, height = 220, 16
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
    def _build_match_card(self, row, photo):
        won = bool(row["won"])
        card = tk.Frame(self.results_frame, bg=theme.SURFACE)
        card.pack(fill="x", pady=(0, 8))
        tk.Frame(card, bg=theme.GOOD if won else theme.BAD, width=4).pack(side="left", fill="y")

        body = tk.Frame(card, bg=theme.SURFACE, padx=12, pady=10)
        body.pack(side="left", fill="both", expand=True)
        body.columnconfigure(1, weight=1)

        self._photos.append(photo)
        icon = tk.Label(body, image=photo, bg=theme.SURFACE)
        icon.grid(row=0, column=0, rowspan=2, padx=(0, 12))
        theme.ToolTip(icon, str(row["hero"]))

        name_row = tk.Frame(body, bg=theme.SURFACE)
        name_row.grid(row=0, column=1, sticky="w")
        tk.Label(
            name_row,
            text=str(row["hero"]),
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

        parts = (
            str(row["mode"]),
            format_duration(row["duration_s"]),
            time_ago(row["start_time"]),
        )
        when = " · ".join(p for p in parts if p)
        tk.Label(body, text=when, bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 9)).grid(
            row=1, column=1, sticky="w"
        )

        k, d, a = int(row["kills"]), int(row["deaths"]), int(row["assists"])
        kda = tk.Frame(body, bg=theme.SURFACE)
        kda.grid(row=0, column=2, rowspan=2, padx=10)
        tk.Label(
            kda,
            text=f"{k} / {d} / {a}",
            bg=theme.SURFACE,
            fg=theme.INK,
            font=(theme.FONT, 12, "bold"),
        ).pack()
        tk.Label(
            kda,
            text=f"{kda_ratio(k, d, a):.2f} KDA · {compact(row['net_worth'])} souls",
            bg=theme.SURFACE,
            fg=theme.INK_2,
            font=(theme.FONT, 9),
        ).pack()

        self._build_item_row(body, row)

    def _build_item_row(self, body, row):
        """A row of shop-item icons with name tooltips, or a note when there is no item data."""
        strip = tk.Frame(body, bg=theme.SURFACE)
        strip.grid(row=2, column=1, columnspan=2, sticky="w", pady=(8, 0))
        if not bool(row["items_loaded"]):
            note = "No item data"
        else:
            items = self._loaded.items
            shop = deadlock.shop_item_ids(row["items"], items)
            note = None if shop else "No items bought"
        if note:
            tk.Label(strip, text=note, bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 8)).pack(
                side="left"
            )
            return
        for item_id in shop:
            url, pil_image = self._loaded.item_icons.get(item_id, (None, None))
            photo = theme.photo_image(url, pil_image, ITEM_ICON_SIZE)
            self._photos.append(photo)
            label = tk.Label(strip, image=photo, bg=theme.SURFACE)
            label.pack(side="left", padx=(0, 3))
            theme.ToolTip(label, deadlock.item_for(item_id, items).name)

    # -------------------------------
    # Charts
    # -------------------------------
    def _draw_charts(self, frame):
        """Draw all four chart pages for the shown games."""
        rows = frame.iloc[::-1].reset_index(drop=True)  # oldest -> newest
        self._draw_kda_chart(self.chart_pages["kda"], rows)
        self._draw_souls_chart(self.chart_pages["souls"], rows)
        self._draw_items_chart(self.chart_pages["items"], frame)
        self._draw_heroes_chart(self.chart_pages["heroes"], frame)

    @staticmethod
    def _new_figure():
        fig = Figure(figsize=(5.0, 4.6), dpi=100, facecolor=theme.SURFACE)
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
    def _result_legend(ax, handles):
        """Add Win (circle) and Loss (triangle) markers to a legend below the plot."""
        handles = list(handles) + [
            Line2D([], [], marker="o", linestyle="", color=theme.GOOD, markersize=7, label="Win"),
            Line2D([], [], marker="v", linestyle="", color=theme.BAD, markersize=7, label="Loss"),
        ]
        ax.legend(
            handles=handles,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.16),
            ncol=5,
            frameon=False,
            fontsize=8,
            labelcolor=theme.INK_2,
        )

    @staticmethod
    def _game_axis(ax, count):
        ax.set_xlim(0.5, count + 0.5)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
        ax.set_xlabel("Games, oldest → newest", color=theme.INK_2, fontsize=8, labelpad=6)

    def _draw_kda_chart(self, page, rows):
        """Kills, deaths and assists per game on one axis, oldest game on the left.

        Each game's result is shown above the plot by marker shape and colour: a green
        circle for a win, a red triangle for a loss. Hover shows the game's numbers.
        """
        games = list(range(1, len(rows) + 1))
        series = [
            ("Kills", "kills", theme.KILLS_COLOUR, "-"),
            ("Deaths", "deaths", theme.DEATHS_COLOUR, "--"),
            ("Assists", "assists", theme.ASSISTS_COLOUR, ":"),
        ]
        fig, ax = self._new_figure()
        theme.style_axes(ax, "K/D/A per game")
        for label, column, colour, style in series:
            ax.plot(
                games,
                rows[column].tolist(),
                color=colour,
                linestyle=style,
                linewidth=2,
                marker="o",
                markersize=4,
                label=label,
                zorder=3,
            )

        wins = rows["won"].tolist()
        top = blended_transform_factory(ax.transData, ax.transAxes)
        win_games = [g for g, w in zip(games, wins, strict=True) if w]
        loss_games = [g for g, w in zip(games, wins, strict=True) if not w]
        if win_games:
            ax.scatter(
                win_games,
                [1.03] * len(win_games),
                transform=top,
                marker="o",
                s=40,
                c=theme.GOOD,
                clip_on=False,
                zorder=5,
            )
        if loss_games:
            ax.scatter(
                loss_games,
                [1.03] * len(loss_games),
                transform=top,
                marker="v",
                s=48,
                c=theme.BAD,
                clip_on=False,
                zorder=5,
            )

        peak = max(rows[["kills", "deaths", "assists"]].to_numpy().max(), 1)
        ax.set_ylim(0, peak * 1.15)
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        self._game_axis(ax, len(games))
        handles, _ = ax.get_legend_handles_labels()
        self._result_legend(ax, handles)
        canvas = self._show_figure(page, fig)
        self._connect_hover(canvas.figure, ax, rows, games)

    def _draw_souls_chart(self, page, rows):
        """Souls per game as a line; each point is a green circle (win) or red triangle (loss)."""
        games = list(range(1, len(rows) + 1))
        souls = rows["net_worth"].tolist()
        wins = rows["won"].tolist()
        fig, ax = self._new_figure()
        theme.style_axes(ax, "Souls per game")
        ax.plot(games, souls, color=theme.ACCENT, linewidth=2, zorder=3)
        win_points = [(g, s) for g, s, w in zip(games, souls, wins, strict=True) if w]
        loss_points = [(g, s) for g, s, w in zip(games, souls, wins, strict=True) if not w]
        if win_points:
            ax.scatter(*zip(*win_points, strict=True), marker="o", s=44, c=theme.GOOD, zorder=4)
        if loss_points:
            ax.scatter(*zip(*loss_points, strict=True), marker="v", s=52, c=theme.BAD, zorder=4)
        ax.set_ylim(0, max(max(souls), 1) * 1.15)
        ax.yaxis.set_major_formatter(lambda value, _: compact(value))
        self._game_axis(ax, len(games))
        souls_line = Line2D([], [], color=theme.ACCENT, linewidth=2, label="Souls")
        self._result_legend(ax, [souls_line])
        self._show_figure(page, fig)

    def _draw_items_chart(self, page, frame):
        """Horizontal bars of the most-bought shop items, with an "items from N of M" note."""
        counted = deadlock.item_counts(frame, self._loaded.items, top=TOP_ITEMS)
        if not counted["counts"]:
            self._show_page_message(
                "items",
                f"No item data for these games (items from {counted['loaded']} of "
                f"{counted['total']} games)",
            )
            return
        entries = list(reversed(counted["counts"]))  # most bought at the top
        names = [name for _, name, _ in entries]
        values = [n for _, _, n in entries]
        fig, ax = self._new_figure()
        theme.style_axes(ax, "Most-bought items")
        ax.yaxis.grid(False)
        ax.xaxis.grid(True, color=theme.GRID, linewidth=1)
        bars = ax.barh(names, values, color=theme.ACCENT, zorder=3)
        ax.bar_label(bars, labels=[str(v) for v in values], padding=4, color=theme.INK, fontsize=8)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.set_xlim(0, max(values) * 1.2)
        ax.set_xlabel(
            f"Games bought in · items from {counted['loaded']} of {counted['total']} games",
            color=theme.INK_2,
            fontsize=8,
            labelpad=6,
        )
        self._show_figure(page, fig)

    def _draw_heroes_chart(self, page, frame):
        """Games played per hero as horizontal bars, labelled with the win rate."""
        stats = deadlock.hero_stats(frame).head(TOP_HEROES).iloc[::-1]
        names = stats["hero"].tolist()
        games = stats["games"].tolist()
        labels = [
            f"{g} · {rate:.0%} WR"
            for g, rate in zip(games, stats["win_rate"].tolist(), strict=True)
        ]
        fig, ax = self._new_figure()
        theme.style_axes(ax, "Heroes played")
        ax.yaxis.grid(False)
        ax.xaxis.grid(True, color=theme.GRID, linewidth=1)
        bars = ax.barh(names, games, color=theme.ACCENT, zorder=3)
        ax.bar_label(bars, labels=labels, padding=4, color=theme.INK, fontsize=8)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.set_xlim(0, max(games) * 1.45)
        ax.set_xlabel("Games played · win rate", color=theme.INK_2, fontsize=8, labelpad=6)
        self._show_figure(page, fig)

    @staticmethod
    def _connect_hover(fig, ax, rows, games):
        """Show a tooltip with the nearest game's result and K/D/A while hovering."""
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

        def on_hover(event):
            if event.inaxes != ax or event.xdata is None:
                if annot.get_visible():
                    annot.set_visible(False)
                    fig.canvas.draw_idle()
                return
            game = min(max(round(event.xdata), 1), len(games))
            row = rows.iloc[game - 1]
            k, d, a = int(row["kills"]), int(row["deaths"]), int(row["assists"])
            result = "Win" if bool(row["won"]) else "Loss"
            annot.xy = (game, max(k, d, a))
            annot.set_text(f"Game {game} · {result} · {row['hero']}\nK/D/A: {k} / {d} / {a}")
            annot.set_position((-150, 12) if game > len(games) * 0.6 else (12, 12))
            annot.set_visible(True)
            fig.canvas.draw_idle()

        fig.canvas.mpl_connect("motion_notify_event", on_hover)
