"""Tests for tab logic that needs no window (FR2.3, FR5.2, FR7, NFR3)."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from sabre_tracker import settings
from sabre_tracker.http import ServiceUnavailable
from sabre_tracker.players import load_then_remember
from sabre_tracker.settings import SavedPlayer, load_player, save_player
from sabre_tracker.ui import charts, theme, widgets
from sabre_tracker.ui.tabs import base
from sabre_tracker.ui.tabs.dota_tab import _result

GOOD_PLAYER = SavedPlayer(100200301, "Quiet Fox", "https://pictures.example/a.jpg")
OTHER_PLAYER = SavedPlayer(100200302, "Paper Lantern")


def test_app_can_be_imported_without_a_window():
    from sabre_tracker import app

    assert [title for _, title, _ in app._Window.GAMES] == [
        "League of Legends",
        "Deadlock",
        "Dota 2",
    ]


def test_player_is_saved_once_their_games_load(tmp_appdata):
    save_player(GOOD_PLAYER)

    assert load_then_remember(OTHER_PLAYER, lambda: "games") == ("games", None)
    assert load_player() == OTHER_PLAYER


def test_failed_load_keeps_the_saved_player(tmp_appdata):
    save_player(GOOD_PLAYER)

    def fail():
        raise ServiceUnavailable()

    with pytest.raises(ServiceUnavailable):
        load_then_remember(OTHER_PLAYER, fail)
    assert load_player() == GOOD_PLAYER


def test_games_still_show_when_the_player_cannot_be_saved(tmp_appdata, monkeypatch):
    def fail(path, data):
        raise OSError("disk full")

    monkeypatch.setattr(settings, "write_json_atomic", fail)

    loaded, warning = load_then_remember(OTHER_PLAYER, lambda: "games")
    assert loaded == "games"
    assert "could not be saved" in warning


def test_failed_search_forgets_the_player_shown_before():
    tab = MagicMock(_loaded=SimpleNamespace(player=GOOD_PLAYER))

    base.GameTab._failed(tab, "No player found.", "Check the spelling.")

    assert tab._loaded is None
    tab._show_message.assert_called_once_with("No player found.", "Check the spelling.", "warning")


def test_wheel_scrolls_the_list_from_anything_inside_it():
    scroll_list = MagicMock(spec=widgets.ScrollList)
    scroll_list.master = None
    gap_beside_scrollbar = SimpleNamespace(master=scroll_list)
    event = MagicMock(delta=-120)

    event.widget.winfo_containing.return_value = gap_beside_scrollbar
    widgets._route_wheel(event)
    scroll_list.scroll.assert_called_once_with(1)

    event.widget.winfo_containing.return_value = SimpleNamespace(master=None)  # elsewhere
    widgets._route_wheel(event)
    scroll_list.scroll.assert_called_once()


def test_missing_pictures_do_not_stop_the_others(monkeypatch):
    monkeypatch.setattr(theme, "load_image", lambda url, size: None if "gone" in url else "ok")

    assert base.download_pictures({1: ("gone.png", (9, 9)), 2: ("here.png", (9, 9))}) == {
        1: ("gone.png", None),
        2: ("here.png", "ok"),
    }
    assert base.download_pictures({}) == {}


@pytest.mark.parametrize(
    ("cell", "label", "colour"),
    [
        (True, "Win", theme.GOOD),
        (False, "Loss", theme.BAD),
        (None, "No result", theme.NEUTRAL),
        (float("nan"), "No result", theme.NEUTRAL),
    ],
)
def test_every_result_has_a_word_and_a_colour(cell, label, colour):
    won = _result(cell)

    assert (charts.RESULT_NAMES[won], theme.result_colour(won)) == (label, colour)


def test_chart_without_values_says_so_instead_of_drawing():
    drawn = charts.trend_chart(None, theme.DOTA, "GPM", "GPM", [None, None], [True, None], str)

    assert drawn is False
