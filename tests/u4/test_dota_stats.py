"""Tests for the Dota 2 summary numbers, hero stats and the mode filter."""

import pytest

from sabre_tracker.games import dota
from tests.u4.conftest import FakeGetJson


def _match(match_id, hero_id, k, d, a, gpm, xpm, lh, slot, radiant_win, mode=22, start=0):
    entry = {
        "match_id": match_id,
        "hero_id": hero_id,
        "kills": k,
        "deaths": d,
        "assists": a,
        "gold_per_min": gpm,
        "xp_per_min": xpm,
        "last_hits": lh,
        "player_slot": slot,
        "game_mode": mode,
        "duration": 2000,
        "start_time": start or 1790000000 + match_id,
    }
    if radiant_win is not None:
        entry["radiant_win"] = radiant_win
    return entry


@pytest.fixture
def small(heroes):
    """Four games: two wins (one with zero deaths), one loss, one abandoned (no result)."""
    return dota.to_frame(
        [
            _match(1, 53, 10, 0, 5, 600, 700, 300, 0, True),  # win, zero deaths -> KDA 15
            _match(2, 53, 4, 4, 4, 400, 500, 200, 130, True),  # Dire loss -> KDA 2
            _match(3, 70, 6, 2, 0, 500, 600, 250, 129, False, mode=4),  # Dire win -> KDA 3
            _match(4, 19, 2, 1, 2, 300, 400, 150, 1, None),  # abandoned -> KDA 4
        ],
        heroes,
    )


def test_summary_numbers(small):
    stats = dota.summary(small)

    assert stats["games"] == 4
    assert (stats["wins"], stats["losses"]) == (2, 1)
    assert stats["win_rate"] == pytest.approx(2 / 3)  # the abandoned game is not counted
    assert stats["avg_kda"] == pytest.approx((15 + 2 + 3 + 4) / 4)
    assert stats["avg_gpm"] == pytest.approx(450)
    assert stats["avg_xpm"] == pytest.approx(550)
    assert stats["avg_last_hits"] == pytest.approx(225)
    assert stats["top_hero"] == "Nature's Prophet"
    assert stats["top_hero_games"] == 2
    assert stats["top_hero_win_rate"] == pytest.approx(0.5)


def test_summary_of_sample(matches, heroes):
    stats = dota.summary(dota.to_frame(matches, heroes))

    assert stats["games"] == 7
    assert (stats["wins"], stats["losses"]) == (5, 2)
    assert stats["top_hero"] == "Nature's Prophet"
    assert stats["top_hero_games"] == 4


def test_empty_frame_gives_zeros(heroes):
    stats = dota.summary(dota.to_frame([], heroes))

    assert stats["games"] == stats["wins"] == stats["losses"] == 0
    assert stats["win_rate"] == stats["avg_kda"] == stats["avg_gpm"] == 0.0
    assert stats["avg_xpm"] == stats["avg_last_hits"] == 0.0
    assert stats["top_hero"] is None


def test_hero_stats_order_and_win_rates(matches, heroes):
    stats = dota.hero_stats(dota.to_frame(matches, heroes))

    assert stats["hero"].tolist() == ["Nature's Prophet", "Tiny", "Ursa", "Windranger"]
    assert stats["games"].tolist() == [4, 1, 1, 1]
    assert stats["wins"].tolist() == [2, 1, 1, 1]
    assert stats["win_rate"].tolist() == pytest.approx([0.5, 1.0, 1.0, 1.0])


def test_hero_stats_skip_abandoned_games_in_win_rate(small):
    stats = dota.hero_stats(small).set_index("hero")

    assert stats.loc["Tiny", "games"] == 1
    assert stats.loc["Tiny", "win_rate"] == 0.0
    assert dota.hero_stats(small.iloc[0:0]).empty


def test_modes_lists_loaded_modes(small, matches, heroes):
    assert dota.modes(small) == ["All Pick", "Single Draft"]
    assert dota.modes(dota.to_frame(matches, heroes)) == ["All Pick", "Random Draft"]
    assert dota.modes(small.iloc[0:0]) == []


def test_filter_to_one_mode_changes_the_summary(small):
    single = dota.filter_modes(small, ["Single Draft"])
    stats = dota.summary(single)

    assert single["match_id"].tolist() == [3]
    assert (stats["games"], stats["wins"], stats["losses"]) == (1, 1, 0)
    assert stats["top_hero"] == "Ursa"


def test_filter_leaving_nothing_gives_empty_frame(small):
    none_left = dota.filter_modes(small, [])

    assert none_left.empty
    assert list(none_left.columns) == dota.COLUMNS
    assert dota.summary(none_left)["games"] == 0


def test_filter_makes_no_call(small, monkeypatch):
    fake = FakeGetJson(default=[])
    monkeypatch.setattr(dota.http, "get_json", fake)
    monkeypatch.setattr(dota.http.SESSION, "get", fake)

    filtered = dota.filter_modes(small, ["All Pick"])
    dota.summary(filtered)
    dota.hero_stats(filtered)

    assert len(filtered) == 3
    assert fake.calls == []
