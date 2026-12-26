"""Tests for DeadlockData, using trimmed real responses saved under tests/fixtures."""

import pytest

from sabre_tracker.games import deadlock
from sabre_tracker.games.deadlock import (
    COLUMNS,
    DeadlockHero,
    NoGamesFound,
    fetch_heroes,
    fetch_match_history,
    summary,
    to_frame,
)
from sabre_tracker.http import ServiceDelayed, ServiceUnavailable

ACCOUNT_ID = 399289886


class FakeGetJson:
    """Stands in for ``http.get_json``: returns a scripted body and records each URL."""

    def __init__(self, body=None, error=None):
        self.body = body
        self.error = error
        self.urls = []

    def __call__(self, url, **kwargs):
        self.urls.append(url)
        if self.error:
            raise self.error
        return self.body


@pytest.fixture
def history(load_fixture):
    return load_fixture("deadlock_match_history.json")


@pytest.fixture
def heroes(load_fixture):
    return deadlock.parse_heroes(load_fixture("deadlock_heroes.json"))


@pytest.fixture(autouse=True)
def clear_hero_cache(monkeypatch):
    monkeypatch.setattr(deadlock, "_heroes_cache", None)


def test_frame_has_one_row_per_match_and_expected_columns(history, heroes):
    frame = to_frame(history, heroes)

    assert len(frame) == len(history) == 6
    assert list(frame.columns) == COLUMNS
    assert frame["match_id"].tolist() == [m["match_id"] for m in history]


def test_kda_and_fields_match_fixture(history, heroes):
    frame = to_frame(history, heroes)
    first = frame.iloc[0]

    assert (first["kills"], first["deaths"], first["assists"]) == (5, 5, 10)
    assert frame["kills"].tolist() == [m["player_kills"] for m in history]
    assert frame["deaths"].tolist() == [m["player_deaths"] for m in history]
    assert frame["assists"].tolist() == [m["player_assists"] for m in history]
    assert first["hero"] == "Apollo"
    assert first["net_worth"] == 32202
    assert first["duration_s"] == 1837
    assert first["start_time"] == 1797360886
    assert first["mode"] == "Ranked"  # match_mode 4, named since U2
    assert frame["won"].tolist() == [False, True, True, True, True, True]


def test_fetch_trims_to_newest_n(history):
    fake = FakeGetJson(list(reversed(history)))

    newest = fetch_match_history(ACCOUNT_ID, 3, get_json=fake)

    assert [m["match_id"] for m in newest] == [154923513, 154887776, 154600089]
    assert fake.urls == [f"https://api.deadlock-api.com/v1/players/{ACCOUNT_ID}/match-history"]


@pytest.mark.parametrize("count", [0, 21, -1, "10", 2.5, True])
def test_count_outside_1_to_20_is_rejected(history, count):
    fake = FakeGetJson(history)

    with pytest.raises(ValueError):
        fetch_match_history(ACCOUNT_ID, count, get_json=fake)
    assert fake.urls == []


def test_unknown_hero_falls_back_to_id(history, heroes):
    unknown = dict(history[0], hero_id=999)

    frame = to_frame([unknown], heroes)

    assert frame.iloc[0]["hero"] == "Hero 999"
    assert deadlock.hero_for(999, heroes) == DeadlockHero(999, "Hero 999", None)


def test_win_loss_summary(history, heroes):
    result = summary(to_frame(history, heroes))
    win_loss = {k: result[k] for k in ("games", "wins", "losses", "win_rate")}

    assert win_loss == {"games": 6, "wins": 5, "losses": 1, "win_rate": pytest.approx(5 / 6)}


def test_empty_frame_gives_zero_summary(heroes):
    result = summary(to_frame([], heroes))
    win_loss = {k: result[k] for k in ("games", "wins", "losses", "win_rate")}

    assert win_loss == {"games": 0, "wins": 0, "losses": 0, "win_rate": 0.0}


def test_empty_history_raises_no_games_found():
    with pytest.raises(NoGamesFound):
        fetch_match_history(ACCOUNT_ID, 10, get_json=FakeGetJson([]))


def test_unexpected_reply_raises_api_error():
    with pytest.raises(deadlock.ApiError):
        fetch_match_history(ACCOUNT_ID, 10, get_json=FakeGetJson({"error": "nope"}))


@pytest.mark.parametrize("error", [ServiceUnavailable(), ServiceDelayed()])
def test_api_error_passes_through(error):
    with pytest.raises(type(error)):
        fetch_match_history(ACCOUNT_ID, 10, get_json=FakeGetJson(error=error))


def test_fetch_heroes_parses_and_caches_once(load_fixture):
    fake = FakeGetJson(load_fixture("deadlock_heroes.json"))

    first = fetch_heroes(get_json=fake)
    second = fetch_heroes(get_json=fake)

    assert first is second
    assert fake.urls == ["https://api.deadlock-api.com/v1/assets/heroes"]
    assert first[77] == DeadlockHero(
        77,
        "Apollo",
        "https://assets-bucket.deadlock-api.com/assets-api-res/images/heroes/fencer_sm.png",
    )


def test_fetch_heroes_failure_is_not_cached(load_fixture):
    with pytest.raises(ServiceUnavailable):
        fetch_heroes(get_json=FakeGetJson(error=ServiceUnavailable()))

    heroes = fetch_heroes(get_json=FakeGetJson(load_fixture("deadlock_heroes.json")))
    assert len(heroes) == 5


def test_hero_without_icon_has_none_icon():
    heroes = deadlock.parse_heroes([{"id": 5, "name": "Nameless", "images": {}}, {"bad": 1}])

    assert heroes == {5: DeadlockHero(5, "Nameless", None)}
