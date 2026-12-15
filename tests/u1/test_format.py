"""Tests for the pure formatting helpers."""

import pytest

from sabre_tracker.ui.format import compact, format_duration, kda_ratio, time_ago

NOW = 1_800_000_000


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0, "0"), (1284, "1,284"), (12_900, "12.9K"), (4_200_000, "4.2M"), (None, "0")],
)
def test_compact(value, expected):
    assert compact(value) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(1837, "30:37"), (59, "0:59"), (0, "0:00"), (None, "0:00"), (-5, "0:00")],
)
def test_format_duration(seconds, expected):
    assert format_duration(seconds) == expected


@pytest.mark.parametrize(
    ("ago", "expected"),
    [(5 * 60, "5m ago"), (3 * 3600, "3h ago"), (2 * 86400, "2d ago"), (65 * 86400, "2mo ago")],
)
def test_time_ago(ago, expected):
    assert time_ago(NOW - ago, now=NOW) == expected


def test_time_ago_empty_and_future():
    assert time_ago(None, now=NOW) == ""
    assert time_ago(NOW + 100, now=NOW) == "0m ago"


def test_kda_ratio():
    assert kda_ratio(5, 5, 10) == 3.0
    assert kda_ratio(9, 0, 16) == 25.0
