"""Known answers from the invented league in conftest.py."""

import sqlite3

import pytest

from askjulio import stats
from askjulio.database import query

pytestmark = pytest.mark.usefixtures("league")


def answer(function, *arguments):
    try:
        return function(*arguments)
    except NotImplementedError:
        pytest.skip(f"{function.__name__} is not written yet")


def test_season_standings():
    rows = stats.season_standings(2024)
    assert [(row["manager"], row["wins"], row["final_rank"]) for row in rows] == [
        ("Ana Reyes", 1, None),
        ("Ben Cole", 0, None),
    ]


def test_champions():
    # 2024 has no champion because it is not finished.
    assert answer(stats.champions) == [
        {"season": 2023, "manager": "Ben Cole", "team": "Bens Bears"}
    ]


def test_highest_scores():
    # Ana's 240 points took two weeks, so they do not count.
    assert answer(stats.highest_scores, 2) == [
        {
            "season": 2024, "matchup_period": 1, "manager": "Ana Reyes",
            "points": 140.5, "opponent": "Ben Cole",
        },
        {
            "season": 2023, "matchup_period": 4, "manager": "Ben Cole",
            "points": 130.0, "opponent": "Ana Reyes",
        },
    ]  # fmt: skip


def test_head_to_head():
    # Ana won twice and lost the 2023 playoff game, under two different team IDs.
    assert answer(stats.head_to_head, "Ana Reyes", "Ben Cole") == {
        "wins": 2, "losses": 1, "ties": 0, "points": 355.5, "opponent_points": 320.0,
    }  # fmt: skip


def test_team_games_leaves_out_byes_and_unplayed_games():
    assert query("SELECT COUNT(*) AS games FROM team_games") == [{"games": 12}]


def test_stats_cannot_change_the_database():
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        query("DELETE FROM teams")
