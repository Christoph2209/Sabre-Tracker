"""GameWindow: everyone in one game, with scores, places and graphs, in the game's colours.

The window opens at once and loads on a worker thread. What it shows comes from a ``Lobby``
(``games.lobby``), which has the same shape for every game. Something the game's data does
not have is said on the screen, never left as an unexplained gap.
"""

import logging
import threading
import tkinter as tk
from tkinter import font as tkfont

from PIL import ImageTk

from sabre_tracker.games.lobby import compare_with_lobby
from sabre_tracker.http import ApiError
from sabre_tracker.libraries import LibraryError
from sabre_tracker.settings import MissingApiKey
from sabre_tracker.ui import charts, theme
from sabre_tracker.ui.backdrop import Backdrop
from sabre_tracker.ui.format import compact, kda_ratio
from sabre_tracker.ui.widgets import (
    MessageView,
    RoundedPanel,
    ScrollList,
    call_on_main,
    fit_text,
)

log = logging.getLogger(__name__)

SIZE = (1240, 800)
MIN_SIZE = (1100, 620)
TABLE_MIN_WIDTH = 600
CHART_MIN_WIDTH = 440
EXPECTED_ERRORS = (ApiError, MissingApiKey, LibraryError)  # others are logged in full
MISSING = "—"
# The number columns of the table, from the right: (key, width).
COLUMNS = (("wealth", 78), ("damage", 74), ("kda", 104), ("score", 58))


# -------------------------------
# What the screen says (no window needed)
# -------------------------------
def number_text(value):
    """A number short, or a dash when the data does not have it."""
    return MISSING if value is None else compact(value)


def row_texts(player, names_known):
    """The texts of one player's row, as ``{column: text}``.

    ``names_known`` is true when the data has names for this game, so a missing one is
    someone who keeps their name private.
    """
    numbers = (player.kills, player.deaths, player.assists)
    name = player.name or ("Name private" if names_known and not player.is_you else "")
    about = " · ".join(part for part in ("You" if player.is_you else "", player.medal) if part)
    return {
        "place": MISSING if player.place is None else f"#{player.place}",
        "name": name,
        "about": f" · {about}" if name and about else about,
        "kda": " / ".join(MISSING if n is None else str(n) for n in numbers),
        "ratio": "" if None in numbers else f"{kda_ratio(*numbers):.2f} KDA",
        "score": MISSING if player.score is None else f"{player.score:.1f}",
        "damage": number_text(player.damage),
        "wealth": number_text(player.wealth),
    }


def result_text(won):
    """``Win``, ``Loss`` or ``No result`` for a team."""
    return charts.RESULT_NAMES[won]


def team_title(lobby, team):
    """A team's heading, marking yours."""
    name = lobby.teams[team][0]
    mine = lobby.you is not None and team == lobby.you.team
    return f"Your team · {name}" if mine else name


def team_legend(lobby, palette):
    """``(colour, name)`` of your team, and of everyone else, for the player graphs."""
    names = [name for name, _ in lobby.teams.values()]
    you = lobby.you is not None
    found = [(palette.line, "Your team" if you else names[0])]
    if len(names) == 2:
        found.append((palette.assists, "Enemy team" if you else names[1]))
    elif len(names) > 2:
        found.append((palette.assists, "Other teams"))
    return tuple(found)


def player_bars(lobby, field, palette):
    """The bars of one measure as ``(names, values, BarStyle)``; players without it are left out."""
    shown = [p for p in lobby.players if getattr(p, field) is not None]
    values = [getattr(p, field) for p in shown]
    own = sum(p.team == lobby.first_team for p in shown)
    names = [f"You: {p.character}" if p.is_you else p.character for p in shown]
    style = charts.BarStyle(
        labels=[compact(v) for v in values],
        colours=[palette.line if p.team == lobby.first_team else palette.assists for p in shown],
        legend=team_legend(lobby, palette),
        outlined=next((i for i, p in enumerate(shown) if p.is_you), None),
        gap_after=own,
        describe=lambda i: f"{shown[i].name or names[i]}\n{shown[i].character}: {values[i]:,}",
    )
    return names, values, style


def comparison_bars(lobby):
    """You against the lobby as ``(names, percent of the average, BarStyle)``."""
    found = compare_with_lobby(lobby)

    def average(row):
        return f"{row.average:.1f}" if row.average < 100 else compact(row.average)

    labels = [f"{compact(row.yours)} (average {average(row)})" for row in found]
    percent = [100 * row.yours / row.average for row in found]
    style = charts.BarStyle(
        labels=labels,
        reference=100,
        describe=lambda i: f"{found[i].name}\n{percent[i]:.0f}% of the average",
    )
    return [row.name for row in found], percent, style


# -------------------------------
# Parts of the window
# -------------------------------
def _font(size, weight="normal"):
    return (theme.FONT, size, weight)


class _GameHeader(tk.Canvas):
    """The gradient strip with the hero or champion, the result and when it was played."""

    HEIGHT = 80

    def __init__(self, parent, palette, heading, details, won):
        super().__init__(parent, height=self.HEIGHT, bg=palette.header[1], highlightthickness=0)
        self._palette = palette
        self._heading, self._details, self._won = heading, details, won
        self.bind("<Configure>", lambda e: self._draw(e.width))

    def _draw(self, width):
        self.delete("all")
        if width < 50:
            return
        self._back = ImageTk.PhotoImage(theme.header_image((width, self.HEIGHT), self._palette))
        self.create_image(0, 0, image=self._back, anchor="nw")
        title = self.create_text(
            24, 28, text=self._heading, anchor="w", fill=theme.INK, font=_font(20, "bold")
        )
        x = self.bbox(title)[2] + 14
        word, colour = result_text(self._won), theme.result_colour(self._won)
        label = self.create_text(
            x + 10, 30, text=word, anchor="w", fill=theme.DARK_INK, font=_font(10, "bold")
        )
        self._pill = ImageTk.PhotoImage(
            theme.rounded_image((self.bbox(label)[2] - x + 10, 22), 11, colour)
        )
        self.create_image(x, 30, image=self._pill, anchor="w")
        self.tag_raise(label)
        self.create_text(25, 57, text=self._details, anchor="w", fill=theme.INK, font=_font(9))
        self.create_text(
            width - 24, 28, text="Esc to close", anchor="e", fill=theme.INK, font=_font(9)
        )


class _TableRow(tk.Canvas):
    """One line of the table. Columns are placed from the right, so they line up."""

    def __init__(self, parent, palette, height):
        super().__init__(parent, width=10, height=height, bg=palette.surface, highlightthickness=0)
        self.palette = palette
        self._height = height
        self._photos = []
        self.bind("<Configure>", lambda e: self._draw(e.width))

    def _draw(self, width):
        self.delete("all")
        self._photos = []
        if width >= 200:
            self.draw(width)

    def draw(self, width):
        """Draw the line at this width."""
        raise NotImplementedError

    def picture(self, image, x, y):
        """Show a Pillow image with its left edge at ``x`` and its middle at ``y``."""
        self._photos.append(ImageTk.PhotoImage(image))
        self.create_image(x, y, image=self._photos[-1], anchor="w")

    def text(self, x, y, text, colour, font, anchor="w"):
        """Show text and return where it ends."""
        item = self.create_text(x, y, text=text, anchor=anchor, fill=colour, font=font)
        return self.bbox(item)[2]

    def columns(self, width):
        """``{column: middle}`` for the number columns, and where the room before them ends."""
        middles, edge = {}, width - 6
        for key, size in COLUMNS:
            middles[key] = edge - size / 2
            edge -= size
        return middles, edge


class _TeamHeading(_TableRow):
    """A team's name and result, with the captions of the columns."""

    def __init__(self, parent, palette, title, won, wealth_name):
        super().__init__(parent, palette, 34)
        self._title, self._won = title, won
        self._captions = {
            "score": "Score",
            "kda": "K / D / A",
            "damage": "Damage",
            "wealth": wealth_name,
        }

    def draw(self, width):
        middle, font = 19, _font(8, "bold")
        end = self.text(8, middle, self._title, self.palette.accent_light, _font(11, "bold"))
        word = result_text(self._won)
        # Measure the word first, then put its colour behind it.
        item = self.create_text(end + 19, middle, text=word, anchor="w", font=font)
        size = (self.bbox(item)[2] - end - 19 + 14, 16)
        self.delete(item)
        self.picture(theme.rounded_image(size, 8, theme.result_colour(self._won)), end + 12, middle)
        self.text(end + 19, middle, word, theme.DARK_INK, font)
        for key, x in self.columns(width)[0].items():
            self.text(x, middle, self._captions[key], self.palette.ink_2, _font(9), "center")


class _PlayerLine(_TableRow):
    """One player: place, picture, hero or champion, name, medal and numbers."""

    def __init__(self, parent, palette, player, names_known, photo):
        super().__init__(parent, palette, max(photo.height() + 8, 46))
        self._player, self._photo = player, photo
        self._texts = row_texts(player, names_known)

    def draw(self, width):
        p, player, texts, middle = self.palette, self._player, self._texts, self._height / 2
        if player.is_you:
            size = (width, self._height - 2)
            self.picture(theme.rounded_image(size, 10, p.raised, p.accent, 2), 0, middle)
        self.text(24, middle, texts["place"], theme.INK, _font(11, "bold"), "center")
        self.create_image(46, middle, image=self._photo, anchor="w")
        x = 46 + self._photo.width() + 12
        middles, room_end = self.columns(width)
        room = room_end - x - 6
        name_y = middle - 9 if texts["name"] or texts["about"] else middle
        name_font = _font(11, "bold")
        name_room = room - 48 if player.place == 1 else room  # leave space for the badge
        name = fit_text(player.character, name_font, name_room)
        end = self.text(x, name_y, name, theme.INK, name_font)
        if player.place == 1:
            self.picture(theme.rounded_image((36, 16), 8, p.accent), end + 8, name_y)
            self.text(end + 26, name_y, "MVP", theme.DARK_INK, _font(8, "bold"), "center")
        small = _font(9)
        # A long name is shortened, never the medal after it.
        name_room = room - tkfont.Font(font=small).measure(texts["about"])
        who = fit_text(texts["name"], small, name_room) + texts["about"]
        self.text(x, middle + 9, who, p.ink_2, small)
        self.text(
            middles["score"], middle, texts["score"], p.accent_light, _font(13, "bold"), "center"
        )
        ratio = texts["ratio"]
        kda_y = middle - 8 if ratio else middle
        self.text(middles["kda"], kda_y, texts["kda"], theme.INK, _font(10, "bold"), "center")
        self.text(middles["kda"], middle + 10, ratio, p.ink_2, _font(8), "center")
        for key in ("damage", "wealth"):
            self.text(middles[key], middle, texts[key], theme.INK, _font(10), "center")


class GameWindow(tk.Toplevel):
    """The screen of one game.

    ``game`` is ``(heading, details, won)``, known before loading. ``load()`` runs on a
    worker thread and returns ``(lobby, {picture address: (address, Pillow image)})``;
    ``describe(error)`` turns a failure into ``(message, next step)``.
    """

    def __init__(self, parent, palette, game, picture_size, load, describe):
        super().__init__(parent, bg=palette.page)
        self.palette = palette
        self._picture_size = picture_size
        self._cover = None
        heading, details, won = game
        self.title(f"{heading} · Sabre Tracker")
        x, y = parent.winfo_rootx() + 40, max(parent.winfo_rooty() - 40, 0)
        self.geometry(f"{SIZE[0]}x{SIZE[1]}+{x}+{y}")
        self.minsize(*MIN_SIZE)
        _GameHeader(self, palette, heading, details, won).pack(fill="x")
        self._body = tk.Frame(self, bg=palette.page, padx=20, pady=14)
        self._body.pack(fill="both", expand=True)
        self._backdrop = Backdrop(self._body, palette)
        self._show_message("Loading this game", "Reading everyone's numbers.", "loading")
        self.bind("<Escape>", lambda _: self.destroy())
        self.focus_set()

        def work():
            try:
                lobby, pictures = load()
            except Exception as e:
                if not isinstance(e, EXPECTED_ERRORS):
                    log.exception("Loading a game's details failed")
                call_on_main(self, self._show_message, *describe(e), "warning")
            else:
                call_on_main(self, self._show_lobby, lobby, pictures)

        threading.Thread(target=work, name="game details", daemon=True).start()

    def bring_to_front(self):
        """Show the window again when it is behind others or minimised."""
        self.deiconify()
        self.lift()
        self.focus_set()

    def _show_message(self, heading, text, kind):
        if not self.winfo_exists():
            return  # closed while loading
        if self._cover:
            self._cover.destroy()
        self._cover = MessageView(self._body, self.palette, heading, text, kind)
        self._cover.pack(fill="both", expand=True)

    def _show_lobby(self, lobby, pictures):
        if not self.winfo_exists():
            return  # closed while loading
        self._cover.destroy()
        self._cover = None
        body = self._body
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=3, minsize=TABLE_MIN_WIDTH)
        body.columnconfigure(1, weight=2, minsize=CHART_MIN_WIDTH)
        self._build_table(lobby, pictures).grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        titles = (
            ("damage", "Damage"),
            ("wealth", lobby.wealth_name),
            ("lead", "Team lead"),
            ("you", "You vs lobby"),
        )
        self._charts = charts.ChartPanel(body, self.palette, titles)
        self._charts.grid(row=0, column=1, sticky="nsew")
        self._charts.reset(self._chart_drawers(lobby))

    def _build_table(self, lobby, pictures):
        p = self.palette
        panel = RoundedPanel(self._body, p, inset=12)
        wealth = lobby.wealth_name.lower()
        about = f"Score is out of 10, from K/D/A, damage, takedowns and {wealth} in this game."
        notes = tk.Label(
            panel.inner,
            text="\n".join((about, *lobby.notes)),
            bg=p.surface,
            fg=p.ink_2,
            font=_font(9),
            justify="left",
            anchor="w",
        )
        notes.pack(side="bottom", fill="x", pady=(8, 0))
        table = ScrollList(panel.inner, p, p.surface)
        table.pack(fill="both", expand=True)
        names_known = any(player.name for player in lobby.players)
        for team, (_, won) in lobby.teams.items():
            title = team_title(lobby, team)
            _TeamHeading(table.inner, p, title, won, lobby.wealth_name).pack(fill="x")
            for player in lobby.team_players(team):
                url, image = pictures.get(player.icon_url, (None, None))
                photo = theme.photo_image(url, image, self._picture_size, p)
                _PlayerLine(table.inner, p, player, names_known, photo).pack(fill="x")
        for key, steps in (("<Up>", -1), ("<Down>", 1), ("<Prior>", -5), ("<Next>", 5)):
            # Only while nothing inside is focused: the table and the graph tabs have their own.
            self.bind(key, lambda e, s=steps: table.scroll(s) if e.widget is self else None)
        return panel

    def _chart_drawers(self, lobby):
        """Damage, gold or souls, the team lead, and you against everyone."""
        p, wealth = self.palette, lobby.wealth_name

        def bars(field, title, caption):
            def draw(page):
                names, values, style = player_bars(lobby, field, p)
                if not values:
                    self._charts.show_text(page, f"This game's data has no {title.lower()}.")
                    return
                charts.bar_chart(page, p, title, names, values, caption, style)

            return draw

        def lead(page):
            if not lobby.lead:
                self._charts.show_text(page, lobby.lead_missing)
                return
            team = "Your team" if lobby.you else lobby.teams[lobby.first_team][0]
            charts.lead_chart(page, p, f"{wealth}: team lead over time", lobby.lead, team)

        def you(page):
            names, percent, style = comparison_bars(lobby)
            if not names:
                self._charts.show_text(page, "Your numbers are not in this game's data.")
                return
            caption = "You as % of the lobby average (dashed line = 100%)"
            charts.bar_chart(page, p, "You against the lobby", names, percent, caption, style)

        return {
            "damage": bars("damage", "Damage per player", "Damage to enemy players"),
            "wealth": bars("wealth", f"{wealth} per player", f"{wealth} at the end"),
            "lead": lead,
            "you": you,
        }
