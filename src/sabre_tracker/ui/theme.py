"""Theme: the one shared look plus the small helpers every tab uses the same way.

Colours and fonts, ttk styles, chart styling, a tooltip, a hint-text entry box, and
image loading. Nothing here runs at import time: Tk objects are only made when a
function is called from the running app.

Text contrast: INK and INK_2 are at least 4.5:1 on PAGE, SURFACE and RAISED, and white
button text is at least 4.5:1 on BUTTON and BUTTON_HOVER. Win/loss is always shown
with a label or marker shape as well as colour.
"""

import logging
import threading
import tkinter as tk
from io import BytesIO
from tkinter import ttk

from PIL import Image, ImageTk

from sabre_tracker import http
from sabre_tracker.http import ApiError

log = logging.getLogger(__name__)

# -------------------------------
# Colours and fonts
# -------------------------------
PAGE = "#0f1012"  # window background
SURFACE = "#18191c"  # cards, panels and chart backgrounds
RAISED = "#232428"  # inputs, selected tab, placeholder icons
BORDER = "#2c2d32"
INK = "#efefef"  # primary text
INK_2 = "#9c9c9c"  # secondary text, axis labels
GRID = "#303030"
AXIS = "#474747"
ACCENT = "#338ced"  # chart lines and focus rings
BUTTON = "#1f6fc5"  # button background (white text 5.1:1)
BUTTON_HOVER = "#1a5fa8"
GOOD = "#0aac23"  # win
BAD = "#dc3c3d"  # loss
WARN = "#e0b341"  # warning text
FONT = "Segoe UI"

# K/D/A chart series: each has its own colour and line style.
KILLS_COLOUR = ACCENT
DEATHS_COLOUR = "#e8823d"
ASSISTS_COLOUR = "#b48ef0"

# -------------------------------
# Image caches
# -------------------------------
_pil_cache = {}  # (url, size) -> PIL image, filled by worker threads
_pil_lock = threading.Lock()
_photo_cache = {}  # (key, size) -> Tk PhotoImage, main thread only


def apply(root):
    """Apply the dark ttk styles to the whole window (call once, on the main thread)."""
    root.configure(bg=PAGE)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TFrame", background=SURFACE)
    for name, bg, pad in (("TNotebook", SURFACE, (14, 6)), ("Game.TNotebook", PAGE, (20, 8))):
        style.configure(
            name,
            background=bg,
            borderwidth=0,
            tabmargins=(8, 8, 8, 0),
            bordercolor=bg,
            lightcolor=bg,
            darkcolor=bg,
        )
        style.configure(
            f"{name}.Tab",
            background=bg,
            foreground=INK_2,
            padding=pad,
            borderwidth=0,
            font=(FONT, 10),
            lightcolor=bg,
            darkcolor=bg,
            bordercolor=bg,
        )
        style.map(
            f"{name}.Tab",
            background=[("selected", RAISED), ("active", RAISED)],
            foreground=[("selected", INK), ("active", INK)],
            lightcolor=[("selected", RAISED)],
        )
        # Remove the dotted focus ring around the selected tab.
        style.layout(
            f"{name}.Tab",
            [
                (
                    "Notebook.tab",
                    {
                        "sticky": "nswe",
                        "children": [
                            (
                                "Notebook.padding",
                                {
                                    "side": "top",
                                    "sticky": "nswe",
                                    "children": [("Notebook.label", {"side": "top", "sticky": ""})],
                                },
                            )
                        ],
                    },
                )
            ],
        )
    style.configure(
        "Vertical.TScrollbar",
        background=RAISED,
        troughcolor=PAGE,
        bordercolor=PAGE,
        arrowcolor=INK_2,
        lightcolor=RAISED,
        darkcolor=RAISED,
        gripcount=0,
    )
    style.map("Vertical.TScrollbar", background=[("active", BORDER)])


def style_axes(ax, title):
    """Give a matplotlib axes the shared dark chart look."""
    ax.set_facecolor(SURFACE)
    ax.set_title(title, loc="left", color=INK, fontsize=11, fontweight="bold", pad=22)
    ax.tick_params(colors=INK_2, labelsize=8, length=0, pad=6)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color=GRID, linewidth=1)


def clear(frame):
    """Destroy every child widget of a frame."""
    for widget in frame.winfo_children():
        widget.destroy()


class ToolTip:
    """A small hover label attached to a widget."""

    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tooltip = None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")

    def show(self, event):
        """Show the tooltip next to the pointer."""
        self.hide()
        self.tooltip = tk.Toplevel(self.widget)
        self.tooltip.wm_overrideredirect(True)
        self.tooltip.wm_geometry(f"+{event.x_root + 12}+{event.y_root + 16}")
        tk.Label(
            self.tooltip,
            text=self.text,
            bg=RAISED,
            fg=INK,
            font=(FONT, 9),
            padx=8,
            pady=4,
            highlightthickness=1,
            highlightbackground=BORDER,
        ).pack()

    def hide(self, event=None):
        """Hide the tooltip if it is showing."""
        if self.tooltip:
            self.tooltip.destroy()
            self.tooltip = None


class PlaceholderEntry(tk.Entry):
    """A flat text box that shows grey hint text while it is empty."""

    def __init__(self, master, placeholder, width):
        super().__init__(
            master,
            width=width,
            bg=RAISED,
            fg=INK,
            insertbackground=INK,
            relief="flat",
            font=(FONT, 10),
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
        )
        self.placeholder = placeholder
        self.showing_placeholder = False
        self.bind("<FocusIn>", self._clear_hint)
        self.bind("<FocusOut>", self._restore_hint)
        self._restore_hint()

    def _clear_hint(self, _=None):
        if self.showing_placeholder:
            self.delete(0, "end")
            self.config(fg=INK)
            self.showing_placeholder = False

    def _restore_hint(self, _=None):
        if not self.get():
            self.insert(0, self.placeholder)
            self.config(fg=INK_2)
            self.showing_placeholder = True

    def set_value(self, text):
        """Replace the box's text (shows the hint again when ``text`` is empty)."""
        self._clear_hint()
        self.delete(0, "end")
        if text:
            self.insert(0, text)
        else:
            self._restore_hint()

    def value(self):
        """The typed text, or an empty string while the hint is showing."""
        return "" if self.showing_placeholder else self.get().strip()


def load_image(url, size):
    """Download and resize an image on a worker thread. Returns a PIL image, or ``None``.

    Results are kept in memory, so each URL and size is downloaded once per run.
    """
    if not url:
        return None
    key = (url, tuple(size))
    with _pil_lock:
        if key in _pil_cache:
            return _pil_cache[key]
    try:
        data = http.get_bytes(url, timeout=10)
        img = Image.open(BytesIO(data)).convert("RGBA")
        img = img.resize(tuple(size), Image.Resampling.LANCZOS)
    except (ApiError, OSError) as e:
        log.warning("Could not load image %s: %s", url, e)
        return None
    with _pil_lock:
        _pil_cache[key] = img
    return img


def placeholder_image(size):
    """A plain dark square Tk image used when an icon is missing (main thread only)."""
    key = ("placeholder", tuple(size))
    if key not in _photo_cache:
        _photo_cache[key] = ImageTk.PhotoImage(Image.new("RGBA", tuple(size), RAISED))
    return _photo_cache[key]


def photo_image(url, pil_image, size):
    """Turn a downloaded PIL image into a Tk image (main thread only), or a placeholder."""
    if pil_image is None:
        return placeholder_image(size)
    key = (url, tuple(size))
    if key not in _photo_cache:
        _photo_cache[key] = ImageTk.PhotoImage(pil_image)
    return _photo_cache[key]
