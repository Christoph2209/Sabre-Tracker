"""MatchCache: a local copy of each match's details, one folder per game.

Files live at ``<app data>/<game>/matches/<match_id>.json``, so IDs from different
games never collide. Each game can also keep a saved list of a player's recent games at
``<app data>/<game>/players/<player_id>.json``, shown when the service is down. Writes
are atomic, and a broken file counts as missing.
"""

import json
import logging
import time

from sabre_tracker.settings import app_data_dir, write_json_atomic

log = logging.getLogger(__name__)


def _safe_name(value):
    """Keep only letters, digits, ``_`` and ``-`` so an ID can never escape its folder."""
    safe = "".join(c for c in str(value) if c.isascii() and (c.isalnum() or c in "_-"))
    if not safe:
        raise ValueError(f"Not a usable cache name: {value!r}")
    return safe


class MatchCache:
    """Per-game match JSON cache on disk.

    ``kind`` names the folder, so other data about a match (its ``lobbies`` or
    ``timelines``) is never mixed up with the match itself.
    """

    def __init__(self, game, kind="matches"):
        self.game = _safe_name(game)
        self.kind = _safe_name(kind)

    @property
    def folder(self):
        """The folder holding this game's cached files of this kind (read at call time)."""
        return app_data_dir() / self.game / self.kind

    def _path(self, match_id):
        return self.folder / f"{_safe_name(match_id)}.json"

    def get(self, match_id):
        """Return the cached match JSON, or ``None`` when missing or unreadable."""
        path = self._path(match_id)
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as e:
            log.warning("Ignoring unreadable cached match %s: %s", path, e)
            return None

    def put(self, match_id, data):
        """Save the match JSON atomically. Raises ``OSError`` when it cannot be written."""
        write_json_atomic(self._path(match_id), data)

    # -------------------------------
    # Saved player game lists (PlayerGameList)
    # -------------------------------
    @property
    def players_folder(self):
        """The folder holding this game's saved player game lists (read at call time)."""
        return app_data_dir() / self.game / "players"

    def _player_path(self, player_id):
        """Path of a player's saved list. Raises ``ValueError`` for an unsafe player ID."""
        text = str(player_id)
        if _safe_name(text) != text:
            raise ValueError(f"Not a usable player ID: {player_id!r}")
        return self.players_folder / f"{text}.json"

    def save_player_games(self, player_id, matches, now=None):
        """Save a player's raw match-history entries atomically, with the time saved.

        Writes ``match_ids``, ``matches`` and ``saved_at`` (Unix seconds). Raises
        ``ValueError`` for an unsafe player ID and ``OSError`` when it cannot be written.
        """
        matches = list(matches)
        data = {
            "match_ids": [m.get("match_id") for m in matches if isinstance(m, dict)],
            "matches": matches,
            "saved_at": int(time.time() if now is None else now),
        }
        write_json_atomic(self._player_path(player_id), data)

    def load_player_games(self, player_id):
        """Return ``(matches, saved_at)``, or ``None`` when missing, broken or the wrong shape."""
        path = self._player_path(player_id)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as e:
            log.warning("Ignoring unreadable saved game list %s: %s", path, e)
            return None
        if not isinstance(data, dict):
            log.warning("Ignoring saved game list with the wrong shape: %s", path)
            return None
        matches, saved_at = data.get("matches"), data.get("saved_at")
        if (
            not isinstance(matches, list)
            or not all(isinstance(m, dict) for m in matches)
            or isinstance(saved_at, bool)
            or not isinstance(saved_at, (int, float))
        ):
            log.warning("Ignoring saved game list with the wrong shape: %s", path)
            return None
        return matches, saved_at
