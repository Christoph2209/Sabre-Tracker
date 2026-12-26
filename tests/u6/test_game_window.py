"""Tests for the game screen and the graphs' draw-in, without a window (FR8.1, FR9.1 to FR9.5)."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from sabre_tracker.games.lobby import LobbyPlayer, make_lobby
from sabre_tracker.ui import charts, game_window, theme
from sabre_tracker.ui.tabs import base

ME = LobbyPlayer(1, "Axe", "Quiet Fox", True, 9, 3, 6, 24_000, 18_000, "Legend 3")
FRIEND = LobbyPlayer(1, "Lina", "", False, 2, 4, 8, None, 9_000)
ENEMY = LobbyPlayer(0, "Sven", "Paper Lantern", False, 3, 6, 1, 8_000, 9_000)


@pytest.fixture
def lobby():
    return make_lobby([ENEMY, FRIEND, ME], {0: ("Radiant", False), 1: ("Dire", True)}, "Gold")


def test_row_shows_name_medal_numbers_score_and_place(lobby):
    texts = game_window.row_texts(lobby.you, names_known=True)

    assert texts["name"] + texts["about"] == "Quiet Fox · You · Legend 3"
    assert (texts["place"], texts["kda"], texts["ratio"]) == ("#1", "9 / 3 / 6", "5.00 KDA")
    assert (texts["damage"], texts["wealth"]) == ("24.0K", "18.0K")
    assert texts["score"] == f"{lobby.you.score:.1f}"


def test_missing_things_are_a_dash_or_said_in_words():
    nothing = game_window.row_texts(LobbyPlayer(0, "Axe"), names_known=True)
    assert (nothing["name"], nothing["about"]) == ("Name private", "")
    assert {nothing[key] for key in ("place", "score", "damage", "wealth")} == {"—"}
    assert (nothing["kda"], nothing["ratio"]) == ("— / — / —", "")
    # A game whose data has no names at all does not call them private.
    assert game_window.row_texts(LobbyPlayer(0, "Axe"), names_known=False)["name"] == ""
    me = LobbyPlayer(0, "Axe", is_you=True)
    assert game_window.row_texts(me, names_known=False)["about"] == "You"


def test_headings_and_graph_colours_tell_the_teams_apart(lobby):
    assert game_window.team_title(lobby, 1) == "Your team · Dire"
    assert game_window.team_title(lobby, 0) == "Radiant"
    legend = game_window.team_legend(lobby, theme.DOTA)
    assert [name for _, name in legend] == ["Your team", "Enemy team"]
    assert legend[0][0] != legend[1][0]


def test_player_graph_leaves_out_missing_numbers_and_marks_you(lobby):
    names, values, style = game_window.player_bars(lobby, "damage", theme.DOTA)

    assert (names, values) == (["You: Axe", "Sven"], [24_000, 8_000])
    assert (style.outlined, style.gap_after) == (0, 1)
    assert style.colours == [theme.DOTA.line, theme.DOTA.assists]
    assert style.describe(1) == "Paper Lantern\nSven: 8,000"


def test_you_against_the_lobby_is_a_percentage_of_the_average(lobby):
    names, percent, style = game_window.comparison_bars(lobby)

    assert names == ["Kills", "Deaths", "Assists", "Damage", "Gold"]
    assert (percent[3], percent[4]) == (150, 150)
    assert style.labels[3] == "24.0K (average 16.0K)"
    assert style.reference == 100


def test_each_game_has_one_window_until_it_is_closed(monkeypatch):
    made = []

    def fake_window(*args):
        made.append(MagicMock())
        return made[-1]

    monkeypatch.setattr(base, "GameWindow", fake_window)
    tab = SimpleNamespace(
        _game_windows={},
        palette=theme.DOTA,
        character_size=(64, 36),
        lobby_loader=lambda match_id: lambda: None,
        describe_lobby_error=None,
    )

    for match_id in (7, 7, 8):
        base.GameTab.open_game(tab, match_id, "Axe", "All Pick", True)
    assert len(made) == 2
    made[0].bring_to_front.assert_called_once_with()

    made[0].winfo_exists.return_value = 0  # closed
    base.GameTab.open_game(tab, 7, "Axe", "All Pick", True)
    assert len(made) == 3


def test_draw_in_ends_on_the_exact_picture_within_a_second():
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    assert charts.DRAW_IN_SECONDS < 1
    assert [charts.eased(p) for p in (-1, 0, 1, 2)] == [0, 0, 1, 1]

    ax = Figure().add_subplot(111)
    bars = ax.barh([0, 1], [10, 20])
    line = ax.plot([0, 20], [0, 1])[0]
    canvas = FigureCanvasAgg(ax.figure)
    canvas.get_tk_widget = MagicMock()
    canvas.blit = MagicMock()
    canvas.draw()
    exact = bytes(canvas.buffer_rgba())

    draw_in = charts._DrawIn(canvas, ax, sweep=[line], bars=bars)
    draw_in.start()
    canvas.draw()
    assert draw_in.running
    assert bars[1].get_width() < 20  # still growing
    draw_in._began -= charts.DRAW_IN_SECONDS
    draw_in._frame()

    assert not draw_in.running
    assert [bar.get_width() for bar in bars] == [10, 20]
    canvas.draw()
    assert bytes(canvas.buffer_rgba()) == exact
