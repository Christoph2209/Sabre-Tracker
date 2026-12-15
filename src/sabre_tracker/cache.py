"""MatchCache: a local copy of each match's details, one folder per game.

Files live at ``<app data>/<game>/matches/<match_id>.json``, so IDs from different
games never collide. Writes are atomic, and a broken file counts as missing.
"""

import json
import logging

from sabre_tracker.settings import app_data_dir, write_json_atomic

log = logging.getLogger(__name__)


def _safe_name(value):
    """Keep only letters, digits, ``_`` and ``-`` so an ID can never escape its folder."""
    safe = "".join(c for c in str(value) if c.isascii() and (c.isalnum() or c in "_-"))
    if not safe:
        raise ValueError(f"Not a usable cache name: {value!r}")
    return safe


class MatchCache:
    """Per-game match JSON cache on disk."""

    def __init__(self, game):
        self.game = _safe_name(game)

    @property
    def folder(self):
        """The folder holding this game's cached matches (read at call time)."""
        return app_data_dir() / self.game / "matches"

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
