"""Tests for Settings: saved Steam ID, the Steam ID check, and runtime key lookup."""

import json

import pytest

from sabre_tracker import settings
from sabre_tracker.settings import (
    STEAM64_BASE,
    STEAM_ID_ERROR,
    SettingsError,
    SteamIdError,
    load_api_key,
    load_steam_id,
    parse_steam_id,
    save_steam_id,
)


def test_save_then_load_round_trip(tmp_appdata):
    save_steam_id(399289886)

    assert load_steam_id() == 399289886
    saved = json.loads((tmp_appdata / "settings.json").read_text(encoding="utf-8"))
    assert saved == {"steam_account_id": 399289886}


def test_missing_file_returns_none(tmp_appdata):
    assert load_steam_id() is None


def test_corrupt_json_returns_none(tmp_appdata):
    (tmp_appdata / "settings.json").write_text("{not json", encoding="utf-8")

    assert load_steam_id() is None


def test_save_overwrites_corrupt_file(tmp_appdata):
    (tmp_appdata / "settings.json").write_text("{not json", encoding="utf-8")

    save_steam_id(42)

    assert load_steam_id() == 42
    assert [p.name for p in tmp_appdata.iterdir()] == ["settings.json"]


def test_save_failure_raises_settings_error(tmp_appdata, monkeypatch):
    def broken_replace(src, dst):
        raise PermissionError("locked")

    monkeypatch.setattr(settings.os, "replace", broken_replace)

    with pytest.raises(SettingsError):
        save_steam_id(42)
    assert list(tmp_appdata.iterdir()) == []


def test_parse_accepts_short_friend_code():
    assert parse_steam_id(" 399289886 ") == 399289886


def test_parse_converts_steam64_id():
    assert parse_steam_id(str(STEAM64_BASE + 399289886)) == 399289886


@pytest.mark.parametrize(
    "text",
    ["abc123", "", "   ", "https://steamcommunity.com/id/someone", "0", "4294967296", "12.5"],
)
def test_parse_rejects_invalid_input(text):
    with pytest.raises(SteamIdError) as excinfo:
        parse_steam_id(text)
    assert str(excinfo.value) == STEAM_ID_ERROR
    assert "Steam ID" in str(excinfo.value)


def test_load_api_key_reads_temporary_env(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "# comment\nother_key=zzz\ndeadlock_api_key = 'test-value'\n", encoding="utf-8"
    )
    monkeypatch.setattr(settings, "_key_file_dir", lambda: tmp_path)

    assert load_api_key("deadlock_api_key") == "test-value"
    assert load_api_key("missing_key") is None


def test_load_api_key_without_file_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "_key_file_dir", lambda: tmp_path)

    assert load_api_key("deadlock_api_key") is None
