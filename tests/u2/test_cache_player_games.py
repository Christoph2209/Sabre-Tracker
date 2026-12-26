"""Tests for MatchCache saved player game lists (shown when a service is down)."""

import json

import pytest

from sabre_tracker.cache import MatchCache

PLAYER_ID = 399289886
GAMES = [
    {"match_id": 154923513, "hero_id": 77, "player_kills": 5},
    {"match_id": 154887776, "hero_id": 31, "player_kills": 9},
]


def test_save_then_load_round_trip(tmp_appdata):
    cache = MatchCache("deadlock")

    cache.save_player_games(PLAYER_ID, GAMES, now=1797400000)

    assert cache.load_player_games(PLAYER_ID) == (GAMES, 1797400000)
    path = tmp_appdata / "deadlock" / "players" / f"{PLAYER_ID}.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["match_ids"] == [154923513, 154887776]
    assert saved["saved_at"] == 1797400000


def test_saved_at_defaults_to_now(tmp_appdata):
    cache = MatchCache("deadlock")

    cache.save_player_games(PLAYER_ID, GAMES)

    _, saved_at = cache.load_player_games(PLAYER_ID)
    assert isinstance(saved_at, int) and saved_at > 1_700_000_000


def test_missing_list_returns_none(tmp_appdata):
    assert MatchCache("deadlock").load_player_games(PLAYER_ID) is None


def test_broken_file_returns_none(tmp_appdata):
    cache = MatchCache("deadlock")
    cache.players_folder.mkdir(parents=True)
    (cache.players_folder / f"{PLAYER_ID}.json").write_text('{"matches": [', encoding="utf-8")

    assert cache.load_player_games(PLAYER_ID) is None


@pytest.mark.parametrize(
    "content",
    [
        {"match_ids": [1, 2], "saved_at": 1797400000},
        {"matches": "not a list", "saved_at": 1797400000},
        {"matches": [{"match_id": 1}]},
        [{"match_id": 1}],
    ],
)
def test_wrong_shape_returns_none(tmp_appdata, content):
    cache = MatchCache("deadlock")
    cache.players_folder.mkdir(parents=True)
    (cache.players_folder / f"{PLAYER_ID}.json").write_text(json.dumps(content), encoding="utf-8")

    assert cache.load_player_games(PLAYER_ID) is None


def test_two_games_keep_separate_lists(tmp_appdata):
    MatchCache("deadlock").save_player_games(PLAYER_ID, GAMES, now=1)
    MatchCache("dota").save_player_games(PLAYER_ID, GAMES[:1], now=2)

    assert MatchCache("deadlock").load_player_games(PLAYER_ID) == (GAMES, 1)
    assert MatchCache("dota").load_player_games(PLAYER_ID) == (GAMES[:1], 2)


@pytest.mark.parametrize("player_id", ["../../evil", "a/b", "", "12 34"])
def test_unsafe_player_id_is_rejected(tmp_appdata, player_id):
    cache = MatchCache("deadlock")

    with pytest.raises(ValueError):
        cache.save_player_games(player_id, GAMES)
    with pytest.raises(ValueError):
        cache.load_player_games(player_id)
    assert not any(tmp_appdata.rglob("*.json"))
