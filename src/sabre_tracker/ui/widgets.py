"""Widgets: the drawn pieces all three tabs share, coloured by a game's ``Palette``.

tkinter has no rounded corners or glows, so each piece is a canvas showing a Pillow image
from ``theme`` with text on top. Everything here runs on the Tk main thread. Animations
use ``after``, stop when their widget is destroyed and always end on the final value.
"""

import logging
import time
import tkinter as tk
from collections import OrderedDict
from tkinter import font as tkfont
from tkinter import ttk

from PIL import ImageTk

from sabre_tracker.ui import theme
from sabre_tracker.ui.backdrop import backdrop_behind, fill_behind, paint_behind
from sabre_tracker.ui.format import count_up_values

log = logging.getLogger(__name__)

COUNT_UP_SECONDS = 0.7
COUNT_UP_STEPS = 30
FRAME_MS = 25
SPINNER_MS = 45
AVATAR_SIZE = (52, 52)
ROW_AVATAR_SIZE = (40, 40)
SHAPE_CACHE_SIZE = 48

_shape_cache = OrderedDict()  # key -> Tk image of a drawn background, newest last


def clear(frame):
    """Destroy every child widget of a frame."""
    for widget in frame.winfo_children():
        widget.destroy()


def call_on_main(widget, function, *args):
    """From a worker thread: call a function on the Tk main thread, unless Tk has closed."""
    try:
        widget.after(0, function, *args)
    except (RuntimeError, tk.TclError):
        log.info("The window closed before a result arrived")


def _shape(key, draw):
    """The Tk image for ``key``, drawn once. Cards of one size and result share an image."""
    if key in _shape_cache:
        _shape_cache.move_to_end(key)
        return _shape_cache[key]
    photo = ImageTk.PhotoImage(draw())
    _shape_cache[key] = photo
    if len(_shape_cache) > SHAPE_CACHE_SIZE:
        _shape_cache.popitem(last=False)  # widgets keep their own reference while in use
    return photo


def _font(size, weight="normal"):
    return (theme.FONT, size, weight)


def fit_text(text, font, width):
    """Shorten ``text`` with an ellipsis so it is at most ``width`` pixels wide."""
    measure = tkfont.Font(font=font).measure
    if measure(text) <= width:
        return text
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if measure(text[:middle].rstrip() + "…") <= width:
            low = middle
        else:
            high = middle - 1
    return text[:low].rstrip() + "…"


class ToolTip:
    """A small hover label for a widget, or for one ``item`` drawn on a canvas."""

    def __init__(self, widget, text, palette, item=None):
        self.widget = widget
        self.text = text
        self.palette = palette
        self.window = None
        if item is None:
            widget.bind("<Enter>", self.show, add="+")
            widget.bind("<Leave>", self.hide, add="+")
        else:
            widget.tag_bind(item, "<Enter>", self.show, add="+")
            widget.tag_bind(item, "<Leave>", self.hide, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    def show(self, event):
        """Show the tooltip next to the pointer."""
        self.hide()
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        self.window.wm_geometry(f"+{event.x_root + 12}+{event.y_root + 16}")
        tk.Label(
            self.window,
            text=self.text,
            bg=self.palette.raised,
            fg=theme.INK,
            font=_font(9),
            padx=8,
            pady=4,
            highlightthickness=1,
            highlightbackground=self.palette.border,
        ).pack()

    def hide(self, event=None):
        """Hide the tooltip if it is showing."""
        if self.window:
            self.window.destroy()
            self.window = None


# -------------------------------
# Buttons and the search header
# -------------------------------
class RoundedButton(tk.Canvas):
    """A rounded button with a hover and a focus look. Enter and Space press it.

    A ``primary`` or selected button has the bright gradient; others are quiet.
    """

    def __init__(self, parent, text, command, palette, *, primary=False, size=10, height=36):
        self.palette = palette
        self._text = text
        self._command = command
        self._primary = primary
        self._font = _font(size, "bold")
        width = tkfont.Font(font=self._font).measure(text) + 2 * max(size + 4, 14)
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent.cget("bg"),
            highlightthickness=0,
            takefocus=1,
            cursor="hand2",
        )
        self._size = (width, height)
        self._backdrop = None
        self._hover = False
        self._focused = False
        self._enabled = True
        self._photos = ()
        for event, name, value in (
            ("<Enter>", "_hover", True),
            ("<Leave>", "_hover", False),
            ("<FocusIn>", "_focused", True),
            ("<FocusOut>", "_focused", False),
        ):
            self.bind(event, lambda _, n=name, v=value: self._set(n, v))
        self.bind("<ButtonRelease-1>", self._released)
        self.bind("<Return>", self._press)
        self.bind("<space>", self._press)
        self._draw()

    def _set(self, name, value):
        if getattr(self, name) != value:
            setattr(self, name, value)
            self._draw()

    def set_backdrop(self, image):
        """Use a picture of what is behind the button, so its corners blend into it."""
        self._backdrop = ImageTk.PhotoImage(image)
        self._draw()

    def set_palette(self, palette, background):
        """Change to another game's colours."""
        self.palette = palette
        self.config(bg=background)
        self._draw()

    def set_text(self, text):
        """Change the label; the button keeps its width."""
        self._set("_text", text)

    def set_primary(self, primary):
        """Switch between the bright and the quiet look."""
        self._set("_primary", primary)

    def set_enabled(self, enabled):
        """A disabled button is quiet and ignores presses."""
        self.config(cursor="hand2" if enabled else "arrow")
        self._set("_enabled", enabled)

    def _released(self, event):
        width, height = self._size
        if 0 <= event.x < width and 0 <= event.y < height:
            self._press()

    def _press(self, event=None):
        if self._enabled:
            self._command()
        return "break"

    def _draw(self):
        p = self.palette
        lit = self._hover and self._enabled
        if self._primary and self._enabled:
            top, bottom = p.accent_light, p.accent
            fill = (theme.mix(top, "#ffffff", 0.45), top) if lit else (top, bottom)
            ink = theme.DARK_INK
            ring = "#ffffff"
        else:
            fill = theme.mix(p.raised, p.border, 0.6) if lit else p.raised
            ink = theme.INK if self._enabled else p.ink_2
            ring = p.accent
        outline = ring if self._focused else None
        key = ("button", self._size, fill, outline)
        shape = _shape(
            key,
            lambda: theme.rounded_image(self._size, self._size[1] // 2 - 4, fill, outline, 2),
        )
        self._photos = (shape, self._backdrop)
        self.delete("all")
        if self._backdrop:
            self.create_image(0, 0, image=self._backdrop, anchor="nw")
        self.create_image(0, 0, image=shape, anchor="nw")
        middle = (self._size[0] / 2, self._size[1] / 2)
        self.create_text(*middle, text=self._text, fill=ink, font=self._font)


class PillTabs(tk.Frame):
    """A row of rounded buttons where one is selected, used for games and chart pages."""

    def __init__(self, parent, tabs, on_select, palette, size=10, height=34):
        super().__init__(parent, bg=parent.cget("bg"))
        self._on_select = on_select
        self.selected = None
        self._buttons = {}
        for key, title in tabs:
            button = RoundedButton(
                self, title, lambda k=key: self.select(k), palette, size=size, height=height
            )
            button.pack(side="left", padx=(0, 6))
            button.bind("<Left>", lambda _, k=key: self._step(k, -1))
            button.bind("<Right>", lambda _, k=key: self._step(k, 1))
            self._buttons[key] = button

    def _step(self, key, step):
        """Arrow keys: select and focus the neighbouring tab."""
        keys = list(self._buttons)
        target = keys[(keys.index(key) + step) % len(keys)]
        self._buttons[target].focus_set()
        self.select(target)

    def set_palette(self, palette, background):
        """Change to another game's colours."""
        self.config(bg=background)
        for button in self._buttons.values():
            button.set_palette(palette, background)

    def select(self, key):
        """Select a tab and tell the owner."""
        self.selected = key
        for name, button in self._buttons.items():
            button.set_primary(name == key)
        self._on_select(key)


class PlaceholderEntry(tk.Entry):
    """A flat text box that shows hint text while it is empty.

    ``edited`` turns true once the person changes the text the app put in.
    """

    def __init__(self, parent, placeholder, palette):
        self._text = tk.StringVar(parent)
        self._own_change = False
        self.edited = False
        self._palette = palette
        self.placeholder = placeholder
        self.showing_placeholder = False
        super().__init__(
            parent,
            textvariable=self._text,
            bg=palette.raised,
            fg=theme.INK,
            insertbackground=theme.INK,
            selectbackground=palette.accent,
            selectforeground=theme.DARK_INK,
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=_font(11),
        )
        self._text.trace_add("write", self._changed)
        self.bind("<FocusIn>", self._clear_hint, add="+")
        self.bind("<FocusOut>", self._restore_hint, add="+")
        self._restore_hint()

    def _changed(self, *_):
        if not self._own_change:
            self.edited = True

    def _put(self, text, hint=False):
        self._own_change = True
        self._text.set(text)
        self._own_change = False
        self.showing_placeholder = hint
        self.config(fg=self._palette.ink_2 if hint else theme.INK)

    def _clear_hint(self, _=None):
        if self.showing_placeholder:
            self._put("")

    def _restore_hint(self, _=None):
        if not self.get():
            self._put(self.placeholder, hint=True)

    def set_value(self, text):
        """Replace the box's text and count it as not edited."""
        self._put(text)
        self.edited = False

    def value(self):
        """The typed text, or an empty string while the hint is showing."""
        return "" if self.showing_placeholder else self.get().strip()


class SearchHeader(tk.Canvas):
    """A tab's gradient header: the game's name, rounded search boxes and the button.

    ``fields`` is a list of ``(key, caption, hint, width)``. The Games box comes after them.
    """

    HEIGHT = 88
    FIELD_TOP = 34
    FIELD_HEIGHT = 36

    def __init__(self, parent, title, tagline, fields, games, command, palette):
        super().__init__(parent, height=self.HEIGHT, bg=palette.header[1], highlightthickness=0)
        self.palette = palette
        self._title, self._tagline = title, tagline
        self._command = command
        self._photos = {}
        self._fields = []  # (caption, widget, width), left to right
        self.entries = {}
        for key, caption, hint, width in fields:
            entry = PlaceholderEntry(self, hint, palette)
            self.entries[key] = entry
            self._fields.append((caption, entry, width))
        low, high, start = games
        self.count_box = tk.Spinbox(
            self,
            from_=low,
            to=high,
            bg=palette.raised,
            fg=theme.INK,
            insertbackground=theme.INK,
            buttonbackground=palette.border,
            buttonuprelief="flat",
            buttondownrelief="flat",
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=_font(11),
            justify="center",
        )
        self.count_box.delete(0, "end")
        self.count_box.insert(0, str(start))
        self._fields.append(("Games", self.count_box, 76))
        self.button = RoundedButton(self, "Searching…", command, palette, primary=True, size=11)
        self.button.set_text("Search")
        for _, widget, _ in self._fields:
            widget.bind("<Return>", lambda _: command())
            widget.bind("<FocusIn>", lambda _: self._draw_fields(), add="+")
            widget.bind("<FocusOut>", lambda _: self.after_idle(self._draw_fields), add="+")
        self._drawn_width = 0
        self.bind("<Configure>", self._resized)

    def set_busy(self, busy):
        """Show that a search is running and stop a second one from starting."""
        self.button.set_text("Searching…" if busy else "Search")
        self.button.set_enabled(not busy)

    def _resized(self, event):
        if event.width != self._drawn_width:
            self._drawn_width = event.width
            self._draw(event.width)

    def _draw(self, width):
        image = theme.header_image((width, self.HEIGHT), self.palette)
        self._photos["back"] = ImageTk.PhotoImage(image)
        self.delete("all")
        self.create_image(0, 0, image=self._photos["back"], anchor="nw")
        self.create_text(
            24, 32, text=self._title, anchor="w", fill=theme.INK, font=_font(20, "bold")
        )
        self.create_text(25, 60, text=self._tagline, anchor="w", fill=theme.INK, font=_font(9))

        button_width = self.button.winfo_reqwidth()
        x = width - 24 - button_width
        self.create_window(x, self.FIELD_TOP, window=self.button, anchor="nw")
        box = (x, self.FIELD_TOP, x + button_width, self.FIELD_TOP + self.FIELD_HEIGHT)
        self.button.set_backdrop(image.crop(box))
        self._places = []
        for caption, widget, field_width in reversed(self._fields):
            x -= field_width + 12
            self._places.append((widget, x, field_width))
            self.create_text(
                x + 4, 19, text=caption, anchor="w", fill=theme.INK, font=_font(9, "bold")
            )
            self.create_window(
                x + 12,
                self.FIELD_TOP + self.FIELD_HEIGHT / 2,
                window=widget,
                anchor="w",
                width=field_width - 24,
            )
        self._draw_fields()

    def _draw_fields(self):
        """Draw the rounded box behind each field; the focused one has a bright ring."""
        if not self._drawn_width:
            return
        self.delete("field")
        focused = self.focus_get()
        for widget, x, width in self._places:
            outline = self.palette.accent if widget is focused else self.palette.border
            size = (width, self.FIELD_HEIGHT)
            photo = _shape(
                ("field", size, self.palette.key, outline),
                lambda s=size, o=outline: theme.rounded_image(s, 12, self.palette.raised, o, 2),
            )
            self._photos[widget] = photo
            self.create_image(x, self.FIELD_TOP, image=photo, anchor="nw", tags="field")


# -------------------------------
# Panels, messages and loading
# -------------------------------
class RoundedPanel(tk.Canvas):
    """A rounded panel; put widgets in ``inner``."""

    def __init__(self, parent, palette, inset=14):
        super().__init__(parent, bg=palette.page, highlightthickness=0, width=10, height=10)
        self.palette = palette
        self._inset = inset
        self._photo = None
        self.inner = tk.Frame(self, bg=palette.surface)
        self._window = self.create_window(inset, inset, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._resized)

    def _resized(self, event):
        size = (max(event.width, 60), max(event.height, 60))
        self._photo = ImageTk.PhotoImage(theme.panel_image(size, self.palette))
        self.delete("panel")
        self.create_image(0, 0, image=self._photo, anchor="nw", tags="panel")
        paint_behind(self)
        inside = 2 * self._inset
        self.itemconfigure(self._window, width=size[0] - inside, height=size[1] - inside)


class MessageView(tk.Canvas):
    """A centred picture, heading and text: the start page, an error, or a loading ring."""

    def __init__(self, parent, palette, heading, text, kind="search"):
        super().__init__(parent, bg=palette.page, highlightthickness=0, width=10, height=10)
        self.palette = palette
        self._heading, self._text = heading, text
        self._frames = ()
        self._job = None
        if kind == "loading":
            self._frames = _spinner(palette)
            self._photo = self._frames[0]
            self._turn(0)
        else:
            self._photo = ImageTk.PhotoImage(theme.emblem_image(palette, kind))
        self.bind("<Configure>", lambda e: self._draw(e.width, e.height))

    def _draw(self, width, height):
        self.delete("all")
        paint_behind(self)
        middle = width / 2
        self.create_image(middle, 0, image=self._photo, anchor="n", tags=("message", "picture"))
        lines = (
            (self._heading, theme.INK, _font(16, "bold"), 760, 14),
            (self._text, self.palette.ink_2, _font(11), 680, 6),
        )
        y = self._photo.height()
        for text, colour, font, wrap, gap in lines:
            item = self.create_text(
                middle, y + gap, text=text, anchor="n", fill=colour, font=font,
                width=min(wrap, max(width - 40, 100)), justify="center", tags="message",
            )  # fmt: skip
            y = self.bbox(item)[3]
        self.move("message", 0, max(height * 0.44 - y / 2, 10))

    def _turn(self, index):
        self._photo = self._frames[index]
        self.itemconfigure("picture", image=self._photo)
        self._job = self.after(SPINNER_MS, self._turn, (index + 1) % len(self._frames))

    def destroy(self):
        """Stop the ring, then remove the view."""
        if self._job:
            self.after_cancel(self._job)
        super().destroy()


_spinners = {}


def _spinner(palette):
    """The loading ring's frames as Tk images, drawn once per game."""
    if palette.key not in _spinners:
        images = theme.spinner_images(palette)
        _spinners[palette.key] = [ImageTk.PhotoImage(image) for image in images]
    return _spinners[palette.key]


# -------------------------------
# Scrolling
# -------------------------------
def _route_wheel(event):
    """Send the mouse wheel to the scrolling list under the pointer, if there is one.

    Looking under the pointer each time means no enter or leave event can switch the wheel
    off by mistake, for example when crossing the gap beside the scrollbar.
    """
    try:
        widget = event.widget.winfo_containing(event.x_root, event.y_root)
    except (AttributeError, KeyError, tk.TclError):
        return  # the pointer is over a window tkinter does not know
    while widget is not None:
        if isinstance(widget, ScrollList):
            widget.scroll(-event.delta / 120)
            return
        widget = widget.master


class ScrollList(tk.Frame):
    """A scrolling column; put widgets in ``inner``. Works with the wheel and the keyboard."""

    UNIT = 40  # pixels per wheel step

    def __init__(self, parent, palette, background=None):
        background = background or palette.page
        super().__init__(parent, bg=background)
        self.canvas = tk.Canvas(
            self,
            bg=background,
            highlightthickness=1,
            highlightbackground=background,
            highlightcolor=palette.accent,
            takefocus=1,
            yscrollincrement=self.UNIT // 2,
            width=10,
            height=10,
        )
        bar = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview, style=theme.scrollbar_style(palette)
        )
        # On a page with a pattern, the pattern stays still while the rows move over it.
        self._backdrop = backdrop_behind(parent) if background == palette.page else None

        def scrolled(first, last):
            bar.set(first, last)
            if self._backdrop:
                self._backdrop.schedule()

        self.canvas.configure(yscrollcommand=scrolled)
        bar.pack(side="right", fill="y", padx=(8, 0))
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=background)
        window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=(0, 0, e.width, e.height)),
        )
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        if self._backdrop:
            self._backdrop.fill(self)
            self._backdrop.attach(self.canvas)
        for key, steps in (("<Up>", -1), ("<Down>", 1), ("<Prior>", -5), ("<Next>", 5)):
            self.canvas.bind(key, lambda _, s=steps: self.scroll(s))
        self.canvas.bind("<Button-1>", lambda _: self.canvas.focus_set())

        def outline(_):
            # Tk also counts the list as focused while a card in it is; the card shows that.
            focused = self.canvas.focus_displayof() is self.canvas
            self.canvas.configure(highlightcolor=palette.accent if focused else background)

        self.canvas.bind("<FocusIn>", outline)
        self.canvas.bind("<FocusOut>", outline)
        self.bind_all("<MouseWheel>", _route_wheel)

    def scroll(self, steps):
        """Scroll by wheel steps; does nothing when everything already fits."""
        if self.canvas.yview() != (0.0, 1.0):
            self.canvas.yview_scroll(round(steps * 2), "units")

    def to_top(self):
        """Go back to the first row."""
        self.canvas.yview_moveto(0)

    def show(self, widget):
        """Scroll just far enough to see all of a row in ``inner``."""
        total = max(self.inner.winfo_height(), 1)
        top, bottom = widget.winfo_y(), widget.winfo_y() + widget.winfo_height()
        view_top = self.canvas.canvasy(0)
        view_height = self.canvas.winfo_height()
        if top < view_top:
            self.canvas.yview_moveto(top / total)
        elif bottom > view_top + view_height:
            # Round up to a whole scroll step so the row's lower edge is not cut off.
            unit = self.UNIT // 2
            target = -(-(bottom - view_height) // unit) * unit
            self.canvas.yview_moveto(target / total)


# -------------------------------
# Banner and tiles
# -------------------------------
class PlayerBanner(tk.Canvas):
    """The player's picture, name, what is shown, and their current streak."""

    HEIGHT = 74

    def __init__(self, parent, palette):
        super().__init__(parent, height=self.HEIGHT, bg=palette.page, highlightthickness=0)
        self.palette = palette
        self._content = None
        self._photos = ()
        self.bind("<Configure>", lambda e: self._draw(e.width))

    def show(self, name, detail, streak, won, avatar=None):
        """Show a player. ``avatar`` is a Tk image, or ``None`` to leave the picture out."""
        self._content = (name, detail, streak, won, avatar)
        self._draw(self.winfo_width())

    def _draw(self, width):
        self.delete("all")
        if self._content is None or width < 100:
            return
        name, detail, streak, won, avatar = self._content
        paint_behind(self)
        size = (width, self.HEIGHT)
        back = ImageTk.PhotoImage(theme.banner_image(size, self.palette, won))
        self._photos = (back, avatar)
        self.create_image(0, 0, image=back, anchor="nw")
        x = 18
        if avatar is not None:
            self.create_image(12, self.HEIGHT / 2, image=avatar, anchor="w")
            x = 12 + AVATAR_SIZE[0] + 14
        streak_font = _font(14, "bold")
        streak_width = tkfont.Font(font=streak_font).measure(streak)
        right = width - 22
        self.create_text(right, 27, text=streak, anchor="e", fill=theme.INK, font=streak_font)
        self.create_text(
            right, 51, text="Current streak", anchor="e", fill=self.palette.ink_2, font=_font(9)
        )
        mark = right - streak_width - 14
        colour = theme.result_colour(won)
        if won is None:
            self.create_rectangle(mark - 5, 22, mark + 5, 32, fill=colour, width=0)
        else:  # up for wins, down for losses, so colour is not the only sign
            tip, base = (20, 33) if won else (34, 21)
            self.create_polygon(mark, tip, mark + 7, base, mark - 7, base, fill=colour, width=0)
        room = mark - 24 - x
        name_font = _font(17, "bold")
        shown = fit_text(name, name_font, room)
        self.create_text(x, 27, text=shown, anchor="w", fill=theme.INK, font=name_font)
        self.create_text(x, 52, text=detail, anchor="w", fill=self.palette.ink_2, font=_font(9))


class StatTile(tk.Canvas):
    """One summary number that counts up, with a title, a detail line and maybe a bar.

    ``value`` is a number shown with ``fmt``, or plain text. ``bar`` is ``(wins, losses)``.
    """

    HEIGHT = 106

    def __init__(self, parent, palette, title, value, detail, fmt=str, bar=None, animate=True):
        super().__init__(
            parent, width=10, height=self.HEIGHT, bg=palette.page, highlightthickness=0
        )
        self.palette = palette
        self._title, self._detail, self._fmt, self._bar = title, detail, fmt, bar
        self._final = value
        self._shown = value
        self._photo = None
        self._job = None
        self.bind("<Configure>", lambda e: self._draw(e.width))
        if animate and isinstance(value, int | float) and value:
            self._values = count_up_values(value, COUNT_UP_STEPS)
            self._shown = value * 0
            self._started = time.monotonic()
            self._job = self.after(FRAME_MS, self._count)

    def _count(self):
        """Show the value that belongs to the time passed, so a slow moment skips ahead."""
        passed = (time.monotonic() - self._started) / COUNT_UP_SECONDS
        index = min(int(passed * COUNT_UP_STEPS), COUNT_UP_STEPS - 1)
        self._shown = self._values[index]
        done = index == COUNT_UP_STEPS - 1
        self._job = None if done else self.after(FRAME_MS, self._count)
        self.itemconfigure("value", text=self._value_text())

    def destroy(self):
        """Stop counting, then remove the tile."""
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        super().destroy()

    def _value_text(self):
        if isinstance(self._final, str):
            return self._final
        return self._fmt(self._shown)

    def _draw(self, width):
        self.delete("all")
        if width < 60:
            return
        paint_behind(self)
        p, room = self.palette, width - 32
        size = (width, self.HEIGHT)
        self._photo = _shape(("tile", p.key, size), lambda: theme.panel_image(size, p))
        self.create_image(0, 0, image=self._photo, anchor="nw")
        self.create_text(16, 18, text=self._title, anchor="w", fill=p.ink_2, font=_font(9))
        value_font = _font(20, "bold")
        text = self._value_text()
        if isinstance(self._final, str):
            text = fit_text(text, value_font, room)
        colour = p.accent_light
        self.create_text(15, 45, text=text, anchor="w", fill=colour, font=value_font, tags="value")
        detail = fit_text(self._detail, _font(9), room)
        self.create_text(16, 72, text=detail, anchor="w", fill=p.ink_2, font=_font(9))
        if self._bar:
            self._draw_bar(room)

    def _draw_bar(self, width):
        """Wins and losses side by side, marked "W" and "L" so colour is not the only cue."""
        wins, losses = self._bar
        total = wins + losses
        if not total:
            return
        top, bottom, split = 84, 97, 16 + round(width * wins / total)
        parts = ((wins, 16, split, theme.GOOD, "W"), (losses, split, 16 + width, theme.BAD, "L"))
        for count, left, right, colour, letter in parts:
            if not count:
                continue
            self.create_rectangle(left, top, right, bottom, fill=colour, width=0)
            if right - left >= 14:
                x, anchor = (left + 5, "w") if letter == "W" else (right - 5, "e")
                self.create_text(
                    x, 90, text=letter, anchor=anchor, fill=theme.DARK_INK, font=_font(7, "bold")
                )


# -------------------------------
# Match cards
# -------------------------------
class MatchCard(tk.Canvas):
    """One game: large art, name, result, details, numbers and item icons, with a glow.

    ``columns`` holds ``(large text, small text, width)`` from left to right. ``icons`` is a
    list of ``(Tk image, tooltip or None)``; ``note`` is shown in their place. ``command``
    runs when the card is clicked, or when Enter or Space is pressed on it.
    """

    def __init__(
        self,
        parent,
        palette,
        won,
        result,
        name,
        art,
        lines,
        columns,
        icons=(),
        note=None,
        command=None,
    ):
        self._lines = [line for line in lines if line]
        self._strip = bool(icons or note)
        self._art_height = art.height()
        text_height = 26 + 18 * len(self._lines) + (32 if self._strip else 0)
        body = max(self._art_height, text_height) + 20
        self._height = body + 2 * theme.CARD_MARGIN
        super().__init__(
            parent, width=10, height=self._height, bg=palette.page, highlightthickness=0
        )
        self.palette = palette
        self._won, self._result, self._name = won, result, name
        self._art, self._columns = art, columns
        self._icons, self._note = icons, note
        self._text_top = (self._height - text_height) / 2
        self._hover = False
        self._width = 0
        self._photo = None
        self._tips = []
        self.bind("<Configure>", self._resized)
        self.bind("<Enter>", lambda _: self._set_hover(True))
        self.bind("<Leave>", lambda _: self._set_hover(False))
        self._command = command
        self._focused = False
        if command:
            self.config(takefocus=1, cursor="hand2")
            self.bind("<ButtonRelease-1>", self._released)
            self.bind("<Return>", self._press)
            self.bind("<space>", self._press)
            self.bind("<FocusIn>", lambda _: self._set_focus(True))
            self.bind("<FocusOut>", lambda _: self._set_focus(False))

    def _released(self, event):
        """A click counts when the button is let go on the card."""
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self._height:
            self.focus_set()
            self._press()

    def _press(self, _=None):
        self._command()
        return "break"

    def _set_focus(self, focused):
        """Show the ring, and scroll the card into view for someone using the keyboard."""
        self._focused = focused
        self._draw_ring()
        if focused:
            parent = self.master
            while parent is not None and not isinstance(parent, ScrollList):
                parent = parent.master
            if parent is not None:
                parent.show(self)

    def _draw_ring(self):
        self.delete("ring")
        if self._focused and self._width:
            margin = theme.CARD_MARGIN
            size = (self._width - 2 * margin, self._height - 2 * margin)
            colour = self.palette.accent
            self._ring = _shape(("ring", size, colour), lambda: theme.ring_image(size, colour))
            self.create_image(margin, margin, image=self._ring, anchor="nw", tags="ring")

    def _background(self):
        size = (self._width, self._height)
        key = ("card", self.palette.key, size, self._won, self._hover)
        return _shape(key, lambda: theme.card_image(size, self.palette, self._won, self._hover))

    def _set_hover(self, hover):
        if self._width and hover != self._hover:
            self._hover = hover
            self._photo = self._background()
            self.itemconfigure("back", image=self._photo)

    def _resized(self, event):
        if event.width != self._width and event.width > 200:
            self._width = event.width
            self._draw()

    def _draw(self):
        for tip in self._tips:
            tip.hide()
        self.delete("all")
        paint_behind(self)
        p = self.palette
        self._photo = self._background()
        self.create_image(0, 0, image=self._photo, anchor="nw", tags="back")
        left = theme.CARD_MARGIN + theme.CARD_STRIPE + 12
        art = self.create_image(left, self._height / 2, image=self._art, anchor="w")
        x = left + self._art.width() + 16

        edge = self._width - theme.CARD_MARGIN - 16
        top = self._height / 2 if not self._strip else self._text_top + 23
        for large, small, width in reversed(self._columns):
            middle = edge - width / 2
            self.create_text(middle, top - 10, text=large, fill=theme.INK, font=_font(13, "bold"))
            self.create_text(middle, top + 12, text=small, fill=p.ink_2, font=_font(9))
            edge -= width

        room = edge - x - 8
        y = self._text_top + 12
        name_font = _font(13, "bold")
        name = fit_text(self._name, name_font, room)
        self.create_text(x, y, text=name, anchor="w", fill=theme.INK, font=name_font)
        y += 23
        indent = self._draw_result(x, y)
        for line in self._lines:
            shown = fit_text(line, _font(9), room - indent)
            self.create_text(x + indent, y, text=shown, anchor="w", fill=p.ink_2, font=_font(9))
            indent = 0
            y += 18
        self._tips = [ToolTip(self, self._name, p, art)]
        y += 9
        if self._note:
            self.create_text(x, y, text=self._note, anchor="w", fill=p.ink_2, font=_font(9))
        self._draw_icons(x, y, self._width - theme.CARD_MARGIN - 12 - x)
        self._draw_ring()

    def _draw_result(self, x, y):
        """The word "Win", "Loss" or "No result" on its colour. Returns the width it takes."""
        font, colour = _font(8, "bold"), theme.result_colour(self._won)
        width = tkfont.Font(font=font).measure(self._result) + 14
        self._pill = _shape(
            ("pill", width, colour), lambda: theme.rounded_image((width, 16), 8, colour)
        )
        self.create_image(x, y, image=self._pill, anchor="w")
        self.create_text(x + width / 2, y, text=self._result, fill=theme.DARK_INK, font=font)
        return width + 8

    def _draw_icons(self, x, y, room):
        """The item icons; when they do not all fit, "+3" stands for the rest."""
        if not self._icons:
            return
        step = self._icons[0][0].width() + 4
        shown = self._icons
        if len(shown) * step > room:
            shown = shown[: max(int((room - 30) // step), 0)]
        for photo, tip in shown:
            item = self.create_image(x, y, image=photo, anchor="w")
            if tip:
                self._tips.append(ToolTip(self, tip, self.palette, item))
            x += step
        rest = [tip for _, tip in self._icons[len(shown) :] if tip]
        if rest:
            more = self.create_text(
                x + 2, y, text=f"+{len(rest)}", anchor="w", fill=theme.INK, font=_font(9, "bold")
            )
            self._tips.append(ToolTip(self, "\n".join(rest), self.palette, more))


# -------------------------------
# Choosing a player
# -------------------------------
class _PlayerRow(tk.Canvas):
    """One player in the list: picture, name, activity and account ID."""

    HEIGHT = 58

    def __init__(self, parent, palette, player, choose, point):
        super().__init__(
            parent,
            width=10,
            height=self.HEIGHT,
            bg=palette.surface,
            highlightthickness=0,
            cursor="hand2",
        )
        self.palette = palette
        self._player = player
        self._picture = theme.photo_image(None, None, ROW_AVATAR_SIZE, palette, "person")
        self._selected = False
        self.bind("<Configure>", lambda _: self._draw())
        self.bind("<Motion>", lambda _: point())
        self.bind("<ButtonRelease-1>", lambda _: choose())

    def set_selected(self, selected):
        """Mark or unmark the row."""
        if selected != self._selected:
            self._selected = selected
            self._draw()

    def set_picture(self, photo):
        """Swap the stand-in for the player's own picture."""
        self._picture = photo
        self._draw()

    def _draw(self):
        width = self.winfo_width()
        self.delete("all")
        if width < 100:
            return
        p, size = self.palette, (width, self.HEIGHT - 4)
        if self._selected:
            self._back = _shape(
                ("row", p.key, size), lambda: theme.rounded_image(size, 12, p.raised, p.accent, 2)
            )
            self.create_image(0, 2, image=self._back, anchor="nw")
        middle = self.HEIGHT / 2
        self.create_image(10, middle, image=self._picture, anchor="w")
        number = f"ID {self._player.account_id}"
        self.create_text(width - 16, middle, text=number, anchor="e", fill=p.ink_2, font=_font(9))
        room = width - 64 - 32 - tkfont.Font(font=_font(9)).measure(number)
        name_font = _font(12, "bold")
        name = fit_text(self._player.name, name_font, room)
        name_y = middle - 9 if self._player.detail else middle
        self.create_text(64, name_y, text=name, anchor="w", fill=theme.INK, font=name_font)
        self.create_text(
            64, middle + 12, text=self._player.detail, anchor="w", fill=p.ink_2, font=_font(9)
        )


class PlayerPicker(tk.Frame):
    """The list of players found by name.

    Click a row, or use the arrow keys and Enter. Escape or Cancel closes the list.
    """

    WIDTH = 620

    def __init__(self, parent, palette, players, name, on_choose, on_cancel):
        super().__init__(parent, bg=palette.page)
        fill_behind(self)
        self._players = players
        self._on_choose, self._on_cancel = on_choose, on_cancel
        self._index = 0
        found = "1 player" if len(players) == 1 else f"{len(players)} players"
        panel = RoundedPanel(self, palette, inset=18)
        panel.place(
            relx=0.5, rely=0.5, anchor="center", width=self.WIDTH, relheight=1.0, height=-40
        )
        inner = panel.inner
        tk.Label(
            inner, text="Who are you looking for?", bg=palette.surface, fg=theme.INK,
            font=_font(16, "bold"), anchor="w",
        ).pack(fill="x")  # fmt: skip
        tk.Label(
            inner,
            text=fit_text(f"{found} found for “{name}”", _font(10), self.WIDTH - 50),
            bg=palette.surface,
            fg=palette.ink_2,
            font=_font(10),
            anchor="w",
        ).pack(fill="x", pady=(2, 10))
        footer = tk.Frame(inner, bg=palette.surface)
        footer.pack(side="bottom", fill="x", pady=(12, 0))
        tk.Label(
            footer,
            text="↑ ↓ to move, Enter to choose, Esc to cancel",
            bg=palette.surface,
            fg=palette.ink_2,
            font=_font(9),
        ).pack(side="left")
        cancel = RoundedButton(footer, "Cancel", on_cancel, palette)
        cancel.pack(side="right")
        cancel.bind("<Escape>", self._cancel)

        self._list = ScrollList(inner, palette, palette.surface)
        self._list.pack(fill="both", expand=True)
        self._rows = []
        for index, player in enumerate(players):
            row = _PlayerRow(
                self._list.inner,
                palette,
                player,
                lambda i=index: self._choose(i),
                lambda i=index: self._select(i, scroll=False),
            )
            row.pack(fill="x")
            self._rows.append(row)
        self._rows[0].set_selected(True)
        keys = self._list.canvas
        keys.configure(highlightthickness=0)  # the selected row already shows the focus
        for key, step in (("<Up>", -1), ("<Down>", 1), ("<Prior>", -5), ("<Next>", 5)):
            keys.bind(key, lambda _, s=step: self._select(self._index + s))
        keys.bind("<Return>", lambda _: self._choose(self._index))
        keys.bind("<Escape>", self._cancel)
        keys.focus_set()

    def set_picture(self, index, photo):
        """Show a player's own picture once it has been downloaded."""
        self._rows[index].set_picture(photo)

    def _select(self, index, scroll=True):
        index = min(max(index, 0), len(self._rows) - 1)
        if index == self._index:
            return
        self._rows[self._index].set_selected(False)
        self._rows[index].set_selected(True)
        self._index = index
        if scroll:
            self._list.show(self._rows[index])

    def _choose(self, index):
        self._on_choose(self._players[index])

    def _cancel(self, _=None):
        self._on_cancel()
