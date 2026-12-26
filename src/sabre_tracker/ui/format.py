"""Pure formatting helpers shared by every tab. No window code, safe to import in tests."""

import time


def compact(value):
    """Format a number short: ``1,284``, ``12.9K`` or ``4.2M``."""
    value = float(value or 0)
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if abs(value) >= 10_000:
        return f"{value / 1_000:.1f}K"
    return f"{value:,.0f}"


def format_duration(seconds):
    """Format seconds as ``m:ss`` (for example ``30:37``)."""
    seconds = max(int(seconds or 0), 0)
    return f"{seconds // 60}:{seconds % 60:02d}"


def time_ago(timestamp, now=None):
    """Say how long ago a Unix timestamp in seconds was: ``5m ago``, ``3h ago``, ``2d ago``.

    Returns an empty string when there is no timestamp.
    """
    if not timestamp:
        return ""
    now = time.time() if now is None else now
    delta = max(0.0, now - float(timestamp))
    if delta < 3600:
        return f"{int(delta // 60)}m ago"
    if delta < 86400:
        return f"{int(delta // 3600)}h ago"
    days = int(delta // 86400)
    return f"{days}d ago" if days < 30 else f"{days // 30}mo ago"


def current_streak(results):
    """Return ``(won, length)`` for the run of equal results at the start of ``results``.

    ``results`` goes from newest to oldest and holds true, false, or an empty value
    (``None`` or NaN) for a game with no result, which is skipped. With no results at all
    the answer is ``(None, 0)``.
    """
    won, length = None, 0
    for result in results:
        if result is None or result != result:  # NaN is the only value unequal to itself
            continue
        if won is None:
            won = bool(result)
        if bool(result) != won:
            break
        length += 1
    return won, length


def streak_text(won, length):
    """Say a streak in words: ``3 wins in a row``, or ``Lost the last game`` for one game."""
    if won is None or length < 1:
        return "No results yet"
    if length == 1:
        return "Won the last game" if won else "Lost the last game"
    return f"{length} {'wins' if won else 'losses'} in a row"


def count_up_values(final, steps):
    """The ``steps`` values a tile counts through: fast, then slower, ending on ``final``."""
    values = [final * (1 - (1 - step / steps) ** 3) for step in range(1, steps)]
    return [*values, final]


def kda_ratio(kills, deaths, assists):
    """Return (kills + assists) / deaths, counting zero deaths as one."""
    return (kills + assists) / max(deaths, 1)
