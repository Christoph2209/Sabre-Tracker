"""DeadlockTab: Steam ID search, a win-rate tile, match cards and a K/D/A trend chart.

Network work runs on a daemon thread and results come back to the Tk main thread with
``after``. Errors are shown on this tab only. The stats come from DeadlockData; this
module only draws.
"""

import logging
import threading
import tkinter as tk
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from matplotlib.transforms import blended_transform_factory

from sabre_tracker.games import deadlock
from sabre_tracker.http import ApiError
from sabre_tracker.settings import (
    SettingsError,
    SteamIdError,
    load_steam_id,
    parse_steam_id,
    save_steam_id,
)
from sabre_tracker.ui import theme
from sabre_tracker.ui.format import format_duration, kda_ratio, time_ago

log = logging.getLogger(__name__)

HERO_ICON_SIZE = (44, 44)
DEFAULT_GAMES = 10
STEAM_ID_HINT = "Steam account ID or friend code"
EMPTY_TEXT = (
    "Enter your Steam account ID (your Steam friend code) above, then press Search\n"
    "to see your recent Deadlock games and how your K/D/A is trending."
)


class DeadlockTab(tk.Frame):
    """The Deadlock tab, built inside its own notebook page."""

    def __init__(self, parent):
        super().__init__(parent, bg=theme.PAGE)
        self._busy = False
        self._photos = []  # keep Tk images alive while their cards are shown
        self._build_search_bar()
        tk.Frame(self, bg=theme.BORDER, height=1).pack(fill="x")
        self._build_body()
        saved = load_steam_id()
        if saved:
            self.id_entry.set_value(str(saved))
        self._show_empty(EMPTY_TEXT)
        self._show_chart_message("The K/D/A chart appears here after a search")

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

        self.summary_frame = tk.Frame(main, bg=theme.PAGE)
        self.summary_frame.pack(fill="x", pady=(12, 16))

        content = tk.Frame(main, bg=theme.PAGE)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=5)
        content.columnconfigure(1, weight=4, minsize=440)
        content.rowconfigure(0, weight=1)
        self._build_match_list(content)
        self.chart_panel = tk.Frame(content, bg=theme.SURFACE, padx=8, pady=8)
        self.chart_panel.grid(row=0, column=1, sticky="nsew")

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
        """Worker thread: fetch, build the table and download icons, then hand back."""
        try:
            history = deadlock.fetch_match_history(account_id, count)
            try:
                heroes = deadlock.fetch_heroes()
            except ApiError as e:
                log.warning("Hero names unavailable, showing IDs: %s", e.message)
                heroes = {}
            frame = deadlock.to_frame(history, heroes)
            stats = deadlock.summary(frame)
            icons = self._download_icons(frame, heroes)
        except (ApiError, deadlock.NoGamesFound) as e:
            message = e.message
            self.after(0, lambda: self._show_error(message))
            return
        except Exception:
            log.exception("Deadlock search failed")
            self.after(0, lambda: self._show_error("Something went wrong loading your games."))
            return
        self.after(0, lambda: self._show_results(account_id, frame, stats, icons, warning))

    @staticmethod
    def _download_icons(frame, heroes):
        """Return ``{hero_id: (url, PIL image or None)}`` for the heroes in the table."""
        icons = {}
        for hero_id in frame["hero_id"].unique():
            url = deadlock.hero_for(int(hero_id), heroes).icon_url
            icons[int(hero_id)] = (url, theme.load_image(url, HERO_ICON_SIZE))
        return icons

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

    def _show_error(self, message):
        self._set_busy(False)
        self._set_status("", theme.INK_2)
        theme.clear(self.summary_frame)
        self._show_empty(f"{message}\nCheck the Steam ID and try again.")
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

    def _show_chart_message(self, text):
        theme.clear(self.chart_panel)
        tk.Label(
            self.chart_panel, text=text, bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 10)
        ).pack(expand=True)

    def _show_results(self, account_id, frame, stats, icons, warning):
        self._set_busy(False)
        self._set_status(warning or "", theme.WARN if warning else theme.INK_2)
        self.player_label.config(text=f"Steam account {account_id}")
        self.games_label.config(text=f"Last {stats['games']} games")
        self._build_win_rate_tile(stats)

        theme.clear(self.results_frame)
        self._photos = []
        for _, row in frame.iterrows():
            url, pil_image = icons.get(int(row["hero_id"]), (None, None))
            self._build_match_card(row, theme.photo_image(url, pil_image, HERO_ICON_SIZE))
        self.list_canvas.yview_moveto(0)
        self._show_chart_message("Drawing chart…")
        self.after(50, lambda: self._draw_kda_chart(frame))

    def _build_win_rate_tile(self, stats):
        theme.clear(self.summary_frame)
        tile = tk.Frame(self.summary_frame, bg=theme.SURFACE, padx=16, pady=12)
        tile.pack(side="left")
        tk.Label(
            tile, text="Win rate", bg=theme.SURFACE, fg=theme.INK_2, font=(theme.FONT, 9)
        ).pack(anchor="w")
        tk.Label(
            tile,
            text=f"{stats['win_rate']:.0%}",
            bg=theme.SURFACE,
            fg=theme.INK,
            font=(theme.FONT, 18, "bold"),
        ).pack(anchor="w")
        tk.Label(
            tile,
            text=f"{stats['wins']}W  {stats['losses']}L",
            bg=theme.SURFACE,
            fg=theme.INK_2,
            font=(theme.FONT, 9),
        ).pack(anchor="w")
        self._build_win_loss_bar(tile, stats["wins"], stats["losses"])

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

        when = " · ".join(
            p for p in (format_duration(row["duration_s"]), time_ago(row["start_time"])) if p
        )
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
            text=f"{kda_ratio(k, d, a):.2f} KDA",
            bg=theme.SURFACE,
            fg=theme.INK_2,
            font=(theme.FONT, 9),
        ).pack()

    # -------------------------------
    # K/D/A chart
    # -------------------------------
    def _draw_kda_chart(self, frame):
        """Kills, deaths and assists per game on one axis, oldest game on the left.

        Each game's result is shown above the plot by marker shape and colour: a green
        circle for a win, a red triangle for a loss. Hover shows the game's numbers.
        """
        theme.clear(self.chart_panel)
        rows = frame.iloc[::-1].reset_index(drop=True)  # oldest -> newest
        games = list(range(1, len(rows) + 1))
        series = [
            ("Kills", "kills", theme.KILLS_COLOUR, "-"),
            ("Deaths", "deaths", theme.DEATHS_COLOUR, "--"),
            ("Assists", "assists", theme.ASSISTS_COLOUR, ":"),
        ]

        fig = Figure(figsize=(5.0, 4.6), dpi=100, facecolor=theme.SURFACE)
        ax = fig.add_subplot(111)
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
        ax.set_xlim(0.5, len(games) + 0.5)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.set_xlabel("Games, oldest → newest", color=theme.INK_2, fontsize=8, labelpad=6)

        handles, _ = ax.get_legend_handles_labels()
        handles += [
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
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.chart_panel)
        widget = canvas.get_tk_widget()
        widget.configure(bg=theme.SURFACE, highlightthickness=0)
        widget.pack(fill="both", expand=True)
        canvas.draw()
        self._connect_hover(fig, ax, rows, games)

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
