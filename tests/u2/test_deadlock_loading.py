"""Tests for loading Deadlock games, the saved game list fallback and error messages."""

import pytest

from sabre_tracker.cache import MatchCache
from sabre_tracker.games.deadlock import LoadResult, NoGamesFound, describe_error, load_games
from sabre_tracker.http import ApiError, ServiceDelayed, ServiceError, ServiceUnavailable
from tests.u2.conftest import ACCOUNT_ID, FakeGetJson

SAVED_AT = 1797400000


def test_good_load_saves_game_list_and_is_not_stale(tmp_appdata, history):
    cache = MatchCache("deadlock")

    result = load_games(ACCOUNT_ID, 4, cache, FakeGetJson(default=history))

    assert result == LoadResult(history[:4], stale=False, saved_at=None)
    matches, saved_at = cache.load_player_games(ACCOUNT_ID)
    assert matches == history[:4]
    assert saved_at > 1_700_000_000


@pytest.mark.parametrize("error", [ServiceUnavailable(), ServiceDelayed()])
def test_service_down_returns_saved_list_as_stale_trimmed(tmp_appdata, history, error):
    cache = MatchCache("deadlock")
    cache.save_player_games(ACCOUNT_ID, list(reversed(history)), now=SAVED_AT)

    result = load_games(ACCOUNT_ID, 3, cache, FakeGetJson(default=error))

    assert result.stale is True
    assert result.saved_at == SAVED_AT
    assert [m["match_id"] for m in result.history] == [154923513, 154887776, 154600089]


@pytest.mark.parametrize("error", [ServiceUnavailable(), ServiceDelayed()])
def test_service_down_without_saved_list_raises(tmp_appdata, error):
    with pytest.raises(type(error)):
        load_games(ACCOUNT_ID, 5, MatchCache("deadlock"), FakeGetJson(default=error))


def test_empty_saved_list_does_not_count(tmp_appdata):
    cache = MatchCache("deadlock")
    cache.save_player_games(ACCOUNT_ID, [], now=SAVED_AT)

    with pytest.raises(ServiceUnavailable):
        load_games(ACCOUNT_ID, 5, cache, FakeGetJson(default=ServiceUnavailable()))


def test_service_error_does_not_fall_back(tmp_appdata, history):
    cache = MatchCache("deadlock")
    cache.save_player_games(ACCOUNT_ID, history, now=SAVED_AT)

    with pytest.raises(ServiceError):
        load_games(ACCOUNT_ID, 5, cache, FakeGetJson(default=ServiceError(404)))
    with pytest.raises(NoGamesFound):
        load_games(ACCOUNT_ID, 5, cache, FakeGetJson(default=[]))


def test_bad_count_makes_no_call(tmp_appdata):
    fake = FakeGetJson(default=[])

    with pytest.raises(ValueError):
        load_games(ACCOUNT_ID, 0, MatchCache("deadlock"), fake)
    assert fake.urls == []


@pytest.mark.parametrize(
    ("error", "message_part", "next_part"),
    [
        (ServiceUnavailable(), "can't be reached", "try again later"),
        (ServiceDelayed(), "results are delayed", "try again soon"),
        (NoGamesFound(), "No Deadlock games found", "Check the Steam ID"),
        (ServiceError(500), "HTTP 500", "try again later"),
        (
            ApiError("The service sent a reply that could not be read."),
            "could not be read",
            "Try again",
        ),
        (RuntimeError("boom"), "Something went wrong", "Try again"),
    ],
)
def test_describe_error_gives_message_and_next_step(error, message_part, next_part):
    message, next_step = describe_error(error)

    assert message_part in message
    assert next_part.lower() in next_step.lower()
    assert "boom" not in message
