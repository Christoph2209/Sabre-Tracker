"""Tests for finding a Steam player by name in Deadlock and Dota 2 (FR1, FR2)."""

import pytest

from sabre_tracker.games import deadlock, dota
from sabre_tracker.http import ServiceDelayed, ServiceError, ServiceUnavailable
from sabre_tracker.players import (
    NoPlayersFound,
    PlayerMatch,
    describe_search_error,
    is_steam_id_text,
    player_to_load,
)
from sabre_tracker.settings import MAX_NAME_LENGTH, SavedPlayer, SteamIdError


class FakeGetJson:
    """Stands in for ``http.get_json``: gives one answer and records each call."""

    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("399289886", True),
        (" 765 611 ", True),
        ("0", True),
        ("Quiet Fox", False),
        ("fox99", False),
        ("１２３", False),
        ("", False),
    ],
)
def test_only_plain_digits_count_as_an_id(text, expected):
    assert is_steam_id_text(text) is expected


def test_deadlock_search_asks_its_own_service_and_lists_same_named_players(load_fixture):
    fake = FakeGetJson(load_fixture("deadlock_steam_search.json"))

    found = deadlock.search_players("  Quiet   Fox ", get_json=fake)

    assert fake.calls == [
        (f"{deadlock.API_BASE}/v1/players/steam-search", {"params": {"search_query": "Quiet Fox"}})
    ]
    assert found[0] == PlayerMatch(
        100200301,
        "Quiet Fox",
        "https://pictures.example/a1_full.jpg",
        "42 games in the last 30 days",
    )
    assert [p.account_id for p in found] == [100200301, 100200302, 100200303]
    assert found[1].detail == "1 game in the last 30 days"


def test_dota_search_asks_opendota_and_copes_without_a_last_match(load_fixture):
    fake = FakeGetJson(load_fixture("dota_search.json"))

    found = dota.search_players("Paper Lantern", get_json=fake)

    assert fake.calls == [(f"{dota.API_BASE}/search", {"params": {"q": "Paper Lantern"}})]
    assert [p.account_id for p in found] == [100200311, 100200312]
    assert found[0].detail.startswith("last played ")
    assert found[1].detail == ""


@pytest.mark.parametrize("game", [deadlock, dota])
def test_no_match_suggests_spelling_or_friend_code(game):
    with pytest.raises(NoPlayersFound) as caught:
        game.search_players("Nobody Here", get_json=FakeGetJson([]))

    message, next_step = describe_search_error(caught.value, "Deadlock")
    assert "Nobody Here" in message
    assert "spelling" in next_step and "friend code" in next_step


@pytest.mark.parametrize("error", [ServiceUnavailable(), ServiceDelayed(), ServiceError(500)])
def test_service_trouble_suggests_the_friend_code(error):
    with pytest.raises(type(error)):
        dota.search_players("Fox", get_json=FakeGetJson(error))

    message, next_step = describe_search_error(error, "Dota 2")
    assert "Dota 2" in message
    assert "friend code" in next_step and "saved games" in next_step


def test_malformed_rows_are_skipped_and_untrusted_text_is_cleaned():
    reply = [
        "not a row",
        {"personaname": "No ID"},
        {"account_id": "7", "personaname": "Text ID"},
        {"account_id": True, "personaname": "Bool ID"},
        {"account_id": 7, "personaname": "Evil\u202e\n Name" + "x" * 200, "avatarfull": 5},
        {"account_id": 8, "personaname": None, "avatarfull": "http://pictures.example/p.jpg"},
        {"account_id": 7, "personaname": "Repeat"},
    ]

    found = deadlock.search_players("evil", get_json=FakeGetJson(reply))

    assert [p.account_id for p in found] == [7, 8]
    assert found[0].name.startswith("Evil Name")
    assert len(found[0].name) == MAX_NAME_LENGTH
    assert found[1].name == "Steam account 8"
    assert [p.avatar_url for p in found] == [None, None]


def test_at_most_twenty_players_in_the_services_order():
    reply = [{"account_id": n, "personaname": f"P{n}"} for n in range(50, 0, -1)]

    found = dota.search_players("P", get_json=FakeGetJson(reply))

    assert [p.account_id for p in found] == list(range(50, 30, -1))


def test_remembered_player_loads_without_a_list_until_the_box_is_edited():
    remembered = SavedPlayer(100200301, "Quiet Fox", "https://pictures.example/a1_full.jpg")

    assert player_to_load("Quiet Fox", remembered, remembered) == remembered
    assert player_to_load("Quiet Foxx", remembered, remembered) is None
    # The tab drops ``filled`` on any edit, so typing the same name again searches afresh.
    assert player_to_load("Quiet Fox", None, remembered) is None


def test_typed_id_loads_directly_and_keeps_a_name_already_known():
    remembered = SavedPlayer(100200301, "Quiet Fox")

    assert player_to_load("100200301", None, remembered) == remembered
    assert player_to_load("100 200 302", None, remembered) == SavedPlayer(100200302)
    with pytest.raises(SteamIdError):
        player_to_load("0", None, remembered)


def test_empty_box_shows_a_message_instead_of_searching():
    with pytest.raises(ValueError, match="Steam name, friend code"):
        player_to_load("  ", None, None)


def test_empty_name_makes_no_call():
    fake = FakeGetJson([])

    with pytest.raises(ValueError, match="Steam name"):
        deadlock.search_players("  \n ", get_json=fake)
    assert fake.calls == []
