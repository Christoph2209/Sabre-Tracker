"""Charts: the matplotlib charts every page shares, in a game's colours, and their panel.

Results are always shown by marker shape as well as colour: a circle for a win, a triangle
for a loss, a square for a game with no result. ``results`` lists hold ``True``, ``False``
or ``None``, oldest game first.

Each chart draws itself in when it is opened: lines sweep in from the left and bars grow.
matplotlib loads after the window is up (``libraries``), so it is imported inside the
functions; ``ChartPanel`` calls them only once it is ready.
"""

import time
import tkinter as tk
from dataclasses import dataclass

from sabre_tracker import libraries
from sabre_tracker.libraries import LibraryError
from sabre_tracker.ui import theme
from sabre_tracker.ui.format import compact, format_duration
from sabre_tracker.ui.widgets import PillTabs, RoundedPanel, clear

RESULT_NAMES = {True: "Win", False: "Loss", None: "No result"}
RESULT_MARKERS = {True: "o", False: "v", None: "s"}
HOVER_DISTANCE = 24  # pixels
MAX_LABEL = 22
LEGEND_DROP = 38  # points from the plot down to the legend
DRAW_IN_SECONDS = 0.7
FRAME_MS = 20
WAIT_MS = 60  # between looks at whether matplotlib has loaded


# -------------------------------
# Drawing in
# -------------------------------
def eased(progress):
    """Fast, then slower: how far a movement is (0 to 1) at ``progress`` (0 to 1) in time."""
    progress = min(max(progress, 0.0), 1.0)
    return 1 - (1 - progress) ** 3


class _DrawIn:
    """Draws a chart's data in over time, on top of a saved picture of everything else.

    ``sweep`` artists appear from left to right, ``bars`` grow from zero and ``labels``
    appear when the bars are done. When it ends, every artist is as it was, so the final
    picture and the hover layer are the same as without it.
    """

    def __init__(self, canvas, ax, sweep=(), bars=(), labels=()):
        self.running = False
        self._canvas, self._ax = canvas, ax
        self._widget = canvas.get_tk_widget()
        self._sweep, self._bars, self._labels = list(sweep), list(bars), list(labels)
        self._clips = [(a, a.get_clip_box(), a.get_clip_on()) for a in self._sweep]
        self._widths = [(bar, bar.get_width()) for bar in self._bars]
        self._job = None
        self._began = None
        self._back = self._size = None
        canvas.mpl_connect("draw_event", self._drawn)
        self._widget.bind("<Destroy>", lambda _: self._cancel(), add="+")

    def start(self):
        """Begin at the next full draw, which leaves the data out."""
        self._cancel()
        self.running = True
        self._began = None
        for artist in (*self._sweep, *self._bars, *self._labels):
            artist.set_animated(True)

    def replay(self):
        """Go back to the empty chart now, then draw in again."""
        self.start()
        self._canvas.draw()

    def _cancel(self):
        if self._job is not None:
            self._widget.after_cancel(self._job)
            self._job = None

    def _drawn(self, _):
        """After each full draw (the first one, or a resize): keep it as the background."""
        if not self.running:
            return
        self._size = self._canvas.get_width_height()
        self._back = self._canvas.copy_from_bbox(self._ax.figure.bbox)
        if self._began is None:
            self._began = time.monotonic()
        self._paint()
        if self._job is None:
            self._job = self._widget.after(FRAME_MS, self._frame)

    def _frame(self):
        self._job = None
        if time.monotonic() - self._began >= DRAW_IN_SECONDS:
            self._finish()
            return
        # After a resize the saved picture has the wrong size until the full draw that follows.
        if self._size == self._canvas.get_width_height():
            self._canvas.restore_region(self._back)
            self._paint()
            self._canvas.blit(self._ax.figure.bbox)
        self._job = self._widget.after(FRAME_MS, self._frame)

    def _paint(self):
        from matplotlib.transforms import Bbox

        done = eased((time.monotonic() - self._began) / DRAW_IN_SECONDS)
        plot = self._ax.bbox
        # A little room on each side, so markers on the edges and above the plot are whole.
        left, right = plot.x0 - 12, plot.x1 + 12
        shown = Bbox.from_extents(left, plot.y0 - 12, left + (right - left) * done, plot.y1 + 24)
        for artist, clip_box, clip_on in self._clips:
            inside = shown if clip_box is None or not clip_on else Bbox.intersection(shown, plot)
            if inside is None:
                continue
            artist.set_clip_on(True)
            artist.set_clip_box(inside)
            self._ax.draw_artist(artist)
        for bar, width in self._widths:
            bar.set_width(width * done)
            self._ax.draw_artist(bar)

    def _finish(self):
        """Put every artist back exactly as it was and draw the whole chart once."""
        self.running = False
        self._back = None
        for artist, clip_box, clip_on in self._clips:
            artist.set_clip_box(clip_box)
            artist.set_clip_on(clip_on)
        for bar, width in self._widths:
            bar.set_width(width)
        for artist in (*self._sweep, *self._bars, *self._labels):
            artist.set_animated(False)
        self._canvas.draw_idle()


# -------------------------------
# Parts of a chart
# -------------------------------
def _new_figure(palette, title):
    from matplotlib.figure import Figure

    fig = Figure(figsize=(4.8, 4.4), dpi=100, facecolor=palette.surface)
    ax = fig.add_subplot(111)
    theme.style_axes(ax, title, palette)
    return fig, ax


def _show_figure(page, ax, palette, on_hover, **moving):
    """Put the chart on ``page`` and start drawing it in. Returns its canvas.

    ``on_hover(event)`` is not called while the chart is still drawing in.
    """
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

    fig = ax.figure
    clear(page)
    fig.set_layout_engine("tight")  # keeps labels inside when the window is resized
    canvas = FigureCanvasTkAgg(fig, master=page)
    widget = canvas.get_tk_widget()
    widget.configure(bg=palette.surface, highlightthickness=0)

    def fill_widget(_):
        # Rounding can make the picture one pixel too small, which leaves a row of the old
        # one showing; the extra 0.1 pixel keeps it at the widget's full size.
        width, height = widget.winfo_width(), widget.winfo_height()
        fig.set_size_inches((width + 0.1) / fig.dpi, (height + 0.1) / fig.dpi, forward=False)

    canvas.mpl_connect("resize_event", fill_widget)
    draw_in = _DrawIn(canvas, ax, **moving)
    page.draw_in = draw_in  # also keeps it alive: matplotlib holds only a weak reference
    draw_in.start()
    if on_hover:
        canvas.mpl_connect(
            "motion_notify_event", lambda event: None if draw_in.running else on_hover(event)
        )
    widget.pack(fill="both", expand=True)  # the first draw follows once it has its size
    return canvas


def _annotation(ax, palette):
    note = ax.annotate(
        "",
        xy=(0, 0),
        xytext=(12, 12),
        textcoords="offset points",
        bbox={"boxstyle": "round,pad=0.5", "fc": palette.raised, "ec": palette.border},
        color=theme.INK,
        fontsize=9,
        zorder=20,
    )
    note.set_visible(False)
    note.set_in_layout(False)
    return note


def _legend(ax, handles, palette):
    """The legend, a fixed distance below the plot so it clears the axis label."""
    from matplotlib.transforms import ScaledTranslation

    below = ScaledTranslation(0, -LEGEND_DROP / 72, ax.figure.dpi_scale_trans)
    ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0),
        bbox_transform=ax.transAxes + below,
        borderaxespad=0,
        ncol=6,
        columnspacing=0.9,
        handlelength=1.7,
        handletextpad=0.4,
        frameon=False,
        fontsize=8,
        labelcolor=palette.ink_2,
    )


def _result_marks(results):
    """Legend entries for the result markers in use."""
    from matplotlib.lines import Line2D

    shown = [True, False] + ([None] if None in results else [])
    return [
        Line2D(
            [],
            [],
            marker=RESULT_MARKERS[won],
            linestyle="",
            color=theme.result_colour(won),
            markersize=7,
            label=RESULT_NAMES[won],
        )
        for won in shown
    ]


def _game_axis(ax, count, palette):
    from matplotlib.ticker import MaxNLocator

    ax.set_xlim(0.5, count + 0.5)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
    ax.set_xlabel("Games, oldest → newest", color=palette.ink_2, fontsize=8, labelpad=6)


def _hide(note, canvas, *others):
    if note.get_visible():
        for artist in (note, *others):
            artist.set_visible(False)
        canvas.draw_idle()


# -------------------------------
# The charts
# -------------------------------
def kda_chart(page, palette, games, results, describe):
    """Kills, deaths and assists per game, with each result marked above the plot.

    ``games`` holds ``(kills, deaths, assists)`` per game (``None`` when missing).
    ``describe(index)`` gives the hover text for a game.
    """
    from matplotlib.ticker import MaxNLocator
    from matplotlib.transforms import blended_transform_factory

    _, ax = _new_figure(palette, "K/D/A per game")
    numbers = list(range(1, len(games) + 1))
    series = (("Kills", palette.kills, "-"), ("Deaths", palette.deaths, "--"))
    series += (("Assists", palette.assists, ":"),)
    moving = []
    for column, (label, colour, style) in enumerate(series):
        values = [float("nan") if g[column] is None else g[column] for g in games]
        moving += ax.plot(
            numbers,
            values,
            color=colour,
            linestyle=style,
            linewidth=2.2,
            marker="o",
            markersize=4,
            label=label,
            zorder=3,
        )
    handles = list(moving)
    top = blended_transform_factory(ax.transData, ax.transAxes)
    for won, marker in RESULT_MARKERS.items():
        xs = [n for n, result in zip(numbers, results, strict=True) if result is won]
        if xs:
            marks = ax.scatter(
                xs,
                [1.03] * len(xs),
                transform=top,
                marker=marker,
                s=42,
                c=theme.result_colour(won),
                clip_on=False,
                zorder=5,
            )
            moving.append(marks)
    peaks = [max((v or 0 for v in game), default=0) for game in games]
    ax.set_ylim(0, max(*peaks, 1) * 1.15)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=5))
    _game_axis(ax, len(games), palette)
    _legend(ax, [*handles, *_result_marks(results)], palette)
    note = _annotation(ax, palette)

    def on_hover(event):
        if event.inaxes != ax or event.xdata is None:
            _hide(note, canvas)
            return
        game = min(max(round(event.xdata), 1), len(games))
        note.xy = (game, peaks[game - 1])
        note.set_text(describe(game - 1))
        note.set_position((-160, 12) if game > len(games) * 0.6 else (12, 12))
        note.set_visible(True)
        canvas.draw_idle()

    canvas = _show_figure(page, ax, palette, on_hover, sweep=moving)


def trend_chart(page, palette, title, name, values, results, fmt):
    """One measure per game as a line with its average. Returns ``False`` with no values.

    Games without the value are left out. Hover shows the nearest game's number.
    """
    points = [
        (game, value, won)
        for game, (value, won) in enumerate(zip(values, results, strict=True), start=1)
        if value is not None
    ]
    if not points:
        return False

    from matplotlib.lines import Line2D
    from matplotlib.ticker import FuncFormatter

    numbers = [value for _, value, _ in points]
    average = sum(numbers) / len(numbers)
    _, ax = _new_figure(palette, title)
    xs = [game for game, _, _ in points]
    moving = ax.plot(xs, numbers, color=palette.line, linewidth=2.2, zorder=3)
    moving.append(
        ax.fill_between(xs, numbers, color=palette.line, alpha=0.12, linewidth=0, zorder=1)
    )
    for won, marker in RESULT_MARKERS.items():
        chosen = [(game, value) for game, value, result in points if result is won]
        if chosen:
            marks = ax.scatter(
                *zip(*chosen, strict=True),
                s=74,
                marker=marker,
                c=theme.result_colour(won),
                edgecolors=palette.surface,
                linewidths=2,
                zorder=5,
            )
            moving.append(marks)
    ax.axhline(average, color=palette.ink_2, linestyle=(0, (6, 4)), linewidth=1.5, zorder=2)
    ax.set_ylim(0, max(*numbers, average) * 1.15 or 1)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: fmt(value)))
    _game_axis(ax, len(values), palette)
    mean = Line2D([], [], color=palette.ink_2, linestyle="--", label=f"Average {fmt(average)}")
    _legend(ax, [mean, *_result_marks(results)], palette)
    ring = ax.scatter(
        [], [], s=220, facecolors="none", edgecolors=theme.INK, linewidths=1.5, zorder=6
    )
    ring.set_visible(False)
    note = _annotation(ax, palette)

    def distance(point, event):
        x, y = ax.transData.transform(point[:2])
        return ((x - event.x) ** 2 + (y - event.y) ** 2) ** 0.5

    def on_hover(event):
        nearest = min(points, key=lambda p: distance(p, event))
        if event.inaxes != ax or distance(nearest, event) > HOVER_DISTANCE:
            _hide(note, canvas, ring)
            return
        game, value, won = nearest
        ring.set_offsets([[game, value]])
        ring.set_visible(True)
        note.xy = (game, value)
        note.set_text(f"Game {game} · {RESULT_NAMES[won]}\n{name}: {fmt(value)}")
        note.set_position((-120, 12) if game > len(values) * 0.6 else (12, 12))
        note.set_visible(True)
        canvas.draw_idle()

    canvas = _show_figure(page, ax, palette, on_hover, sweep=moving)
    return True


@dataclass
class BarStyle:
    """The optional parts of a bar chart."""

    labels: list | None = None  # the text after each bar, in place of its value
    describe: object = None  # function(index) giving the hover text
    colours: list | None = None  # one colour per bar
    legend: tuple = ()  # (colour, name) pairs
    outlined: int | None = None  # the bar to outline
    gap_after: int | None = None  # leave a gap after this many bars
    reference: float | None = None  # a dashed line at this value


def bar_chart(page, palette, title, names, values, caption, style=None):
    """Horizontal bars, first name at the top."""
    from matplotlib.patches import Patch
    from matplotlib.ticker import MaxNLocator

    style = style or BarStyle()
    _, ax = _new_figure(palette, title)
    gap = style.gap_after if style.gap_after is not None else len(values)
    rows = [index + (0.6 if index >= gap else 0) for index in range(len(values))]
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=palette.grid, linewidth=1)
    ax.spines["bottom"].set_visible(False)
    bars = ax.barh(rows, values, height=0.62, color=style.colours or palette.line, zorder=3)
    texts = style.labels or [str(v) for v in values]
    labels = ax.bar_label(bars, labels=texts, padding=5, color=theme.INK, fontsize=8, zorder=5)
    if style.reference is not None:  # the dashed line stops behind the words
        for label in labels:
            label.set_bbox({"facecolor": palette.surface, "edgecolor": "none", "pad": 1.5})
    ax.set_yticks(rows)
    short = [n if len(n) <= MAX_LABEL else n[: MAX_LABEL - 1] + "…" for n in names]
    ax.set_yticklabels(short, color=theme.INK, fontsize=8)
    if style.outlined is not None:
        bars[style.outlined].set(edgecolor=theme.INK, linewidth=1.8)
        ax.get_yticklabels()[style.outlined].set_fontweight("bold")
    ax.set_ylim(max(rows[-1] + 0.6, 3.6), -0.6)  # a few bars stay slim
    longest = max(*values, style.reference or 0) or 1
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=5))
    ax.xaxis.set_major_formatter(lambda value, _: compact(value))
    ax.set_xlim(0, longest * (1.45 if style.labels else 1.15))
    ax.set_xlabel(caption, color=palette.ink_2, fontsize=8, labelpad=6)
    if style.reference is not None:
        ax.axvline(
            style.reference, color=palette.ink_2, linestyle=(0, (6, 4)), linewidth=1.5, zorder=4
        )
    if style.legend:
        _legend(ax, [Patch(color=colour, label=name) for colour, name in style.legend], palette)
    note = _annotation(ax, palette)

    def on_hover(event):
        hit = None
        if event.inaxes == ax:
            hit = next((i for i, bar in enumerate(bars) if bar.contains(event)[0]), None)
        if hit is None:
            _hide(note, canvas)
            return
        note.xy = (values[hit], rows[hit])
        note.set_text(style.describe(hit))
        note.set_position((-160, 10) if values[hit] > longest * 0.5 else (12, 10))
        note.set_visible(True)
        canvas.draw_idle()

    hover = on_hover if style.describe else None
    canvas = _show_figure(page, ax, palette, hover, bars=bars, labels=labels)


def lead_text(value):
    """A team lead in words: ``3,200 ahead``, ``3,200 behind`` or ``Level``."""
    if not value:
        return "Level"
    return f"{compact(abs(value))} {'ahead' if value > 0 else 'behind'}"


def lead_chart(page, palette, title, points, team):
    """How far ahead ``team`` was over time. ``points`` holds ``(seconds, lead)``."""
    from matplotlib.ticker import FuncFormatter, MaxNLocator

    _, ax = _new_figure(palette, title)
    minutes = [seconds / 60 for seconds, _ in points]
    leads = [lead for _, lead in points]
    moving = ax.plot(minutes, leads, color=palette.line, linewidth=2.2, zorder=3)
    for ahead, colour in ((True, theme.GOOD), (False, theme.BAD)):
        fill = ax.fill_between(
            minutes,
            leads,
            where=[(lead >= 0) if ahead else (lead <= 0) for lead in leads],
            interpolate=True,
            color=colour,
            alpha=0.28,
            linewidth=0,
            zorder=1,
        )
        moving.append(fill)
    ax.axhline(0, color=palette.ink_2, linewidth=1.2, zorder=2)
    # Room above and below for the words, which say what the two colours mean.
    limit = max(abs(lead) for lead in leads) * 1.35 or 1
    ax.set_ylim(-limit, limit)
    ax.set_xlim(minutes[0], max(minutes[-1], minutes[0] + 1))
    for y, align, word in ((0.97, "top", "ahead"), (0.03, "bottom", "behind")):
        ax.text(
            0.02,
            y,
            f"{team} {word}",
            transform=ax.transAxes,
            va=align,
            color=palette.ink_2,
            fontsize=8,
        )
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: compact(abs(value))))
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=8))
    ax.set_xlabel("Minutes", color=palette.ink_2, fontsize=8, labelpad=6)
    cursor = ax.axvline(0, color=palette.ink_2, linewidth=1, zorder=2)
    cursor.set_visible(False)
    note = _annotation(ax, palette)

    def on_hover(event):
        if event.inaxes != ax or event.xdata is None:
            _hide(note, canvas, cursor)
            return
        index = min(range(len(minutes)), key=lambda i: abs(minutes[i] - event.xdata))
        cursor.set_xdata([minutes[index]] * 2)
        cursor.set_visible(True)
        note.xy = (minutes[index], leads[index])
        note.set_text(f"{format_duration(points[index][0])}\n{lead_text(leads[index])}")
        note.set_position((-110, 12) if index > len(points) * 0.6 else (12, 12))
        note.set_visible(True)
        canvas.draw_idle()

    canvas = _show_figure(page, ax, palette, on_hover, sweep=moving)


# -------------------------------
# The panel with the chart tabs
# -------------------------------
class ChartPanel(RoundedPanel):
    """A panel with one page per chart. ``titles`` holds ``(key, title)`` pairs.

    A chart is drawn when its page is first opened, and draws itself in again every time
    the page is opened after that.
    """

    def __init__(self, parent, palette, titles):
        super().__init__(parent, palette, inset=12)
        self._drawers = {}
        self._pages = {}
        self._drawn = set()
        self._key = None
        self._job = None
        self._first = titles[0][0]
        self._tabs = PillTabs(self.inner, titles, self._show, palette, size=9, height=28)
        self._tabs.pack(anchor="w")
        self._area = tk.Frame(self.inner, bg=palette.surface)
        self._area.pack(fill="both", expand=True, pady=(6, 0))

    def reset(self, drawers):
        """Forget the old charts. ``drawers`` holds ``{key: function(page)}``."""
        self._cancel()
        clear(self._area)
        self._pages, self._drawn, self._key = {}, set(), None
        self._drawers = drawers
        self._tabs.select(self._tabs.selected or self._first)

    def show_text(self, page, text):
        """Show text in place of a chart."""
        clear(page)
        tk.Label(
            page,
            text=text,
            bg=self.palette.surface,
            fg=self.palette.ink_2,
            font=(theme.FONT, 10),
            wraplength=340,
        ).pack(expand=True)

    def destroy(self):
        """Stop waiting to draw, then remove the panel."""
        self._cancel()
        super().destroy()

    def _cancel(self):
        if self._job is not None:
            self.after_cancel(self._job)
            self._job = None

    def _show(self, key):
        if key == self._key:
            return
        self._key = key
        self._cancel()
        for page in self._pages.values():
            page.pack_forget()
        if key not in self._pages:
            self._pages[key] = tk.Frame(self._area, bg=self.palette.surface)
        page = self._pages[key]
        if key not in self._drawn:
            self.show_text(page, "Drawing chart…" if key in self._drawers else "No games")
            # Draw once the page has its size, so the chart is drawn only once.
            self._job = self.after(30, self._draw, key)
        elif getattr(page, "draw_in", None):
            page.draw_in.replay()
        page.pack(fill="both", expand=True)

    def _draw(self, key):
        """Draw a page's chart, or look again soon while matplotlib is still loading."""
        self._job = None
        if key not in self._drawers:
            return
        page = self._pages[key]
        try:
            ready = libraries.charts_ready()
        except LibraryError as e:
            self.show_text(page, f"{e.message}\n\n{e.next_step}")
            return  # not marked as drawn, so opening the page again tries again
        if not ready:
            self._job = self.after(WAIT_MS, self._draw, key)
            return
        self._drawn.add(key)
        self._drawers[key](page)
