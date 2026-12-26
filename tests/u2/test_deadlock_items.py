"""Tests for Deadlock items: shop-item rule, purchase order, caching and the thread pool."""

import pytest

from sabre_tracker.cache import MatchCache
from sabre_tracker.games import deadlock
from sabre_tracker.games.deadlock import (
    DeadlockItem,
    fetch_items,
    fetch_match_items,
    item_for,
    load_items,
    shop_item_ids,
    to_frame,
)
from sabre_tracker.http import ApiError, ServiceUnavailable
from tests.u2.conftest import ACCOUNT_ID, FakeGetJson

MATCH_ID = 154923513
PLAYER_ITEMS = [
    725153709,
    1998374645,
    2006773718,
    968099481,
    147493976,
    754480263,
    7409189,
    494112189,
    1813726886,
    3970837787,
    3731635960,
    876563814,
    395944548,
    2121044373,
    3270001687,
    3261353684,
    2519598785,
]
ABILITIES = {725153709, 2006773718, 147493976, 494112189}


def test_shop_items_kept_and_ability_upgrades_dropped(items):
    assert items[1998374645] == DeadlockItem(
        1998374645,
        "Mystic Burst",
        "https://assets-bucket.deadlock-api.com/assets-api-res/images/items/spirit/mystic_burst.png",
        True,
    )
    assert not items[725153709].is_shop_item  # ability
    assert not items[1248737459].is_shop_item  # upgrade that is not sold in the shop
    assert items[725153709].icon_url.endswith("fencer_sigil.png")  # falls back to image

    kept = shop_item_ids(PLAYER_ITEMS, items)

    assert kept == [i for i in PLAYER_ITEMS if i not in ABILITIES]


def test_unknown_item_falls_back_to_id(items):
    assert item_for(42, items) == DeadlockItem(42, "Item 42", None, False)
    assert shop_item_ids([42, 725153709], items) == [42]


def test_bad_asset_entries_are_skipped():
    parsed = deadlock.parse_items([{"name": "no id"}, {"id": "x"}, {"id": 9, "type": "upgrade"}])

    assert parsed == {9: DeadlockItem(9, "Item 9", None, False)}
    assert deadlock.parse_items({"not": "a list"}) == {}


def test_fetch_items_loads_once(load_fixture):
    fake = FakeGetJson(default=load_fixture("deadlock_items.json"))

    first = fetch_items(get_json=fake)
    second = fetch_items(get_json=fake)

    assert first is second and len(first) == 18
    assert fake.urls == ["https://api.deadlock-api.com/v1/assets/items"]


def test_player_items_in_purchase_order_once_each(tmp_appdata, metadata):
    cache = MatchCache("deadlock")
    fake = FakeGetJson(default=metadata)

    assert fetch_match_items(MATCH_ID, ACCOUNT_ID, cache, fake) == PLAYER_ITEMS
    # The other player's list is out of time order in the real reply and repeats an item.
    other = fetch_match_items(MATCH_ID, 895035338, cache, fake)
    assert other == [1235098866, 3862866912, 334300056, 2240607294, 3190606822]


def test_fresh_game_is_fetched_once_and_saved(tmp_appdata, metadata):
    cache = MatchCache("deadlock")
    fake = FakeGetJson(default=metadata)

    fetch_match_items(MATCH_ID, ACCOUNT_ID, cache, fake)
    fetch_match_items(MATCH_ID, ACCOUNT_ID, cache, fake)

    assert fake.urls == [f"https://api.deadlock-api.com/v1/matches/{MATCH_ID}/metadata"]
    assert cache.get(MATCH_ID) == metadata


def test_cached_game_makes_no_call(tmp_appdata, metadata):
    cache = MatchCache("deadlock")
    cache.put(MATCH_ID, metadata)
    fake = FakeGetJson(default=ServiceUnavailable())

    assert fetch_match_items(MATCH_ID, ACCOUNT_ID, cache, fake) == PLAYER_ITEMS
    assert fake.urls == []


def test_reply_without_the_player_raises_and_is_not_saved(tmp_appdata, metadata):
    cache = MatchCache("deadlock")

    with pytest.raises(ApiError):
        fetch_match_items(MATCH_ID, 1, cache, FakeGetJson(default=metadata))
    with pytest.raises(ApiError):
        fetch_match_items(MATCH_ID, ACCOUNT_ID, cache, FakeGetJson(default={"oops": True}))
    assert cache.get(MATCH_ID) is None


def test_one_failing_game_gives_none_while_others_load(tmp_appdata, history, metadata):
    cache = MatchCache("deadlock")
    failing = history[2]["match_id"]
    fake = FakeGetJson(
        routes={f"/{failing}/metadata": ServiceUnavailable()},
        default=metadata,
    )

    result = load_items(history, ACCOUNT_ID, cache, get_json=fake, workers=3)

    assert set(result) == {m["match_id"] for m in history}
    assert result[failing] is None
    assert all(result[m["match_id"]] == PLAYER_ITEMS for m in history if m["match_id"] != failing)
    assert len(fake.urls) == len(history)


def test_load_items_with_no_games_returns_empty(tmp_appdata):
    assert load_items([], ACCOUNT_ID, MatchCache("deadlock"), get_json=FakeGetJson()) == {}


def test_to_frame_fills_items_and_items_loaded(history, heroes):
    by_match = {history[0]["match_id"]: [1998374645, 7409189], history[1]["match_id"]: None}

    frame = to_frame(history, heroes, by_match)

    assert frame.iloc[0]["items"] == [1998374645, 7409189]
    assert bool(frame.iloc[0]["items_loaded"]) is True
    assert frame.iloc[1]["items"] == [] and not frame.iloc[1]["items_loaded"]
    assert frame.iloc[2]["items"] == [] and not frame.iloc[2]["items_loaded"]


def test_to_frame_without_item_data_marks_nothing_loaded(history, heroes):
    frame = to_frame(history, heroes)

    assert not frame["items_loaded"].any()
    assert all(items == [] for items in frame["items"])
