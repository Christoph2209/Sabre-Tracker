"""Tests for MatchCache: per-game folders, atomic writes and broken files."""

import pytest

from sabre_tracker.cache import MatchCache


def test_put_then_get(tmp_appdata):
    cache = MatchCache("deadlock")
    match = {"match_id": 154923513, "players": [{"hero_id": 77}]}

    cache.put(154923513, match)

    assert cache.get(154923513) == match
    assert (tmp_appdata / "deadlock" / "matches" / "154923513.json").is_file()


def test_missing_entry_returns_none(tmp_appdata):
    assert MatchCache("deadlock").get(1) is None


def test_other_game_folder_does_not_see_entry(tmp_appdata):
    MatchCache("deadlock").put(123, {"game": "deadlock"})

    assert MatchCache("dota").get(123) is None


def test_broken_file_returns_none_and_is_overwritten(tmp_appdata):
    cache = MatchCache("deadlock")
    cache.folder.mkdir(parents=True)
    (cache.folder / "7.json").write_text('{"half": ', encoding="utf-8")

    assert cache.get(7) is None

    cache.put(7, {"fixed": True})
    assert cache.get(7) == {"fixed": True}


def test_no_temp_files_left_behind(tmp_appdata):
    cache = MatchCache("deadlock")

    for match_id in (1, 2, 3):
        cache.put(match_id, {"match_id": match_id})

    assert sorted(p.name for p in cache.folder.iterdir()) == ["1.json", "2.json", "3.json"]


def test_unsafe_match_id_cannot_escape_folder(tmp_appdata):
    cache = MatchCache("deadlock")

    cache.put("../../evil", {"x": 1})

    assert (cache.folder / "evil.json").is_file()
    assert not (tmp_appdata / "evil.json").exists()


def test_empty_game_name_is_rejected():
    with pytest.raises(ValueError):
        MatchCache("../")
