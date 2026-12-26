"""Tests for loading pandas and matplotlib after the window is up (FR10)."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from sabre_tracker import http, libraries
from sabre_tracker.libraries import LibraryError
from sabre_tracker.ui import charts
from sabre_tracker.ui.tabs.base import error_text

SRC = Path(__file__).resolve().parents[2] / "src"


def run_fresh(code):
    """Run code in a new Python process, where nothing has been imported yet."""
    env = {k: v for k, v in os.environ.items() if k != "DISPLAY"} | {"PYTHONPATH": str(SRC)}
    done = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120
    )
    assert done.returncode == 0, done.stderr
    return done.stdout.split()


def test_importing_the_app_loads_no_heavy_library():
    loaded = run_fresh(
        "import sys, sabre_tracker.app\n"
        "print(*(m for m in ('requests', 'pandas', 'numpy', 'matplotlib') if m in sys.modules))"
    )

    assert loaded == []


def test_warm_up_loads_all_with_the_tk_backend_and_no_display():
    loaded = run_fresh(
        "import sys\n"
        "from sabre_tracker import app, libraries\n"
        "libraries.warm_up()\n"
        "libraries._thread.join(100)\n"
        "assert libraries._thread.daemon and libraries.charts_ready()\n"
        "names = 'requests', 'pandas', 'matplotlib.figure', 'matplotlib.backends.backend_tkagg'\n"
        "print(*(m for m in names if m in sys.modules))"
    )

    assert loaded == [
        "requests",
        "pandas",
        "matplotlib.figure",
        "matplotlib.backends.backend_tkagg",
    ]


def test_pandas_that_cannot_load_is_logged_and_shown_with_its_own_message(monkeypatch, caplog):
    monkeypatch.setattr(libraries, "_pandas", None)
    monkeypatch.setitem(sys.modules, "pandas", None)  # makes the import fail

    with pytest.raises(LibraryError) as caught:
        libraries.pandas()

    assert "pandas could not be loaded" in caplog.text
    message, next_step = error_text(caught.value, lambda error: ("wrong", "wrong"))
    assert "reads your games" in message
    assert "Restart" in next_step
    assert error_text(KeyError(), lambda error: ("the game's", "own words"))[0] == "the game's"


def test_requests_that_cannot_load_is_logged_and_shown(monkeypatch, caplog):
    monkeypatch.setattr(libraries, "_requests", None)
    monkeypatch.setitem(sys.modules, "requests", None)  # makes the import fail

    with pytest.raises(LibraryError) as caught:
        http.get_json("https://example.test/")

    assert "requests could not be loaded" in caplog.text
    assert "reaches the game services" in caught.value.message


def test_failed_chart_load_is_reported_once_and_then_tried_again(monkeypatch):
    started = []
    monkeypatch.setattr(libraries, "_charts_loaded", False)
    monkeypatch.setattr(libraries, "_charts_failure", LibraryError("draws the graphs"))
    monkeypatch.setattr(libraries, "warm_up", lambda: started.append(1))

    with pytest.raises(LibraryError):
        libraries.charts_ready()
    assert started == []
    assert libraries.charts_ready() is False  # asking again loads it again
    assert started == [1]


def test_graph_page_waits_without_blocking_and_shows_a_failure(monkeypatch):
    panel = MagicMock(_drawers={"kda": MagicMock()}, _pages={"kda": "page"}, _drawn=set())

    monkeypatch.setattr(libraries, "charts_ready", lambda: False)
    charts.ChartPanel._draw(panel, "kda")
    panel.after.assert_called_once_with(charts.WAIT_MS, panel._draw, "kda")
    panel._drawers["kda"].assert_not_called()

    monkeypatch.setattr(
        libraries, "charts_ready", MagicMock(side_effect=LibraryError("draws the graphs"))
    )
    charts.ChartPanel._draw(panel, "kda")
    assert "draws the graphs" in panel.show_text.call_args.args[1]
    assert panel._drawn == set()  # opening the page again tries again
