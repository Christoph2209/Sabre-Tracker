"""Tests for the League stats: summary tiles, most-bought items, queue and role names."""

import pandas as pd
import pytest

from sabre_tracker.games import league
from sabre_tracker.games.league import COLUMNS, item_counts, summary, to_frame
from tests.u3.conftest import PUUID


def _row(**overrides):
    """A plain LeagueMatch row with sensible numbers, changed by ``overrides``."""
    row = {
        "match_id": "NA1_1",
        "win": True,
        "kills": 5,
        "deaths": 2,
        "assists": 5,
        "champion_id": 222,
        "champion": "Jinx",
        "role": "BOTTOM",
        "queue_id": 420,
        "minions": 200,
        "total_damage_dealt": 20000,
        "items": [],
        "game_duration": 1200,
        "game_end": 1766300000,
    }
    row.update(overrides)
    return row


def _frame(*rows):
    return pd.DataFrame(list(rows), columns=COLUMNS)


def test_summary_numbers_on_two_games():
    frame = _frame(
        _row(match_id="NA1_2", win=True, kills=10, deaths=0, assists=6, minions=240,
             total_damage_dealt=30000, game_duration=1800),
        _row(match_id="NA1_1", win=False, kills=2, deaths=0, assists=2, minions=120,
             total_damage_dealt=10000, game_duration=1200, champion="Ahri", champion_id=103),
    )  # fmt: skip

    stats = summary(frame)

    assert (stats["games"], stats["wins"], stats["losses"]) == (2, 1, 1)
    assert stats["win_rate"] == pytest.approx(0.5)
    assert stats["kda"] == pytest.approx(20.0)  # (12 + 8) / max(0, 1)
    assert (stats["avg_kills"], stats["avg_deaths"], stats["avg_assists"]) == (6.0, 0.0, 4.0)
    assert stats["cs_per_min"] == pytest.approx(360 / 50)  # 3000 s is 50 minutes
    assert stats["cs_per_game"] == pytest.approx(180)
    assert stats["damage_per_game"] == pytest.approx(20000)
    assert stats["damage_per_min"] == pytest.approx(40000 / 50)
    # One game each: the champion with more wins is the most played.
    assert stats["top_champion"] == "Jinx"
    assert (stats["top_champion_games"], stats["top_champion_win_rate"]) == (1, 1.0)


def test_most_played_counts_games_then_wins():
    frame = _frame(
        _row(champion="Ahri", win=False),
        _row(champion="Ahri", win=True),
        _row(champion="Jinx", win=True),
    )

    stats = summary(frame)

    assert stats["top_champion"] == "Ahri"
    assert stats["top_champion_games"] == 2
    assert stats["top_champion_win_rate"] == pytest.approx(0.5)


def test_empty_frame_gives_zeros():
    stats = summary(_frame())

    assert stats["games"] == 0 and stats["win_rate"] == 0.0
    assert stats["kda"] == 0.0 and stats["cs_per_min"] == 0.0
    assert stats["top_champion"] is None and stats["top_champion_games"] == 0
    assert item_counts(_frame()) == []


def test_item_counts_skip_wards_trinkets_and_empty_slots():
    frame = _frame(
        _row(items=[3031, 3340, 6672, 0]),
        _row(items=[3031, 2055, 3363]),
        _row(items=[3364, None]),
        _row(items=[]),
    )

    assert item_counts(frame) == [(3031, 2), (6672, 1)]


def test_item_counts_keep_the_top_twelve():
    frame = _frame(
        _row(items=list(range(1, 16))),
        _row(items=[15, 14]),
    )

    counted = item_counts(frame)

    assert len(counted) == 12
    assert set(counted[:2]) == {(14, 2), (15, 2)}
    assert item_counts(frame, top=3)[2][1] == 1


def test_arena_row_does_not_break_the_summary(ranked, arena, champions):
    frame = to_frame([ranked, arena], PUUID, champions)

    stats = summary(frame)

    assert stats["games"] == 2 and stats["wins"] == 2
    assert stats["kda"] == pytest.approx((11 + 9 + 7 + 3) / (2 + 4))
    assert stats["cs_per_game"] == pytest.approx((243 + 0) / 2)
    assert league.role_name(frame.iloc[1]["role"]) == ""
    assert league.queue_name(frame.iloc[1]["queue_id"]) == "Arena"


def test_missing_numbers_are_skipped_not_counted_as_zero():
    frame = _frame(_row(minions=100, total_damage_dealt=None), _row(minions=None))

    stats = summary(frame)

    assert stats["cs_per_game"] == pytest.approx(100)
    assert stats["damage_per_game"] == pytest.approx(20000)


def test_queue_and_role_names_match_the_old_tab():
    assert league.queue_name(420) == "Ranked Solo"
    assert league.queue_name(1700) == "Arena"
    assert league.queue_name(12345) == "Game"
    assert league.role_name("UTILITY") == "Support"
    assert league.role_name("") == ""
