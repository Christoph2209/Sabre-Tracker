"""App: the program entry point. Builds the main window with one tab per game.

The window is built inside ``main()``, never at import time, so every other module can
be imported without a display. The game tabs are League of Legends, Deadlock, then
Dota 2.
"""

import logging
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageTk

from sabre_tracker.ui import theme
from sabre_tracker.ui.tabs.deadlock_tab import DeadlockTab
from sabre_tracker.ui.tabs.dota_tab import DotaTab
from sabre_tracker.ui.tabs.league_tab import LeagueTab

log = logging.getLogger(__name__)

WINDOW_TITLE = "Sabre Tracker"


def _find_icon():
    """Return the path of ``icon.png`` (from source or a PyInstaller bundle), or ``None``."""
    candidates = [Path(__file__).resolve().parent.parent / "icon.png"]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        candidates.insert(0, Path(bundle) / "src" / "icon.png")
    return next((p for p in candidates if p.is_file()), None)


def _build_header(root, icon_path):
    """The brand line across the top of the window."""
    header = tk.Frame(root, bg=theme.PAGE, padx=20, pady=12)
    header.pack(fill="x")
    if icon_path:
        try:
            logo_img = Image.open(icon_path).convert("RGBA").resize((28, 28))
            logo = ImageTk.PhotoImage(logo_img)
            label = tk.Label(header, image=logo, bg=theme.PAGE)
            label.image = logo
            label.pack(side="left", padx=(0, 10))
        except OSError as e:
            log.warning("Could not load the app icon: %s", e)
    tk.Label(
        header, text=WINDOW_TITLE, bg=theme.PAGE, fg=theme.INK, font=(theme.FONT, 15, "bold")
    ).pack(side="left")


def build_window():
    """Create the root window, the theme and the game notebook with its tabs."""
    root = tk.Tk()
    root.title(WINDOW_TITLE)
    root.geometry("1280x820")
    root.minsize(1100, 660)
    theme.apply(root)

    icon_path = _find_icon()
    if icon_path:
        try:
            root.iconphoto(False, tk.PhotoImage(file=str(icon_path)))
        except tk.TclError as e:
            log.warning("Could not set the window icon: %s", e)
            icon_path = None

    _build_header(root, icon_path)
    games = ttk.Notebook(root, style="Game.TNotebook")
    games.pack(fill="both", expand=True)

    # Each game gets its own frame, so a search on one tab never touches another.
    league = LeagueTab(games)
    games.add(league, text="League of Legends")
    deadlock = DeadlockTab(games)
    games.add(deadlock, text="Deadlock")
    dota2 = DotaTab(games)
    games.add(dota2, text="Dota 2")
    return root


def main():
    """Start Sabre Tracker."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    root = build_window()
    root.mainloop()


if __name__ == "__main__":
    main()
