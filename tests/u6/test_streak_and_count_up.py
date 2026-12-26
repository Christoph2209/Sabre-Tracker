"""Tests for the player's current streak and the tiles' count-up (FR4.1, FR4.4, FR6.2)."""

import pytest

from sabre_tracker.ui.format import count_up_values, current_streak, streak_text

NAN = float("nan")


@pytest.mark.parametrize(
    ("newest_first", "expected"),
    [
        ([True, True, True, False, True], (True, 3)),
        ([False, False, True], (False, 2)),
        ([None, True, NAN, True, False], (True, 2)),
        ([None, NAN], (None, 0)),
        ([], (None, 0)),
    ],
)
def test_streak_counts_back_from_the_newest_game_with_a_result(newest_first, expected):
    assert current_streak(newest_first) == expected


@pytest.mark.parametrize(
    ("won", "length", "expected"),
    [
        (True, 3, "3 wins in a row"),
        (False, 2, "2 losses in a row"),
        (True, 1, "Won the last game"),
        (False, 1, "Lost the last game"),
        (None, 0, "No results yet"),
    ],
)
def test_streak_text(won, length, expected):
    assert streak_text(won, length) == expected


@pytest.mark.parametrize("final", [0.0, 0.1 + 0.2, 2 / 3, 32202.75])
def test_count_up_rises_to_exactly_the_final_value(final):
    values = count_up_values(final, 20)

    assert len(values) == 20
    assert values == sorted(values)
    assert values[-1] == final
