"""Tests for each game's lobby: who played, what is saved, and what is missing (FR9.2 to FR9.5).

The replies are small and made up; the field names are the services' own.
"""

import copy

import pytest

from sabre_tracker.cache import MatchCache
from sabre_tracker.games import deadlock, dota, league
from sabre_tracker.http import ApiError, ServiceError, ServiceUnavailable
from sabre_tracker.settings import RIOT_KEY_NAME, MissingApiKey

ME = 100200301
MY_PUUID = "fake-puuid-player-0001"


class FakeGetJson:
    """Stands in for ``http.get_json``: answers by the end of the URL and records each URL."""

    def __init__(self, routes=None):
        self.routes = routes or {}
        self.urls = []

    def __call__(self, url, **kwargs):
        self.urls.append(url)
        answer = next(
            (body for suffix, body in self.routes.items() if url.endswith(suffix)),
            ServiceUnavailable(),
        )
        if isinstance(answer, Exception):
            raise answer
        return answer


# -------------------------------
# Deadlock
# -------------------------------
def deadlock_player(account_id, team, hero_id, souls):
    return {
        "account_id": account_id,
        "team": team,
        "hero_id": hero_id,
        "kills": 6,
        "deaths": 3,
        "assists": 9,
        "net_worth": souls,
        "items": [],
        "stats": [  # not in time order, on purpose
            {"time_stamp_s": 1200, "net_worth": souls, "player_damage": 24_000},
            {"time_stamp_s": 600, "net_worth": souls // 2, "player_damage": 9_000},
        ],
    }


@pytest.fixture
def deadlock_match():
    players = [deadlock_player(ME, 1, 1, 30_000), deadlock_player(100200302, 0, 2, 20_000)]
    return {"match_info": {"match_id": 501, "winning_team": 1, "players": players}}


DEADLOCK_HEROES = {1: deadlock.DeadlockHero(1, "Infernus", "https://pictures.example/1.png")}


def test_deadlock_lobby_comes_from_the_saved_match(tmp_appdata, deadlock_match):
    MatchCache("deadlock").put(501, deadlock_match)
    fake = FakeGetJson()

    lobby = deadlock.fetch_lobby(501, ME, DEADLOCK_HEROES, get_json=fake)

    assert fake.urls == []
    you = lobby.you
    assert (you.character, you.damage, you.wealth) == ("Infernus", 24_000, 30_000)
    assert (you.place, you.icon_url) == (1, "https://pictures.example/1.png")
    assert lobby.players[1].character == "Hero 2"  # not in the hero list
    assert lobby.teams == {1: ("Team 2", True), 0: ("Team 1", False)}
    assert lobby.lead == ((0, 0), (600, 5_000), (1200, 10_000))
    assert "no player names or ranked medals" in lobby.notes[0]


def test_deadlock_match_that_was_not_saved_is_fetched_once(tmp_appdata, deadlock_match):
    fake = FakeGetJson({"/501/metadata": deadlock_match})

    first = deadlock.fetch_lobby(501, ME, {}, get_json=fake)

    assert deadlock.fetch_lobby(501, ME, {}, get_json=fake) == first
    assert fake.urls == [f"{deadlock.API_BASE}/v1/matches/501/metadata"]


def test_deadlock_match_without_the_new_fields_shows_what_it_has(tmp_appdata, load_fixture):
    metadata = load_fixture("deadlock_match_metadata.json")  # only heroes, teams and items
    MatchCache("deadlock").put(501, metadata)

    lobby = deadlock.fetch_lobby(501, 399289886, {}, get_json=FakeGetJson())

    assert len(lobby.players) == 2
    assert (lobby.you.damage, lobby.you.score, lobby.lead) == (None, None, ())
    assert lobby.teams[1] == ("Team 2", None)  # nobody says who won
    assert "no souls over time" in lobby.lead_missing


@pytest.mark.parametrize("reply", [None, [], {"match_info": {}}, {"match_info": {"players": [7]}}])
def test_deadlock_reply_without_players_is_an_error_and_not_saved(tmp_appdata, reply):
    with pytest.raises(ApiError):
        deadlock.fetch_lobby(501, ME, {}, get_json=FakeGetJson({"/metadata": reply}))
    assert MatchCache("deadlock").get(501) is None


# -------------------------------
# Dota 2
# -------------------------------
@pytest.fixture
def dota_match():
    # One player a side, so nobody has assists.
    numbers = {"kills": 8, "deaths": 4, "assists": 0, "hero_damage": 21_000, "net_worth": 19_000}
    me = {"account_id": ME, "personaname": "Quiet\nFox", "hero_id": 1, "player_slot": 129}
    private = {"hero_id": 2, "player_slot": 0}  # no account ID, name or medal
    return {
        "radiant_win": False,
        "radiant_gold_adv": [0, 300, -1_200],
        "players": [{**me, **numbers, "rank_tier": 53}, {**private, **numbers, "kills": 2}],
        "chat": ["not needed"],
    }


DOTA_HEROES = {1: dota.DotaHero(1, "Anti-Mage", None), 2: dota.DotaHero(2, "Axe", None)}


def test_dota_lobby_is_asked_for_once_and_only_the_used_fields_are_saved(tmp_appdata, dota_match):
    fake = FakeGetJson({"/matches/601": dota_match})

    lobby = dota.fetch_lobby(601, ME, DOTA_HEROES, get_json=fake)

    assert (lobby.you.name, lobby.you.character) == ("Quiet Fox", "Anti-Mage")
    assert (lobby.you.medal, lobby.you.wealth) == ("Legend 3", 19_000)
    assert lobby.teams == {1: ("Dire", True), 0: ("Radiant", False)}
    assert lobby.lead == ((0, 0), (60, -300), (120, 1_200))  # seen from Dire, my team
    assert dota.fetch_lobby(601, ME, DOTA_HEROES, get_json=fake) == lobby
    assert fake.urls == [f"{dota.API_BASE}/matches/601"]
    assert "chat" not in MatchCache("dota", "lobbies").get(601)


def test_dota_private_profile_still_counts_but_has_no_name(tmp_appdata, dota_match):
    lobby = dota.parse_lobby(dota_match, ME, DOTA_HEROES)

    private = next(p for p in lobby.players if not p.is_you)
    assert (private.name, private.medal, private.character) == ("", "", "Axe")
    assert private.place == 2
    assert lobby.notes == ("1 of 2 players keep their name private.",)


def test_dota_match_not_read_in_full_has_no_lead_and_says_so(dota_match):
    lobby = dota.parse_lobby({**dota_match, "radiant_gold_adv": None}, ME, {})

    assert lobby.lead == ()
    assert "no gold over time" in lobby.lead_missing


def test_dota_service_down_is_raised_and_nothing_is_saved(tmp_appdata):
    with pytest.raises(ServiceUnavailable):
        dota.fetch_lobby(601, ME, {}, get_json=FakeGetJson())
    with pytest.raises(ApiError):
        dota.fetch_lobby(601, ME, {}, get_json=FakeGetJson({"/601": {"error": "Not Found"}}))
    assert MatchCache("dota", "lobbies").get(601) is None


@pytest.mark.parametrize(
    ("tier", "medal"),
    [(11, "Herald 1"), (75, "Divine 5"), (80, "Immortal"), (None, ""), (0, ""), ("x", "")],
)
def test_medal_names(tier, medal):
    assert dota.medal_name(tier) == medal


# -------------------------------
# League of Legends
# -------------------------------
MATCH_ID = "NA1_9000000003"
TIMELINE = {
    "info": {
        "frames": [
            {
                "timestamp": 0,
                "participantFrames": {"1": {"totalGold": 500}, "2": {"totalGold": 500}},
            },
            {
                "timestamp": 60_021,
                "participantFrames": {"1": {"totalGold": 700}, "2": {"totalGold": 950}},
            },
        ]
    }
}


@pytest.fixture
def riot_key(monkeypatch):
    monkeypatch.setattr(league.settings, "load_api_key", lambda name: "test-key-not-real")


def test_league_lobby_reads_the_saved_match_and_asks_for_the_timeline_once(
    tmp_appdata, load_fixture, riot_key
):
    MatchCache("league").put(MATCH_ID, load_fixture("league_match_ranked.json"))
    fake = FakeGetJson({f"{MATCH_ID}/timeline": TIMELINE})

    lobby = league.fetch_lobby(MATCH_ID, MY_PUUID, {222: "Jinx"}, get_json=fake)

    assert (lobby.you.name, lobby.you.character) == ("Test Player", "Jinx")
    assert (lobby.you.damage, lobby.you.wealth, lobby.you.place) == (28_754, 15_210, 1)
    assert lobby.teams == {100: ("Blue team", True), 200: ("Red team", False)}
    assert lobby.lead == ((0, 0), (60, 250))
    assert "no ranked medals" in lobby.notes[0]
    assert league.fetch_lobby(MATCH_ID, MY_PUUID, {222: "Jinx"}, get_json=fake) == lobby
    assert len(fake.urls) == 1


@pytest.mark.parametrize("answer", [ServiceUnavailable(), ServiceError(404), {"info": {}}])
def test_league_without_a_timeline_still_shows_the_rest(
    tmp_appdata, load_fixture, riot_key, answer
):
    MatchCache("league").put(MATCH_ID, load_fixture("league_match_ranked.json"))

    lobby = league.fetch_lobby(MATCH_ID, MY_PUUID, {}, get_json=FakeGetJson({"/timeline": answer}))

    assert len(lobby.players) == 2
    assert lobby.lead == ()
    assert "could not be loaded" in lobby.lead_missing
    assert MatchCache("league", "timelines").get(MATCH_ID) is None


def test_league_without_a_key_shows_a_saved_game_but_cannot_fetch_one(
    tmp_appdata, load_fixture, monkeypatch
):
    monkeypatch.setattr(league.settings, "load_api_key", lambda name: None)
    MatchCache("league").put(MATCH_ID, load_fixture("league_match_ranked.json"))
    fake = FakeGetJson()

    lobby = league.fetch_lobby(MATCH_ID, MY_PUUID, {}, get_json=fake)

    assert len(lobby.players) == 2
    assert RIOT_KEY_NAME in lobby.lead_missing
    with pytest.raises(MissingApiKey):
        league.fetch_lobby("NA1_1", MY_PUUID, {}, get_json=fake)
    assert fake.urls == []


def test_league_arena_uses_its_small_teams_and_asks_for_no_timeline(tmp_appdata, load_fixture):
    match = copy.deepcopy(load_fixture("league_match_arena.json"))
    for group in (1, 5):
        other = {**match["info"]["participants"][1], "playerSubteamId": group, "win": False}
        match["info"]["participants"].append(other)
    MatchCache("league").put("NA1_9000000002", match)
    fake = FakeGetJson()

    lobby = league.fetch_lobby("NA1_9000000002", MY_PUUID, {}, get_json=fake)

    assert list(lobby.teams) == [3, 1, 5]  # my team first
    assert lobby.teams[3] == ("Team 3", True)
    assert "exactly two teams" in lobby.lead_missing
    assert lobby.you.wealth is None  # the sample has no gold: left out, not zero
    assert fake.urls == []
