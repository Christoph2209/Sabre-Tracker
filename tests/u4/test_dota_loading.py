"""Tests for loading Dota 2 games from OpenDota, the hero list, the saved list and errors."""

import pandas as pd
import pytest

from sabre_tracker.cache import MatchCache
from sabre_tracker.games import dota
from sabre_tracker.http import ApiError, ServiceDelayed, ServiceError, ServiceUnavailable
from sabre_tracker.settings import SteamIdError, parse_steam_id
from tests.u4.conftest import ACCOUNT_ID, FakeGetJson

SAVED_AT = 1790000000
MATCHES_URL = f"/players/{ACCOUNT_ID}/matches"


def _row(frame, match_id):
    return frame[frame["match_id"] == match_id].iloc[0]


def test_sample_becomes_rows_with_the_right_numbers(matches, heroes):
    frame = dota.to_frame(matches, heroes)

    assert list(frame.columns) == dota.COLUMNS
    assert len(frame) == 7
    assert frame["start_time"].is_monotonic_decreasing
    row = _row(frame, 9025128045)
    assert (row["kills"], row["deaths"], row["assists"]) == (13, 2, 16)
    assert (row["gold_per_min"], row["xp_per_min"], row["last_hits"]) == (1025, 948, 655)
    assert (row["duration_s"], row["start_time"]) == (2375, 1790890789)
    assert row["hero"] == "Nature's Prophet"
    assert (row["mode"], row["mode_name"]) == (22, "All Pick")
    assert _row(frame, 9070284784)["mode_name"] == "Random Draft"


@pytest.mark.parametrize(
    ("match_id", "expected"),
    [
        (9025128045, True),  # Radiant (slot 0), Radiant won
        (9022320872, True),  # Dire (slot 129), Dire won
        (9020864072, False),  # Dire (slot 131), Radiant won
        (9070284784, False),  # Radiant (slot 4), Dire won
    ],
)
def test_result_comes_from_slot_and_winning_side(matches, heroes, match_id, expected):
    frame = dota.to_frame(matches, heroes)

    assert _row(frame, match_id)["won"] is expected


def test_game_without_radiant_win_has_no_result(heroes):
    abandoned = {"match_id": 1, "player_slot": 0, "hero_id": 53, "game_mode": 22}

    frame = dota.to_frame([abandoned], heroes)

    assert frame.loc[0, "won"] is None
    assert pd.isna(frame.loc[0, "kills"])  # missing numbers stay empty, not zero


def test_request_asks_for_count_and_projected_fields(matches):
    fake = FakeGetJson(default=matches)

    dota.fetch_matches(ACCOUNT_ID, 5, get_json=fake)

    (url, kwargs), *_ = fake.calls
    assert url == f"https://api.opendota.com/api/players/{ACCOUNT_ID}/matches"
    assert kwargs["params"]["limit"] == 5
    assert set(kwargs["params"]["project"]) == {
        "match_id",
        "hero_id",
        "kills",
        "deaths",
        "assists",
        "gold_per_min",
        "xp_per_min",
        "last_hits",
        "radiant_win",
        "player_slot",
        "game_mode",
        "duration",
        "start_time",
    }
    assert "headers" not in kwargs or not kwargs["headers"]  # no key is sent
    assert len(fake.calls) == 1


@pytest.mark.parametrize("count", [0, 21, True, "5"])
def test_bad_count_is_rejected_without_a_call(tmp_appdata, count):
    fake = FakeGetJson(default=[])

    with pytest.raises(ValueError):
        dota.load_games(ACCOUNT_ID, count, MatchCache("dota"), fake)
    assert fake.calls == []


@pytest.mark.parametrize("text", ["", "abc", "12 34x", "0"])
def test_bad_steam_id_is_rejected(text):
    with pytest.raises(SteamIdError):
        parse_steam_id(text)


def test_steam64_id_becomes_account_id():
    assert parse_steam_id(str(76561197960265728 + ACCOUNT_ID)) == ACCOUNT_ID


def test_empty_reply_raises_no_public_matches(tmp_appdata):
    with pytest.raises(dota.NoPublicMatches) as caught:
        dota.load_games(ACCOUNT_ID, 5, MatchCache("dota"), FakeGetJson(default=[]))

    assert "Expose Public Match Data" in caught.value.message


def test_unexpected_reply_shape_is_an_error(tmp_appdata):
    with pytest.raises(ApiError):
        dota.fetch_matches(ACCOUNT_ID, 5, get_json=FakeGetJson(default={"error": "x"}))


def test_unknown_hero_falls_back_to_id(heroes):
    frame = dota.to_frame([{"match_id": 2, "hero_id": 999, "player_slot": 0}], heroes)

    assert frame.loc[0, "hero"] == "Hero 999"
    assert dota.hero_for(999, heroes).icon_url is None


def test_hero_list_names_and_icon_urls(heroes):
    hero = heroes[53]

    assert hero.name == "Nature's Prophet"
    assert hero.icon_url == (
        "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/furion.png?"
    )


def test_hero_list_is_fetched_once_per_run(load_fixture):
    fake = FakeGetJson(routes={"/constants/heroes": load_fixture("dota_heroes.json")})

    first = dota.fetch_heroes(get_json=fake)
    second = dota.fetch_heroes(get_json=fake)

    assert first is second
    assert fake.urls == ["https://api.opendota.com/api/constants/heroes"]


def test_unknown_mode_shows_its_number(heroes):
    frame = dota.to_frame([{"match_id": 3, "hero_id": 53, "game_mode": 99}], heroes)

    assert frame.loc[0, "mode_name"] == "Mode 99"


def test_good_load_saves_game_list_and_is_not_stale(tmp_appdata, matches):
    cache = MatchCache("dota")

    result = dota.load_games(ACCOUNT_ID, 4, cache, FakeGetJson(default=matches))

    assert result == dota.LoadResult(matches[:4], stale=False, saved_at=None)
    saved, saved_at = cache.load_player_games(ACCOUNT_ID)
    assert saved == matches[:4]
    assert saved_at > 1_700_000_000


@pytest.mark.parametrize("error", [ServiceUnavailable(), ServiceDelayed()])
def test_service_down_shows_saved_games_as_stale(tmp_appdata, matches, error):
    cache = MatchCache("dota")
    cache.save_player_games(ACCOUNT_ID, list(reversed(matches)), now=SAVED_AT)

    result = dota.load_games(ACCOUNT_ID, 3, cache, FakeGetJson(default=error))

    assert result.stale is True
    assert result.saved_at == SAVED_AT
    assert [m["match_id"] for m in result.history] == [9070284784, 9025128045, 9022320872]


@pytest.mark.parametrize("error", [ServiceUnavailable(), ServiceDelayed()])
def test_service_down_without_saved_games_raises(tmp_appdata, error):
    with pytest.raises(type(error)):
        dota.load_games(ACCOUNT_ID, 5, MatchCache("dota"), FakeGetJson(default=error))


def test_not_found_does_not_fall_back_to_saved_games(tmp_appdata, matches):
    cache = MatchCache("dota")
    cache.save_player_games(ACCOUNT_ID, matches, now=SAVED_AT)

    with pytest.raises(ServiceError):
        dota.load_games(ACCOUNT_ID, 5, cache, FakeGetJson(default=ServiceError(404)))


@pytest.mark.parametrize(
    ("error", "message_part", "next_part"),
    [
        (ServiceUnavailable(), "can't be reached", "try again later"),
        (ServiceDelayed(), "results are delayed", "try again soon"),
        (dota.NoPublicMatches(), "No public Dota 2 matches", "Expose Public Match Data"),
        (ServiceError(404), "No Dota 2 player found", "Check the Steam ID"),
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
    message, next_step = dota.describe_error(error)

    assert message_part in message
    assert next_part.lower() in next_step.lower()
    assert "boom" not in message
