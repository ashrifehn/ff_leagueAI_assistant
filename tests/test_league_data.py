"""Uses a small invented league, so no real names or scores are needed."""

import json
import sqlite3

import pytest

from askjulio.config import EspnSettings
from askjulio.download import EspnClient, EspnError, download_season
from askjulio.load import build_database, check_database


def make_league(latest_week=3, final_week=2):
    def team(team_id, wins, points_for, points_against, rank):
        overall = {
            "wins": wins, "losses": 2 - wins, "ties": 0,
            "pointsFor": points_for, "pointsAgainst": points_against,
        }  # fmt: skip
        return {
            "id": team_id, "name": f"Team {team_id}", "primaryOwner": f"m{team_id}",
            "playoffSeed": rank, "rankCalculatedFinal": rank, "record": {"overall": overall},
        }  # fmt: skip

    def matchup(week, home, away, winner):
        return {
            "id": week, "matchupPeriodId": week, "playoffTierType": "NONE", "winner": winner,
            "home": {"teamId": 1, "totalPoints": home},
            "away": {"teamId": 2, "totalPoints": away},
        }  # fmt: skip

    pick = {"overallPickNumber": 1, "roundId": 1, "teamId": 2, "playerId": 20, "keeper": False}
    return {
        "settings": {"name": "Test League", "scheduleSettings": {"matchupPeriodCount": 2}},
        "status": {"latestScoringPeriod": latest_week, "finalScoringPeriod": final_week},
        "members": [
            {"id": f"m{i}", "firstName": f"Person{i}", "lastName": "Test"} for i in (1, 2)
        ],
        "teams": [team(1, 2, 50.0, 30.0, 1), team(2, 0, 30.0, 50.0, 2)],
        "schedule": [matchup(1, 20.0, 10.0, "HOME"), matchup(2, 30.0, 20.0, "HOME")],
        "draftDetail": {"picks": [pick]},
    }


def make_week(week, starters):
    def entry(player_id, points, slot):
        stats = [
            {"scoringPeriodId": 0, "statSourceId": 0, "statSplitTypeId": 0, "appliedTotal": 999},
            {"scoringPeriodId": week, "statSourceId": 0, "statSplitTypeId": 1, "appliedTotal": points},
            {"scoringPeriodId": week, "statSourceId": 1, "statSplitTypeId": 1, "appliedTotal": 12.5},
        ]  # fmt: skip
        player = {
            "id": player_id, "fullName": f"Player {player_id}",
            "defaultPositionId": 2, "stats": stats,
        }  # fmt: skip
        return {"lineupSlotId": slot, "playerPoolEntry": {"player": player}}

    return {
        "teams": [
            {"id": team, "roster": {"entries": [entry(team * 10, points, 2), entry(team * 10 + 1, 40.0, 20)]}}
            for team, points in starters.items()
        ]
    }


WEEKS = {1: {1: 20.0, 2: 10.0}, 2: {1: 30.0, 2: 20.0}}


class FakeClient:
    def __init__(self, league):
        self._league = league
        self.weeks = []

    def league(self, season):
        return self._league

    def week(self, season, week):
        self.weeks.append(week)
        return make_week(week, WEEKS[week])


@pytest.fixture
def raw(tmp_path):
    download_season(FakeClient(make_league()), 2024, tmp_path / "raw")
    return tmp_path / "raw"


def rows(database, sql):
    connection = sqlite3.connect(database)
    try:
        return connection.execute(sql).fetchall()
    finally:
        connection.close()


def test_builds_every_table_and_matches_espn(raw, tmp_path):
    database = tmp_path / "league.db"
    assert build_database(raw, database) == [2024]
    assert check_database(database) == []
    assert rows(database, "SELECT * FROM seasons") == [(2024, "Test League", 2, 2, 2, 2)]
    assert rows(
        database,
        "SELECT slot, started, projected, points FROM lineups"
        " WHERE week = 1 AND team_id = 1 ORDER BY player_id",
    ) == [("RB", 1, 12.5, 20.0), ("Bench", 0, 12.5, 40.0)]
    assert rows(database, "SELECT season, team_id, player_id FROM draft_picks") == [(2024, 2, 20)]


def test_check_reports_a_wrong_score(raw, tmp_path):
    path = raw / "2024" / "week_01.json"
    path.write_text(json.dumps(make_week(1, {1: 21.0, 2: 10.0})))
    database = tmp_path / "league.db"
    build_database(raw, database)
    assert check_database(database) == [
        "2024 week 1 team 1: starters add up to 21.00, the matchup says 20.00"
    ]


def test_finished_season_is_not_downloaded_twice(raw):
    client = FakeClient(make_league())
    download_season(client, 2024, raw)
    assert client.weeks == []


def test_current_season_refreshes_recent_weeks(raw):
    client = FakeClient(make_league(latest_week=2, final_week=17))
    assert download_season(client, 2024, raw) == 2
    assert client.weeks == [1, 2]


def test_season_that_has_not_started_has_no_weeks(tmp_path):
    client = FakeClient(make_league(latest_week=0, final_week=17))
    assert download_season(client, 2025, tmp_path) == 0


@pytest.mark.parametrize("status", [401, 404, 500])
def test_errors_never_show_the_cookies(status, monkeypatch):
    settings = EspnSettings(league_id="1", espn_s2="private-a", swid="private-b")
    client = EspnClient(settings, pause=0)

    class Response:
        status_code = status
        ok = False

    monkeypatch.setattr(client._session, "get", lambda *args, **kwargs: Response())
    with pytest.raises(EspnError) as error:
        client.league(2024)
    assert "private" not in str(error.value) + repr(settings)
