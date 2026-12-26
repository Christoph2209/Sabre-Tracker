"""Tests for the Riot key lookup: ``require_api_key`` and the ``MissingApiKey`` message.

Every test writes its own ``.env`` in ``tmp_path``; the real ``src/.env`` is never read.
"""

import pytest

from sabre_tracker import settings
from sabre_tracker.settings import (
    RIOT_KEY_NAME,
    MissingApiKey,
    key_file_path,
    require_api_key,
)


@pytest.fixture
def key_dir(tmp_path, monkeypatch):
    """Point the key folder at a temporary folder."""
    monkeypatch.setattr(settings, "_key_file_dir", lambda: tmp_path)
    return tmp_path


def test_present_key_is_returned(key_dir):
    (key_dir / ".env").write_text(f"other=1\n{RIOT_KEY_NAME}=RGAPI-test-value\n", encoding="utf-8")

    assert require_api_key(RIOT_KEY_NAME) == "RGAPI-test-value"


def test_key_file_path_is_env_in_key_folder(key_dir):
    assert key_file_path() == key_dir / ".env"


def test_missing_file_raises(key_dir):
    with pytest.raises(MissingApiKey):
        require_api_key(RIOT_KEY_NAME)


def test_file_without_the_key_raises(key_dir):
    (key_dir / ".env").write_text("deadlock_api_key=abc\n", encoding="utf-8")

    with pytest.raises(MissingApiKey):
        require_api_key(RIOT_KEY_NAME)


@pytest.mark.parametrize(
    "line", [f"{RIOT_KEY_NAME}=", f"{RIOT_KEY_NAME} = ''", f"{RIOT_KEY_NAME}= "]
)
def test_empty_value_raises(key_dir, line):
    (key_dir / ".env").write_text(line + "\n", encoding="utf-8")

    with pytest.raises(MissingApiKey):
        require_api_key(RIOT_KEY_NAME)


def test_message_names_the_key_and_the_file(key_dir):
    with pytest.raises(MissingApiKey) as excinfo:
        require_api_key(RIOT_KEY_NAME)

    message = str(excinfo.value)
    assert message == excinfo.value.message
    assert "Riot API key" in message
    assert f"{RIOT_KEY_NAME}=<your key>" in message
    assert str(key_dir / ".env") in message
    assert excinfo.value.name == RIOT_KEY_NAME
    assert excinfo.value.path == key_dir / ".env"


def test_unknown_key_name_is_still_named(key_dir):
    with pytest.raises(MissingApiKey) as excinfo:
        require_api_key("some_key")

    assert "'some_key'" in excinfo.value.message
