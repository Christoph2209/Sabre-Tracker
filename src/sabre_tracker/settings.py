"""Settings: the saved Steam player, the one Steam ID check, and runtime API keys.

The player's Steam ID, name and picture address live in ``settings.json`` in the app data
folder. API keys are read at call time from a ``.env`` file next to the ``.exe`` (or in
``src/`` when run from source). Keys are never bundled, logged or stored anywhere else.
"""

import json
import logging
import os
import sys
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

log = logging.getLogger(__name__)

APP_FOLDER_NAME = "SabreTracker"
SETTINGS_FILE = "settings.json"
STEAM_ID_KEY = "steam_account_id"
STEAM_NAME_KEY = "steam_name"
STEAM_AVATAR_KEY = "steam_avatar_url"
MAX_NAME_LENGTH = 64  # Steam allows 32 characters
# Unicode categories never shown in a name: control, format, surrogate and private use.
HIDDEN_CATEGORIES = ("Cc", "Cf", "Cs", "Co")

STEAM64_BASE = 76561197960265728
MAX_ACCOUNT_ID = 4294967295
STEAM_ID_ERROR = "Steam ID must be digits: your Steam friend code or 17-digit Steam ID"

KEY_FILE_NAME = ".env"
RIOT_KEY_NAME = "riot_api_key"
# Display names for the keys the app knows, used in the "no key" message.
KEY_LABELS = {RIOT_KEY_NAME: "Riot API key"}


class SettingsError(Exception):
    """The settings file could not be saved."""


class SteamIdError(ValueError):
    """The text typed in the Steam ID box is not a valid Steam ID."""


class MissingApiKey(Exception):
    """An API key is not set. ``message`` names the key and the file it goes in."""

    def __init__(self, name, path):
        label = KEY_LABELS.get(name, f"API key '{name}'")
        message = f"No {label} found. Add a line {name}=<your key> to {path}."
        super().__init__(message)
        self.name = name
        self.path = path
        self.message = message


@dataclass(frozen=True)
class SavedPlayer:
    """The Steam player shown last: ID, and the name and picture address when known."""

    account_id: int
    name: str | None = None
    avatar_url: str | None = None


def app_data_dir():
    """Return the app data folder (``SABRE_TRACKER_HOME`` overrides it, for tests)."""
    override = os.environ.get("SABRE_TRACKER_HOME")
    if override:
        return Path(override)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / APP_FOLDER_NAME
    return Path.home() / ".sabretracker"


def write_json_atomic(path, data):
    """Write JSON to a temp file in the same folder, then replace the target in one step."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def _read_settings():
    """Return the settings dict, or an empty dict when the file is missing or broken."""
    path = app_data_dir() / SETTINGS_FILE
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        log.warning("Ignoring unreadable settings file %s: %s", path, e)
        return {}
    return data if isinstance(data, dict) else {}


def is_account_id(value):
    """True when ``value`` is a whole number in the 32-bit Steam account ID range."""
    if isinstance(value, bool) or not isinstance(value, int):
        return False
    return 1 <= value <= MAX_ACCOUNT_ID


def clean_name(value):
    """Return ``value`` as one tidy line of at most ``MAX_NAME_LENGTH`` characters.

    Steam names are written by other people, so control and direction-changing characters
    are dropped. Anything that is not text becomes an empty string.
    """
    if not isinstance(value, str):
        return ""
    spaced = "".join(" " if c.isspace() else c for c in value)
    shown = "".join(c for c in spaced if unicodedata.category(c) not in HIDDEN_CATEGORIES)
    return " ".join(shown.split())[:MAX_NAME_LENGTH].rstrip()


def clean_picture_url(value):
    """Return ``value`` when it is an ``https`` web address, else ``None``."""
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value.strip())
    except ValueError:
        return None
    return value.strip() if parts.scheme == "https" and parts.hostname else None


def load_player():
    """Return the ``SavedPlayer``, or ``None`` when no valid Steam account ID is saved.

    A file from an older version holds only the ID. A broken name or picture is ignored.
    """
    data = _read_settings()
    account_id = data.get(STEAM_ID_KEY)
    if not is_account_id(account_id):
        return None
    name = clean_name(data.get(STEAM_NAME_KEY)) or None
    return SavedPlayer(account_id, name, clean_picture_url(data.get(STEAM_AVATAR_KEY)))


def save_player(player):
    """Save the player shown last. Raises ``SettingsError`` when the file cannot be written.

    A player without a name or picture removes the previous player's name or picture.
    """
    data = _read_settings()
    data[STEAM_ID_KEY] = int(player.account_id)
    for key, value in ((STEAM_NAME_KEY, player.name), (STEAM_AVATAR_KEY, player.avatar_url)):
        if value:
            data[key] = value
        else:
            data.pop(key, None)
    try:
        write_json_atomic(app_data_dir() / SETTINGS_FILE, data)
    except OSError as e:
        raise SettingsError(f"Could not save your Steam ID: {e}") from e


def load_steam_id():
    """Return the saved 32-bit Steam account ID, or ``None`` when none is saved."""
    player = load_player()
    return player.account_id if player else None


def save_steam_id(account_id):
    """Save a player known only by ID. Raises ``SettingsError`` when it cannot be written."""
    save_player(SavedPlayer(int(account_id)))


def parse_steam_id(text):
    """Turn typed text into a 32-bit Steam account ID, converting a Steam64 ID.

    Raises ``SteamIdError`` with a message naming the field when the text is not valid.
    """
    digits = "".join((text or "").split())
    if not digits or not (digits.isascii() and digits.isdigit()):
        raise SteamIdError(STEAM_ID_ERROR)
    value = int(digits)
    if len(digits) == 17 and value >= STEAM64_BASE:
        value -= STEAM64_BASE
    if not 1 <= value <= MAX_ACCOUNT_ID:
        raise SteamIdError(STEAM_ID_ERROR)
    return value


def _key_file_dir():
    """Folder holding the ``.env`` key file: next to the ``.exe``, or ``src/`` from source."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def key_file_path():
    """Return the path of the ``.env`` file that ``load_api_key`` reads."""
    return _key_file_dir() / KEY_FILE_NAME


def load_api_key(name):
    """Return the API key called ``name`` from the ``.env`` file, or ``None`` when absent.

    The file is read at call time. The value is never logged.
    """
    path = key_file_path()
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return None
    except OSError as e:
        log.warning("Could not read the key file %s: %s", path, e.__class__.__name__)
        return None
    for line in lines:
        key, sep, value = line.strip().partition("=")
        if sep and key.strip() == name:
            value = value.strip().strip("'\"")
            return value or None
    return None


def require_api_key(name):
    """Return the API key called ``name``, or raise ``MissingApiKey`` saying where it goes.

    The value is never logged.
    """
    value = load_api_key(name)
    if not value:
        raise MissingApiKey(name, key_file_path())
    return value
