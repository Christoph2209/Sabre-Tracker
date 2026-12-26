"""Shared helpers for U2 tests: a fake ``get_json`` and fresh in-memory asset caches."""

import threading

import pytest

from sabre_tracker.games import deadlock

ACCOUNT_ID = 399289886


class FakeGetJson:
    """Stands in for ``http.get_json``: answers by URL, records each URL, thread safe.

    ``routes`` maps a URL suffix to a body or to an exception to raise.
    """

    def __init__(self, routes=None, default=None):
        self.routes = routes or {}
        self.default = default
        self.urls = []
        self._lock = threading.Lock()

    def __call__(self, url, **kwargs):
        with self._lock:
            self.urls.append(url)
        answer = next(
            (body for suffix, body in self.routes.items() if url.endswith(suffix)), self.default
        )
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture(autouse=True)
def fresh_asset_caches(monkeypatch):
    """Reset the in-memory hero and item caches so no test sees another's assets."""
    monkeypatch.setattr(deadlock, "_heroes_cache", None)
    monkeypatch.setattr(deadlock, "_items_cache", None)


@pytest.fixture
def history(load_fixture):
    return load_fixture("deadlock_match_history.json")


@pytest.fixture
def heroes(load_fixture):
    return deadlock.parse_heroes(load_fixture("deadlock_heroes.json"))


@pytest.fixture
def items(load_fixture):
    return deadlock.parse_items(load_fixture("deadlock_items.json"))


@pytest.fixture
def metadata(load_fixture):
    return load_fixture("deadlock_match_metadata.json")
