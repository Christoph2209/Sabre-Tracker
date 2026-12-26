"""Tests for the saved Steam player: ID, name and picture address (FR1.6, FR1.7, FR7.2)."""

import json

import pytest

from sabre_tracker.settings import SavedPlayer, load_player, save_player

PLAYER = SavedPlayer(100200301, "Quiet Fox", "https://pictures.example/fox_full.jpg")


def test_saved_player_comes_back_whole(tmp_appdata):
    save_player(PLAYER)

    assert load_player() == PLAYER


def test_file_from_the_old_version_still_loads(tmp_appdata):
    (tmp_appdata / "settings.json").write_text('{"steam_account_id": 100200301}', "utf-8")

    assert load_player() == SavedPlayer(100200301, None, None)


def test_saving_only_an_id_forgets_the_previous_name_and_picture(tmp_appdata):
    save_player(PLAYER)

    save_player(SavedPlayer(100200302))

    assert load_player() == SavedPlayer(100200302, None, None)
    saved = json.loads((tmp_appdata / "settings.json").read_text("utf-8"))
    assert saved == {"steam_account_id": 100200302}


@pytest.mark.parametrize(
    ("name", "url"),
    [(12, 34), ("  \n ", "http://pictures.example/fox.jpg"), (None, "file:///c:/fox.jpg")],
)
def test_broken_name_and_picture_are_ignored(tmp_appdata, name, url):
    data = {"steam_account_id": 100200301, "steam_name": name, "steam_avatar_url": url}
    (tmp_appdata / "settings.json").write_text(json.dumps(data), "utf-8")

    assert load_player() == SavedPlayer(100200301, None, None)
