"""Tests for ApiClient: retries, typed errors and timeouts, with a fake session and no network."""

import pytest
import requests

from sabre_tracker import http
from sabre_tracker.http import (
    MAX_RETRY_WAIT,
    ServiceDelayed,
    ServiceError,
    ServiceUnavailable,
    get_bytes,
    get_json,
)


class FakeResponse:
    """The parts of ``requests.Response`` the client reads."""

    def __init__(self, status_code=200, body=None, headers=None, content=b""):
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}
        self.content = content

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


class FakeGet:
    """Plays back scripted responses (or raises scripted errors) and records each call."""

    def __init__(self, *script):
        self.script = list(script)
        self.calls = []

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def fake_get(monkeypatch):
    def install(*script):
        fake = FakeGet(*script)
        monkeypatch.setattr(http.SESSION, "get", fake)
        return fake

    return install


@pytest.fixture
def sleeps():
    """A no-op sleep that records each requested wait (use ``sleeps.append``)."""
    return []


def test_ok_returns_json(fake_get, sleeps):
    fake = fake_get(FakeResponse(200, [{"match_id": 1}]))

    assert get_json("https://example.test/x", sleep=sleeps.append) == [{"match_id": 1}]
    assert len(fake.calls) == 1
    assert sleeps == []


def test_429_then_ok_retries_once_and_honours_retry_after(fake_get, sleeps):
    fake = fake_get(FakeResponse(429, headers={"Retry-After": "3"}), FakeResponse(200, {"ok": 1}))

    assert get_json("https://example.test/x", sleep=sleeps.append) == {"ok": 1}
    assert len(fake.calls) == 2
    assert sleeps == [3.0]


def test_429_without_retry_after_uses_default_and_cap(fake_get, sleeps):
    fake_get(
        FakeResponse(429),
        FakeResponse(429, headers={"Retry-After": "120"}),
        FakeResponse(200, {"ok": 1}),
    )

    get_json("https://example.test/x", sleep=sleeps.append)

    assert sleeps == [2.0, MAX_RETRY_WAIT]


def test_four_429s_raise_service_delayed(fake_get, sleeps):
    fake = fake_get(*[FakeResponse(429, headers={"Retry-After": "1"}) for _ in range(4)])

    with pytest.raises(ServiceDelayed):
        get_json("https://example.test/x", sleep=sleeps.append)
    assert len(fake.calls) == 4
    assert sleeps == [1.0, 1.0, 1.0]


def test_timeout_raises_service_unavailable(fake_get, sleeps):
    fake_get(requests.Timeout("slow"))

    with pytest.raises(ServiceUnavailable) as excinfo:
        get_json("https://example.test/x", sleep=sleeps.append)
    assert excinfo.value.message


def test_connection_error_raises_service_unavailable(fake_get, sleeps):
    fake_get(requests.ConnectionError("offline"))

    with pytest.raises(ServiceUnavailable):
        get_json("https://example.test/x", sleep=sleeps.append)


def test_500_raises_service_error_with_status(fake_get, sleeps):
    fake_get(FakeResponse(500))

    with pytest.raises(ServiceError) as excinfo:
        get_json("https://example.test/x", sleep=sleeps.append)
    assert excinfo.value.status == 500
    assert sleeps == []


def test_timeout_and_headers_are_passed_through(fake_get, sleeps):
    fake = fake_get(FakeResponse(200, {}))

    get_json(
        "https://example.test/x",
        params={"a": 1},
        headers={"X-Key": "k"},
        timeout=7,
        sleep=sleeps.append,
    )

    url, kwargs = fake.calls[0]
    assert url == "https://example.test/x"
    assert kwargs == {"params": {"a": 1}, "headers": {"X-Key": "k"}, "timeout": 7}


def test_timeout_is_capped_at_15_seconds(fake_get, sleeps):
    fake = fake_get(FakeResponse(200, {}))

    get_json("https://example.test/x", timeout=60, sleep=sleeps.append)

    assert fake.calls[0][1]["timeout"] == 15


def test_get_bytes_returns_body(fake_get, sleeps):
    fake_get(FakeResponse(200, content=b"\x89PNG"))

    assert get_bytes("https://example.test/icon.png", sleep=sleeps.append) == b"\x89PNG"


def test_session_sends_user_agent():
    assert http.SESSION.headers["User-Agent"] == "SabreTracker"
