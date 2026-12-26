"""App: the program entry point. Builds the main window with one tab per game.

The window is built inside ``main()``, never at import time, so every other module can
be imported without a display. The game tabs are League of Legends, Deadlock, then
Dota 2.
"""

import logging
import sys
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageTk

from sabre_tracker import libraries
from sabre_tracker.ui import theme
from sabre_tracker.ui.tabs.deadlock_tab import DeadlockTab
from sabre_tracker.ui.tabs.dota_tab import DotaTab
from sabre_tracker.ui.tabs.league_tab import LeagueTab
from sabre_tracker.ui.widgets import PillTabs

log = logging.getLogger(__name__)

WINDOW_TITLE = "Sabre Tracker"


def _find_icon():
    """Return the path of ``icon.png`` (from source or a PyInstaller bundle), or ``None``."""
    candidates = [Path(__file__).resolve().parent.parent / "icon.png"]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        candidates.insert(0, Path(bundle) / "src" / "icon.png")
    return next((p for p in candidates if p.is_file()), None)


class _Window:
    """The brand line with the game tabs, and the page of the selected game below it."""

    GAMES = (
        ("league", "League of Legends", LeagueTab),
        ("deadlock", "Deadlock", DeadlockTab),
        ("dota", "Dota 2", DotaTab),
    )

    def __init__(self, root, icon_path):
        page = theme.LEAGUE.page
        self._bar = tk.Frame(root, bg=page, padx=20, pady=9)
        self._bar.pack(fill="x")
        self._labels = []
        if icon_path:
            try:
                picture = Image.open(icon_path).convert("RGBA").resize((30, 30))
                self._logo = ImageTk.PhotoImage(picture)
                self._labels.append(tk.Label(self._bar, image=self._logo, bg=page))
            except OSError as e:
                log.warning("Could not load the app icon: %s", e)
        self._labels.append(
            tk.Label(
                self._bar, text=WINDOW_TITLE, bg=page, fg=theme.INK, font=(theme.FONT, 15, "bold")
            )
        )
        for label in self._labels:
            label.pack(side="left", padx=(0, 10))
        titles = [(key, title) for key, title, _ in self.GAMES]
        self.tabs = PillTabs(self._bar, titles, self._show, theme.LEAGUE)
        self.tabs.pack(side="left", padx=(18, 0))
        # Each game gets its own frame, so a search on one tab never touches another.
        self.pages = {key: make(root) for key, _, make in self.GAMES}
        self.tabs.select("league")

    def _show(self, key):
        """Show a game's page and give the brand line its colours."""
        for page in self.pages.values():
            page.pack_forget()
        selected = self.pages[key]
        selected.pack(fill="both", expand=True)
        background = selected.palette.page
        for widget in (self._bar, *self._labels):
            widget.config(bg=background)
        self.tabs.set_palette(selected.palette, background)


def build_window():
    """Create the root window, the theme and the game tabs."""
    root = tk.Tk()
    root.title(WINDOW_TITLE)
    root.geometry("1280x820")
    root.minsize(1100, 660)
    theme.apply(root)

    icon_path = _find_icon()
    if icon_path:
        try:
            root.iconphoto(True, tk.PhotoImage(file=str(icon_path)))  # game screens too
        except tk.TclError as e:
            log.warning("Could not set the window icon: %s", e)
            icon_path = None
    root.window = _Window(root, icon_path)  # keeps the logo picture alive
    return root


def main():
    """Start Sabre Tracker."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    root = build_window()
    root.update()  # draw the window first, then load the slow libraries behind it
    libraries.warm_up()
    root.mainloop()


if __name__ == "__main__":
    main()
