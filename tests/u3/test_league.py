"""Tests for LeagueData: Riot calls, the match cache, rows (with the Arena fix) and loading."""

import copy

import pytest

from sabre_tracker import settings
from sabre_tracker.cache import MatchCache
from sabre_tracker.games import league
from sabre_tracker.games.league import (
    NoGamesFound,
    PlayerNotFound,
    RiotKeyRejected,
    fetch_champions,
    fetch_items,
    fetch_match,
    fetch_match_ids,
    fetch_puuid,
    load_matches,
    load_player,
    to_frame,
    to_row,
    validate_count,
)
from sabre_tracker.http import ApiError, ServiceError, ServiceUnavailable
from sabre_tracker.settings import MissingApiKey
from tests.u3.conftest import KEY, PUUID, FakeGetJson

RANKED_ID = "NA1_9000000003"
ARENA_ID = "NA1_9000000002"


@pytest.fixture
def riot_routes(load_fixture, ranked, arena):
    """Fake answers for a whole search: account, match IDs, both matches, champions."""
    return {
        "/by-riot-id/Test%20Player/NA1": load_fixture("league_account.json"),
        "/ids": load_fixture("league_match_ids.json"),
        f"/matches/{RANKED_ID}": ranked,
        f"/matches/{ARENA_ID}": arena,
        "champion-summary.json": load_fixture("league_champions.json"),
    }


@pytest.fixture
def with_key(monkeypatch):
    """Stand in for the Riot key so no ``.env`` is read."""
    monkeypatch.setattr(settings, "require_api_key", lambda name: KEY)


# -------------------------------
# Rows
# -------------------------------
def test_ranked_match_becomes_one_row(ranked, champions):
    frame = to_frame([ranked], PUUID, champions)

    assert len(frame) == 1
    row = frame.iloc[0]
    assert row["match_id"] == RANKED_ID
    assert bool(row["win"]) is True
    assert (row["kills"], row["deaths"], row["assists"]) == (11, 2, 7)
    assert row["minions"] == 231 + 12  # lane plus neutral
    assert row["total_damage_dealt"] == 28754
    assert row["items"] == [1055, 6672, 3006, 3031, 3094, 3363]  # empty slot dropped
    assert (row["champion_id"], row["champion"]) == (222, "Jinx")
    assert (row["role"], row["queue_id"]) == ("BOTTOM", 420)
    assert row["game_duration"] == 1837
    assert row["game_end"] == 1766301900  # seconds, not milliseconds
    assert list(frame.columns) == league.COLUMNS


def test_arena_match_becomes_a_row_instead_of_raising(arena, champions):
    """Regression: an Arena game (no runes, no role, team ID outside 100/200) used to crash."""
    player = arena["info"]["participants"][0]
    assert "perks" not in player and "teamPosition" not in player
    assert player["teamId"] not in (100, 200)

    row = to_row(arena, PUUID)

    assert row is not None
    assert row["queue_id"] == 1700
    assert row["role"] == ""
    assert (row["kills"], row["deaths"], row["assists"]) == (9, 4, 3)
    assert row["items"] == [3071, 3111, 6610]
    assert row["minions"] == 0
    assert to_frame([arena], PUUID, champions).iloc[0]["champion"] == "Lee Sin"


def test_missing_fields_are_left_empty(ranked):
    match = copy.deepcopy(ranked)
    player = match["info"]["participants"][1]
    for field in ("kills", "totalDamageDealtToChampions", "teamPosition"):
        del player[field]
    del player["totalMinionsKilled"], player["neutralMinionsKilled"]
    del match["info"]["gameEndTimestamp"]

    row = to_row(match, PUUID)

    assert row["kills"] is None and row["total_damage_dealt"] is None
    assert row["minions"] is None and row["game_end"] is None
    assert row["role"] == ""
    assert row["deaths"] == 2


def test_unknown_champion_falls_back_to_id(ranked):
    match = copy.deepcopy(ranked)
    match["info"]["participants"][1]["championId"] = 999

    frame = to_frame([match], PUUID, {})

    assert frame.iloc[0]["champion"] == "Champion 999"


def test_frame_is_newest_first_and_skips_matches_without_the_player(ranked, arena, champions):
    stranger = copy.deepcopy(ranked)
    stranger["info"]["participants"] = stranger["info"]["participants"][:1]
    stranger["metadata"]["participants"] = stranger["metadata"]["participants"][:1]

    frame = to_frame([arena, stranger, ranked], PUUID, champions)

    assert frame["match_id"].tolist() == [RANKED_ID, ARENA_ID]


# -------------------------------
# Riot calls
# -------------------------------
@pytest.mark.parametrize("count", [0, 101, -1, True, "10", 2.5])
def test_bad_count_is_rejected(count):
    with pytest.raises(ValueError):
        validate_count(count)


def test_good_counts_are_accepted():
    assert validate_count(1) == 1 and validate_count(100) == 100


def test_account_lookup_quotes_the_name_and_sends_the_key_in_the_header(load_fixture):
    fake = FakeGetJson(default=load_fixture("league_account.json"))

    assert fetch_puuid("Test Player", "NA1", KEY, fake) == PUUID
    url, kwargs = fake.calls[0]
    assert url.endswith("/riot/account/v1/accounts/by-riot-id/Test%20Player/NA1")
    assert url.startswith("https://americas.api.riotgames.com/")
    assert kwargs["headers"] == {"X-Riot-Token": KEY}
    assert KEY not in url


def test_account_404_raises_player_not_found():
    fake = FakeGetJson(default=ServiceError(404))

    with pytest.raises(PlayerNotFound) as excinfo:
        fetch_puuid("Nobody", "XYZ", KEY, fake)
    assert excinfo.value.message == "Couldn't find Nobody#XYZ. Check the spelling and tagline."


@pytest.mark.parametrize("status", [401, 403])
def test_rejected_key_raises_the_key_error(status):
    fake = FakeGetJson(default=ServiceError(status))

    with pytest.raises(RiotKeyRejected) as excinfo:
        fetch_puuid("Test Player", "NA1", KEY, fake)
    assert isinstance(excinfo.value, ApiError)
    assert "missing, wrong or expired" in excinfo.value.message


def test_match_ids_pass_count_and_keep_riot_order(load_fixture):
    fake = FakeGetJson(default=load_fixture("league_match_ids.json") + ["NA1_extra"])

    assert fetch_match_ids(PUUID, 2, KEY, fake) == [RANKED_ID, ARENA_ID]
    url, kwargs = fake.calls[0]
    assert url.endswith(f"/lol/match/v5/matches/by-puuid/{PUUID}/ids")
    assert kwargs["params"] == {"start": 0, "count": 2}


# -------------------------------
# Match cache
# -------------------------------
def test_cached_match_makes_no_call(tmp_appdata, ranked):
    cache = MatchCache("league")
    cache.put(RANKED_ID, ranked)
    fake = FakeGetJson(default=ServiceUnavailable())

    assert fetch_match(RANKED_ID, KEY, cache, fake) == ranked
    assert fake.urls == []


def test_fresh_match_is_fetched_once_and_saved(tmp_appdata, ranked):
    cache = MatchCache("league")
    fake = FakeGetJson(default=ranked)

    fetch_match(RANKED_ID, KEY, cache, fake)
    fetch_match(RANKED_ID, KEY, cache, fake)

    assert fake.urls == [f"https://americas.api.riotgames.com/lol/match/v5/matches/{RANKED_ID}"]
    assert cache.get(RANKED_ID) == ranked
    assert (tmp_appdata / "league" / "matches" / f"{RANKED_ID}.json").is_file()


@pytest.mark.parametrize("broken", ["{not json", '{"metadata": {}}'])
def test_broken_cache_file_is_fetched_again(tmp_appdata, ranked, broken):
    cache = MatchCache("league")
    cache.folder.mkdir(parents=True)
    (cache.folder / f"{RANKED_ID}.json").write_text(broken, encoding="utf-8")
    fake = FakeGetJson(default=ranked)

    assert fetch_match(RANKED_ID, KEY, cache, fake) == ranked
    assert len(fake.urls) == 1
    assert cache.get(RANKED_ID) == ranked


def test_unexpected_match_reply_is_not_saved(tmp_appdata):
    cache = MatchCache("league")

    with pytest.raises(ApiError):
        fetch_match(RANKED_ID, KEY, cache, FakeGetJson(default={"status": "odd"}))
    assert cache.get(RANKED_ID) is None


def test_load_matches_keeps_the_id_order(tmp_appdata, ranked, arena):
    fake = FakeGetJson(routes={f"/{RANKED_ID}": ranked, f"/{ARENA_ID}": arena})

    result = load_matches([ARENA_ID, RANKED_ID], KEY, MatchCache("league"), fake, workers=2)

    assert [m["metadata"]["matchId"] for m in result] == [ARENA_ID, RANKED_ID]


# -------------------------------
# Loading a player
# -------------------------------
def test_load_player_builds_the_table(tmp_appdata, with_key, riot_routes):
    fake = FakeGetJson(routes=riot_routes)

    frame = load_player("  Test Player ", "#NA1", 2, get_json=fake)

    assert frame["match_id"].tolist() == [RANKED_ID, ARENA_ID]
    assert frame["champion"].tolist() == ["Jinx", "Lee Sin"]
    riot_calls = [kw for url, kw in fake.calls if "riotgames.com" in url]
    assert len(riot_calls) == 4
    assert all(kw["headers"] == {"X-Riot-Token": KEY} for kw in riot_calls)


def test_load_player_shows_ids_when_champion_names_fail(tmp_appdata, with_key, riot_routes):
    riot_routes["champion-summary.json"] = ServiceUnavailable()

    frame = load_player("Test Player", "NA1", 2, get_json=FakeGetJson(routes=riot_routes))

    assert frame["champion"].tolist() == ["Champion 222", "Champion 64"]


def test_empty_match_list_raises_no_games_found(tmp_appdata, with_key, riot_routes):
    riot_routes["/ids"] = []

    with pytest.raises(NoGamesFound):
        load_player("Test Player", "NA1", 5, get_json=FakeGetJson(routes=riot_routes))


def test_missing_key_raises_before_any_call(tmp_path, monkeypatch, tmp_appdata):
    monkeypatch.setattr(settings, "_key_file_dir", lambda: tmp_path / "no-key-here")
    fake = FakeGetJson()

    with pytest.raises(MissingApiKey) as excinfo:
        load_player("Test Player", "NA1", 5, get_json=fake)
    assert fake.calls == []
    assert str(tmp_path / "no-key-here" / ".env") in excinfo.value.message


@pytest.mark.parametrize("name, tag", [("", "NA1"), ("Test Player", " # "), (None, None)])
def test_missing_riot_id_part_is_rejected_before_any_call(with_key, name, tag):
    fake = FakeGetJson()

    with pytest.raises(ValueError, match="Riot ID and tagline"):
        load_player(name, tag, 5, get_json=fake)
    assert fake.calls == []


# -------------------------------
# CommunityDragon names and icons
# -------------------------------
def test_champions_load_once_and_skip_none(load_fixture):
    fake = FakeGetJson(default=load_fixture("league_champions.json"))

    first = fetch_champions(fake)
    second = fetch_champions(fake)

    assert first is second and fake.urls == [league.CHAMPIONS_URL]
    assert first[64] == "Lee Sin" and -1 not in first


def test_items_load_once_with_lower_case_icon_urls(load_fixture):
    fake = FakeGetJson(default=load_fixture("league_items.json"))

    items = fetch_items(fake)
    fetch_items(fake)

    assert fake.urls == [league.ITEMS_URL]
    assert league.item_name(3031, items) == "Infinity Edge"
    assert league.item_icon_url(3031, items) == (
        "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/"
        "assets/items/icons2d/3031_marksman_t3_infinityedge.png"
    )
    assert league.item_name(42, items) == "Item 42"
    assert league.item_icon_url(42, items) is None


def test_failed_name_list_is_retried_next_time(load_fixture):
    with pytest.raises(ServiceUnavailable):
        fetch_items(FakeGetJson(default=ServiceUnavailable()))

    assert len(fetch_items(FakeGetJson(default=load_fixture("league_items.json")))) == 15


def test_describe_error_points_at_the_key_file(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "_key_file_dir", lambda: tmp_path)
    error = MissingApiKey(settings.RIOT_KEY_NAME, settings.key_file_path())

    message, next_step = league.describe_error(error)

    assert str(tmp_path / ".env") in message and next_step
    assert league.describe_error(ServiceUnavailable())[0].startswith("Riot's service")
    assert "Couldn't find" in league.describe_error(PlayerNotFound("A", "B"))[0]
