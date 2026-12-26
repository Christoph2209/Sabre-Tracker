"""ApiClient: the one shared way to call web services, with timeouts and polite retries.

Thread rule: call these functions only from worker threads, never from the Tk main
thread. One ``requests.Session`` is shared by the whole app; that is safe here because
every call is a read-only GET with no per-call session state.

The session is made on the first call, because loading requests slows the start of the app.

Keys go only in the ``headers`` argument, never in URLs or log text.
"""

import logging
import threading
import time

from sabre_tracker import libraries

log = logging.getLogger(__name__)

USER_AGENT = "SabreTracker"
MAX_TIMEOUT = 15
MAX_RETRIES = 3
DEFAULT_RETRY_WAIT = 2.0
MAX_RETRY_WAIT = 10.0

_session_lock = threading.Lock()
_session = None


def session():
    """Return the app's one session, made on first use. Not for the main thread."""
    global _session
    with _session_lock:
        if _session is None:
            new = libraries.requests().Session()
            new.headers["User-Agent"] = USER_AGENT
            _session = new
        return _session


def __getattr__(name):
    """``http.SESSION`` still names the shared session, without making it on import."""
    if name == "SESSION":
        return session()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class ApiError(Exception):
    """A web call failed. ``message`` is short text the tab can show to the user."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class ServiceUnavailable(ApiError):
    """The service could not be reached (offline, refused or timed out)."""

    def __init__(self, message="The service can't be reached right now. Try again later."):
        super().__init__(message)


class ServiceDelayed(ApiError):
    """The service kept answering HTTP 429 (rate limited) after every retry."""

    def __init__(self, message="The service is busy, so results are delayed. Try again soon."):
        super().__init__(message)


class ServiceError(ApiError):
    """The service answered with a non-2xx status other than 429."""

    def __init__(self, status, message=None):
        super().__init__(message or f"The service answered with an error (HTTP {status}).")
        self.status = status


def _retry_wait(response):
    """Seconds to wait before retrying a 429: Retry-After, else the default, capped."""
    raw = response.headers.get("Retry-After")
    try:
        wait = float(raw) if raw is not None else DEFAULT_RETRY_WAIT
    except ValueError:
        wait = DEFAULT_RETRY_WAIT
    return min(max(wait, 0.0), MAX_RETRY_WAIT)


def _get(url, params, headers, timeout, sleep):
    """GET with the shared session; retry 429s, map failures to ``ApiError`` subclasses."""
    timeout = min(timeout, MAX_TIMEOUT)
    requests = libraries.requests()
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = session().get(url, params=params, headers=headers, timeout=timeout)
        except (requests.ConnectionError, requests.Timeout) as e:
            log.warning("Request to %s failed: %s", url, e.__class__.__name__)
            raise ServiceUnavailable() from e
        if response.status_code != 429:
            break
        if attempt == MAX_RETRIES:
            log.warning("Still rate limited by %s after %d retries", url, MAX_RETRIES)
            raise ServiceDelayed()
        wait = _retry_wait(response)
        log.info("Rate limited by %s, waiting %.0fs", url, wait)
        sleep(wait)
    if not 200 <= response.status_code < 300:
        log.warning("Request to %s answered HTTP %s", url, response.status_code)
        raise ServiceError(response.status_code)
    return response


def get_json(url, params=None, headers=None, timeout=MAX_TIMEOUT, sleep=time.sleep):
    """GET ``url`` and return the parsed JSON body. Raises an ``ApiError`` subclass."""
    response = _get(url, params, headers, timeout, sleep)
    try:
        return response.json()
    except ValueError as e:
        raise ApiError("The service sent a reply that could not be read.") from e


def get_bytes(url, timeout=MAX_TIMEOUT, sleep=time.sleep):
    """GET ``url`` and return the raw body (used for images). Raises an ``ApiError`` subclass."""
    return _get(url, None, None, timeout, sleep).content
