"""Tests for Deadlock stats: tiles, hero stats, item counts, mode names and filtering."""

import pytest

from sabre_tracker.games.deadlock import (
    filter_modes,
    hero_stats,
    item_counts,
    mode_name,
    modes,
    summary,
    to_frame,
)

# Per-game KDA in the fixture: 15/5, 25/0 (zero deaths counts as one), 34/1, 20/9, 24/3, 21/1.
EXPECTED_AVG_KDA = (3 + 25 + 34 + 20 / 9 + 8 + 21) / 6
EXPECTED_AVG_SOULS = (32202 + 44218 + 25096 + 22722 + 34951 + 18722) / 6


@pytest.fixture
def frame(history, heroes):
    return to_frame(history, heroes)


def test_summary_tiles_on_fixture(frame):
    result = summary(frame)

    assert result["avg_kda"] == pytest.approx(EXPECTED_AVG_KDA)
    assert result["avg_souls"] == pytest.approx(EXPECTED_AVG_SOULS)
    assert result["top_hero"] == "Apollo"
    assert result["top_hero_games"] == 2
    assert result["top_hero_win_rate"] == pytest.approx(0.5)


def test_summary_of_empty_frame_is_zero(heroes):
    result = summary(to_frame([], heroes))

    assert result["avg_kda"] == 0.0
    assert result["avg_souls"] == 0.0
    assert result["top_hero"] is None
    assert result["top_hero_games"] == 0
    assert result["top_hero_win_rate"] == 0.0


def test_hero_stats_order_and_win_rates(frame):
    stats = hero_stats(frame)

    assert stats["hero"].tolist() == ["Apollo", "Abrams", "Lash", "Rem", "Vindicta"]
    assert stats["games"].tolist() == [2, 1, 1, 1, 1]
    assert stats["wins"].tolist() == [1, 1, 1, 1, 1]
    assert stats["win_rate"].tolist() == pytest.approx([0.5, 1.0, 1.0, 1.0, 1.0])
    assert hero_stats(frame.iloc[0:0]).empty


def test_item_counts_skip_abilities_and_unloaded_games(history, heroes, items):
    sigil, burst, spirit, hex_ = 725153709, 1998374645, 968099481, 1813726886
    by_match = {
        history[0]["match_id"]: [sigil, burst, spirit, sigil],
        history[1]["match_id"]: [burst, hex_],
        history[2]["match_id"]: [sigil, burst],
        history[3]["match_id"]: None,  # failed to load
        history[4]["match_id"]: [],  # loaded, bought nothing
    }  # history[5] is missing: not loaded either
    frame = to_frame(history, heroes, by_match)

    result = item_counts(frame, items)

    assert result["loaded"] == 4 and result["total"] == 6
    assert result["counts"] == [
        (burst, "Mystic Burst", 3),
        (spirit, "Extra Spirit", 1),
        (hex_, "Slowing Hex", 1),
    ]
    assert item_counts(frame, items, top=1)["counts"] == [(burst, "Mystic Burst", 3)]


def test_item_counts_with_no_item_data(frame, items):
    result = item_counts(frame, items)

    assert result == {"counts": [], "loaded": 0, "total": 6}


def test_mode_names_with_unknown_fallback(frame):
    assert mode_name(1) == "Unranked"
    assert mode_name(4) == "Ranked"
    assert mode_name(99) == "Mode 99"
    assert mode_name(None) == "Mode None"
    assert frame["mode"].tolist() == [
        "Ranked",
        "Ranked",
        "Private Lobby",
        "Ranked",
        "Ranked",
        "Private Lobby",
    ]
    assert modes(frame) == ["Private Lobby", "Ranked"]


def test_unknown_mode_in_history_shows_fallback(history, heroes):
    frame = to_frame([dict(history[0], match_mode=42)], heroes)

    assert frame.iloc[0]["mode"] == "Mode 42"
    assert modes(frame) == ["Mode 42"]


def test_filtering_keeps_only_chosen_modes(frame):
    ranked = filter_modes(frame, {"Ranked"})

    assert len(ranked) == 4
    assert set(ranked["mode"]) == {"Ranked"}
    assert summary(ranked)["games"] == 4
    assert len(filter_modes(frame, ["Ranked", "Private Lobby"])) == 6


def test_filtering_to_no_modes_gives_empty_frame_with_zero_summary(frame):
    empty = filter_modes(frame, [])

    assert empty.empty
    assert list(empty.columns) == list(frame.columns)
    assert summary(empty)["games"] == 0
    assert summary(empty)["top_hero"] is None
    assert modes(empty) == []
