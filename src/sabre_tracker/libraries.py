"""Libraries: loads requests, pandas and matplotlib after the window is up, so the app opens fast.

``warm_up`` loads all three on one daemon thread. A worker thread that needs one sooner
calls ``requests()`` or ``pandas()``, which waits for the same load. The Tk main
thread must never wait: it asks ``charts_ready()`` and tries again a little later.

One lock covers every load, so two threads never import the same package at once. The
imports are ordinary statements, so PyInstaller finds the packages.
"""

import logging
import threading

log = logging.getLogger(__name__)

_lock = threading.Lock()  # held while a library loads
_requests = None
_pandas = None
_charts_loaded = False
_charts_failure = None
_thread = None


class LibraryError(Exception):
    """A part of the app could not be loaded. The texts are ready to show on a page."""

    def __init__(self, part):
        super().__init__(f"The part of the app that {part} could not be loaded.")
        self.message = str(self)
        self.next_step = "Restart Sabre Tracker. If it keeps happening, install it again."


def requests():
    """Return the requests module, loading it first when needed. Not for the main thread."""
    global _requests
    if _requests is None:
        with _lock:
            try:
                import requests
            except Exception as e:
                log.exception("requests could not be loaded")
                raise LibraryError("reaches the game services") from e
            _requests = requests
    return _requests


def pandas():
    """Return the pandas module, loading it first when needed. Not for the main thread."""
    global _pandas
    if _pandas is None:
        with _lock:
            try:
                import pandas
            except Exception as e:
                log.exception("pandas could not be loaded")
                raise LibraryError("reads your games") from e
            _pandas = pandas
    return _pandas


def load_charts():
    """Load matplotlib and its Tk backend. Not for the main thread; opens no window."""
    global _charts_loaded
    if _charts_loaded:
        return
    with _lock:
        try:
            import matplotlib.backends.backend_tkagg
            import matplotlib.figure
            import matplotlib.lines
            import matplotlib.patches
            import matplotlib.ticker
            import matplotlib.transforms  # noqa: F401
        except Exception as e:
            log.exception("matplotlib could not be loaded")
            raise LibraryError("draws the graphs") from e
        _charts_loaded = True


def _load_all():
    """Load all. A failure is logged here, and shown by the page that needs the library."""
    global _charts_failure
    for load in (requests, pandas):
        try:
            load()
        except LibraryError:
            pass  # logged; the next search tries again and shows the error
    try:
        load_charts()
    except LibraryError as e:
        _charts_failure = e


def warm_up():
    """Start loading the libraries in the background, once. Call on the main thread."""
    global _thread
    if _charts_loaded and _pandas is not None and _requests is not None:
        return
    if _thread is None or not _thread.is_alive():
        _thread = threading.Thread(target=_load_all, name="library warm-up", daemon=True)
        _thread.start()


def charts_ready():
    """True when a graph can be drawn now; never waits. Call on the main thread.

    Starts the load when nothing has yet. Raises ``LibraryError`` once after a failed load;
    asking again after that tries to load it again.
    """
    global _charts_failure
    if _charts_loaded:
        return True
    if _charts_failure is not None:
        failure, _charts_failure = _charts_failure, None
        raise failure
    warm_up()
    return False
