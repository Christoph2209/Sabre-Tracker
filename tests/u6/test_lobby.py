"""Tests for the lobby shape: scores, places, team lead and comparisons (FR9.3 to FR9.5)."""

import pytest

from sabre_tracker.games.lobby import (
    LobbyPlayer,
    compare_with_lobby,
    describe_error,
    make_lobby,
    score_players,
    team_lead,
)
from sabre_tracker.http import ServiceDelayed, ServiceError, ServiceUnavailable

TEAMS = {0: ("Radiant", True), 1: ("Dire", False)}


def player(name, team=0, k=5, d=5, a=5, damage=10_000, wealth=20_000, **more):
    return LobbyPlayer(team, name, name, False, k, d, a, damage, wealth, **more)


def test_best_player_is_first_and_an_average_player_scores_five():
    best = player("Best", k=15, d=2, a=10, damage=30_000, wealth=30_000)
    worst = player("Worst", team=1, k=1, d=12, a=2, damage=3_000, wealth=12_000)

    scored = {p.name: p for p in score_players([worst, player("Middle", team=1), best])}

    assert [scored[n].place for n in ("Best", "Middle", "Worst")] == [1, 2, 3]
    assert 0 < scored["Worst"].score < 5 < scored["Best"].score <= 10
    assert [p.score for p in score_players([player("A"), player("B", team=1)])] == [5, 5]


def test_equal_scores_share_a_place_and_the_next_is_skipped():
    weak = player("Weak", k=0, d=9, a=0, damage=1_000, wealth=9_000)

    scored = score_players([player("A"), player("B"), weak])

    assert [p.place for p in scored] == [1, 1, 3]


def test_number_nobody_has_is_left_out_but_a_player_missing_one_gets_no_score():
    no_wealth = score_players([player("A", wealth=None), player("B", wealth=None)])
    assert [p.score for p in no_wealth] == [5, 5]

    partly = score_players([player("A"), player("B", damage=None), player("C")])
    assert [(p.score, p.place) for p in partly] == [(5, 1), (None, None), (5, 1)]


def test_game_without_players_or_numbers_does_not_fail():
    empty = make_lobby([], TEAMS, "Souls")
    assert (empty.players, empty.teams, empty.you, compare_with_lobby(empty)) == ((), {}, None, [])

    nothing = score_players([LobbyPlayer(0, "Hero"), LobbyPlayer(1, "Other", kills=0, assists=0)])
    assert [(p.score, p.place) for p in nothing] == [(None, None)] * 2


def test_your_team_comes_first_with_its_best_player_on_top():
    players = [
        player("Enemy", team=0),
        LobbyPlayer(1, "Hero", "Me", True, 1, 9, 1, 2_000, 9_000),
        player("Friend", team=1, k=20),
    ]

    lobby = make_lobby(players, TEAMS, "Net worth")

    assert [p.name for p in lobby.players] == ["Friend", "Me", "Enemy"]
    assert list(lobby.teams) == [1, 0]
    assert lobby.first_team == 1
    assert (lobby.you.name, lobby.notes) == ("Me", ())


def test_player_who_is_not_in_the_data_is_said_not_guessed():
    lobby = make_lobby([player("A"), player("B", team=1)], TEAMS, "Gold")

    assert lobby.you is None
    assert "not marked" in lobby.notes[0]
    assert compare_with_lobby(lobby) == []


def test_comparison_uses_the_average_of_everyone_and_skips_missing_numbers():
    you = LobbyPlayer(0, "Hero", "Me", True, 9, 0, 3, None, 30_000)
    other = player("Other", team=1, k=3, d=0, a=3, wealth=10_000)

    found = compare_with_lobby(make_lobby([you, other], TEAMS, "Souls"))

    assert [(c.name, c.yours, c.average) for c in found] == [
        ("Kills", 9, 6),
        ("Assists", 3, 3),
        ("Souls", 30_000, 20_000),
    ]


def test_team_lead_starts_level_and_keeps_the_last_value_of_a_player_who_left():
    series = [
        (0, [(60, 500), (120, 1500)]),
        (1, [(60, 800)]),  # left the game
    ]

    assert team_lead(series, 0) == [(0, 0), (60, -300), (120, 700)]
    assert team_lead(series, 1) == [(0, 0), (60, 300), (120, -700)]
    assert team_lead([(0, []), (1, [])], 0) == []


@pytest.mark.parametrize(
    ("error", "words"),
    [
        (ServiceUnavailable(), "can't be reached"),
        (ServiceDelayed(), "busy"),
        (ServiceError(404), "no details"),
        (ServiceError(500), "HTTP 500"),
        (KeyError("bug"), "Something went wrong"),
    ],
)
def test_every_failure_has_a_message_and_a_next_step(error, words):
    message, next_step = describe_error(error, "OpenDota")

    assert words in message
    assert next_step
