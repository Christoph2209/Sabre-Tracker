"""Shared helpers for U3 tests: a fake ``get_json``, fresh name caches, and League samples."""

import threading

import pytest

from sabre_tracker.games import league

PUUID = "fake-puuid-player-0001"
KEY = "test-key-not-real"


class FakeGetJson:
    """Stands in for ``http.get_json``: answers by URL, records each call, thread safe.

    ``routes`` maps a URL suffix to a body or to an exception to raise. Each call is kept
    in ``calls`` as ``(url, kwargs)`` so tests can check the headers and params.
    """

    def __init__(self, routes=None, default=None):
        self.routes = routes or {}
        self.default = default
        self.calls = []
        self._lock = threading.Lock()

    @property
    def urls(self):
        return [url for url, _ in self.calls]

    def __call__(self, url, **kwargs):
        with self._lock:
            self.calls.append((url, kwargs))
        answer = next(
            (body for suffix, body in self.routes.items() if url.endswith(suffix)), self.default
        )
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture(autouse=True)
def fresh_name_caches(monkeypatch):
    """Reset the in-memory champion and item caches so no test sees another's lists."""
    monkeypatch.setattr(league, "_champions_cache", None)
    monkeypatch.setattr(league, "_items_cache", None)


@pytest.fixture
def ranked(load_fixture):
    return load_fixture("league_match_ranked.json")


@pytest.fixture
def arena(load_fixture):
    return load_fixture("league_match_arena.json")


@pytest.fixture
def champions(load_fixture):
    return league.parse_champions(load_fixture("league_champions.json"))


@pytest.fixture
def items(load_fixture):
    return league.parse_items(load_fixture("league_items.json"))
