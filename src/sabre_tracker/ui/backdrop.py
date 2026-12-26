"""Backdrop: one drawn pattern that shows behind everything on a page.

tkinter widgets cannot be see-through. Instead, each canvas on the page shows its own part
of one shared picture, moved so that the parts line up. The picture stays still while the
match cards scroll over it. Everything here runs on the Tk main thread.
"""

import tkinter as tk

from PIL import ImageTk

from sabre_tracker.ui import theme

TAG = "backdrop"
FIRST_SIZE = (1600, 1000)  # larger windows get a larger picture when needed

_photos = {}  # palette key -> (size, Tk image), shared by every page of a game


class Backing(tk.Canvas):
    """Fills a frame behind its other widgets, so the pattern shows in the gaps."""

    def __init__(self, frame):
        super().__init__(frame, highlightthickness=0, bg=frame.cget("bg"))
        # "ignore" covers the frame's own padding as well.
        self.place(x=0, y=0, relwidth=1, relheight=1, bordermode="ignore")
        tk.Misc.lower(self)  # below the widgets already there; Canvas.lower is for drawings


class Backdrop:
    """The pattern behind ``area``. Kept as ``area.backdrop`` so widgets inside find it.

    Nothing is drawn until the page is first shown, so an unopened tab costs no time.
    """

    def __init__(self, area, palette):
        self._area = area
        self._palette = palette
        self._canvases = set()
        self._photo = None
        self._waiting = False
        area.backdrop = self
        self.fill(area)
        area.bind("<Configure>", lambda _: self.schedule(), add="+")

    def fill(self, frame):
        """Show the pattern in the gaps between a frame's widgets."""
        self.attach(Backing(frame))

    def attach(self, canvas):
        """Show the pattern behind what is drawn on a canvas."""
        self._canvases.add(canvas)
        canvas.bind("<Configure>", lambda _: self.schedule(), add="+")
        canvas.bind("<Destroy>", lambda _: self._canvases.discard(canvas), add="+")
        self.paint(canvas)

    def paint(self, canvas):
        """Put the pattern back on a canvas that was cleared."""
        if self._photo is not None:
            self._place(canvas)
            self._line_up(canvas)
        self.schedule()

    def schedule(self):
        """Line every part up again once the window has settled its layout."""
        if not self._waiting:
            self._waiting = True
            # Asked of the main window, which outlives a game window closed in the meantime.
            self._area.nametowidget(".").after_idle(self._refresh)

    def _place(self, canvas):
        canvas.delete(TAG)
        canvas.create_image(0, 0, image=self._photo, anchor="nw", tags=TAG)
        canvas.tag_lower(TAG)

    def _grow(self):
        """Use the game's picture; draw a larger one when this page has outgrown it."""
        size, photo = _photos.get(self._palette.key, ((0, 0), None))
        needed = (self._area.winfo_width(), self._area.winfo_height())
        if photo is None or needed[0] > size[0] or needed[1] > size[1]:
            sizes = zip(needed, size, FIRST_SIZE, strict=True)
            size = tuple(max(options) for options in sizes)
            photo = ImageTk.PhotoImage(theme.backdrop_image(size, self._palette))
            _photos[self._palette.key] = (size, photo)
        if photo is not self._photo:
            self._photo = photo
            for canvas in self._canvases:
                self._place(canvas)

    def _refresh(self):
        self._waiting = False
        if not self._area.winfo_exists() or self._area.winfo_width() < 2:
            return  # closed, or not shown yet
        self._grow()
        for canvas in self._canvases:
            self._line_up(canvas)

    def _line_up(self, canvas):
        x = canvas.winfo_rootx() - self._area.winfo_rootx()
        y = canvas.winfo_rooty() - self._area.winfo_rooty()
        if y > self._area.winfo_height() or y + canvas.winfo_height() < 0:
            return  # scrolled out of sight
        canvas.coords(TAG, canvas.canvasx(0) - x, canvas.canvasy(0) - y)


def backdrop_behind(widget):
    """The backdrop of the page a widget is on, or ``None``."""
    while widget is not None:
        found = getattr(widget, "backdrop", None)
        if found is not None:
            return found
        widget = widget.master
    return None


def fill_behind(frame):
    """Show the pattern in the gaps of a frame on a page that has one."""
    backdrop = backdrop_behind(frame)
    if backdrop is not None:
        backdrop.fill(frame)


def paint_behind(canvas):
    """Redraw the pattern on a canvas after ``delete("all")``; joins it the first time."""
    backdrop = backdrop_behind(canvas.master)
    if backdrop is None:
        return
    if getattr(canvas, "_on_backdrop", False):
        backdrop.paint(canvas)
    else:
        canvas._on_backdrop = True
        backdrop.attach(canvas)
