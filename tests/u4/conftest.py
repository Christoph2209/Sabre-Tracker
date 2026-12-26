"""Shared helpers for U4 tests: a fake ``get_json``, a fresh hero list, and Dota samples."""

import threading

import pytest

from sabre_tracker.games import dota

# Made up for the tests; not a real player.
ACCOUNT_ID = 123456789


class FakeGetJson:
    """Stands in for ``http.get_json``: answers by URL, records each call, thread safe.

    ``routes`` maps a URL suffix to a body or to an exception to raise. Each call is kept
    in ``calls`` as ``(url, kwargs)`` so tests can check the request parameters.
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
def fresh_hero_cache(monkeypatch):
    """Reset the in-memory hero list so no test sees another's heroes."""
    monkeypatch.setattr(dota, "_heroes_cache", None)


@pytest.fixture
def matches(load_fixture):
    return load_fixture("dota_matches.json")


@pytest.fixture
def heroes(load_fixture):
    return dota.parse_heroes(load_fixture("dota_heroes.json"))
