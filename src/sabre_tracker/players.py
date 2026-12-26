"""Players: finding a Steam player by name, shared by the Deadlock and Dota 2 tabs.

Decides whether typed text is a Steam ID or a name, and turns a game service's search
reply into rows for the player list. Names and picture addresses are written by other
people, so they are cleaned here before anything shows or loads them. Each game module
has its own ``search_players`` that calls its own service.
"""

import logging
from dataclasses import dataclass

from sabre_tracker.http import ApiError, ServiceDelayed, ServiceError, ServiceUnavailable
from sabre_tracker.settings import (
    SavedPlayer,
    SettingsError,
    clean_name,
    clean_picture_url,
    is_account_id,
    parse_steam_id,
    save_player,
)

log = logging.getLogger(__name__)

MAX_RESULTS = 20
EMPTY_BOX_TEXT = "Type a Steam name, friend code or 17-digit Steam ID first."
FRIEND_CODE_TIP = "You can also search with a Steam friend code, which can still show saved games."


class NoPlayersFound(Exception):
    """The service knows no player with this name."""

    def __init__(self, name):
        super().__init__(f"No player found with the name “{name}”.")
        self.message = str(self)


@dataclass(frozen=True)
class PlayerMatch:
    """One player found by name. ``detail`` is recent activity as text, or empty."""

    account_id: int
    name: str
    avatar_url: str | None = None
    detail: str = ""


def is_steam_id_text(text):
    """True when the text is only digits (ignoring spaces), so it is an ID and not a name."""
    digits = "".join((text or "").split())
    return digits.isascii() and digits.isdigit()


def box_text(player):
    """What the search box shows for a remembered player: the name, else the ID."""
    return player.name or str(player.account_id)


def player_to_load(text, filled, saved):
    """Return the ``SavedPlayer`` to load at once, or ``None`` when a name search is needed.

    ``filled`` is the player the app put in the box and nobody has edited since (or
    ``None``); ``saved`` is the player in the settings file, whose name and picture are
    reused when their ID is typed. Raises ``ValueError`` for an empty box and
    ``SteamIdError`` for digits that are not a Steam ID.
    """
    if not (text or "").strip():
        raise ValueError(EMPTY_BOX_TEXT)
    if filled is not None and text == box_text(filled):
        return filled
    if not is_steam_id_text(text):
        return None
    account_id = parse_steam_id(text)
    if saved is not None and saved.account_id == account_id:
        return saved
    return SavedPlayer(account_id)


def search_name(text):
    """Return the typed name ready to send. Raises ``ValueError`` when nothing is left."""
    name = clean_name(text)
    if not name:
        raise ValueError("Type a Steam name to search for.")
    return name


def parse_players(reply, name, detail_for, limit=MAX_RESULTS):
    """Turn a search reply into at most ``limit`` ``PlayerMatch`` rows, in the reply's order.

    ``detail_for`` turns one raw entry into its activity text. Rows without a usable
    account ID are skipped, and so are repeats. Raises ``NoPlayersFound`` for an empty
    reply and ``ApiError`` when the reply cannot be used.
    """
    if not isinstance(reply, list):
        raise ApiError("The player search sent an unexpected reply.")
    if not reply:
        raise NoPlayersFound(name)
    found = {}
    for entry in reply:
        account_id = entry.get("account_id") if isinstance(entry, dict) else None
        if not is_account_id(account_id):
            log.warning("Skipping a player search row without a usable account ID")
            continue
        if account_id in found:
            continue
        shown = clean_name(entry.get("personaname")) or f"Steam account {account_id}"
        picture = clean_picture_url(entry.get("avatarfull"))
        found[account_id] = PlayerMatch(account_id, shown, picture, detail_for(entry))
        if len(found) == limit:
            break
    if not found:
        raise ApiError("The player search sent an unexpected reply.")
    return list(found.values())


def load_then_remember(player, load):
    """Return ``(load(), warning)`` and save the player, but only once ``load`` succeeded.

    A failed load raises and leaves the saved player alone. ``warning`` is ``None`` unless
    the settings file could not be written.
    """
    loaded = load()
    try:
        save_player(player)
    except SettingsError as e:
        log.warning("%s", e)
        return loaded, "This player could not be saved, so they won't be filled in next time."
    return loaded, None


def describe_search_error(error, service):
    """Return ``(message, next_step)`` for a failed name search on ``service``."""
    if isinstance(error, NoPlayersFound):
        return (
            error.message,
            "Check the spelling, or search with the player's Steam friend code instead.",
        )
    if isinstance(error, ServiceUnavailable):
        return (
            f"The {service} player search can't be reached or is too slow right now.",
            f"Check your internet connection and try again. {FRIEND_CODE_TIP}",
        )
    if isinstance(error, ServiceDelayed):
        return (
            f"The {service} player search is busy right now.",
            f"Wait a minute, then try again. {FRIEND_CODE_TIP}",
        )
    if isinstance(error, ServiceError):
        return (
            f"The {service} player search answered with an error (HTTP {error.status}).",
            f"Try again later. {FRIEND_CODE_TIP}",
        )
    if isinstance(error, ApiError):
        return (error.message, f"Try again later. {FRIEND_CODE_TIP}")
    return ("Something went wrong searching for that name.", f"Try again. {FRIEND_CODE_TIP}")
