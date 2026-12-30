import sqlite3
from importlib.resources import files

import pytest

from askjulio import config

MEMBERS = [("a", "Ana", "Reyes"), ("b", "Ben", "Cole"), ("c", "Cy", "Dunn")]

# season, team_id, name, member, wins, losses, points_for, points_against, seed, final_rank
TEAMS = [
    (2023, 1, "Anas Aces", "a", 1, 1, 210.0, 215.0, 2, 2),
    (2023, 2, "Bens Bears", "b", 1, 1, 225.0, 190.0, 1, 1),
    (2023, 3, "Cys Crew", "c", 1, 1, 180.0, 210.0, 3, 3),
    # Ana and Ben swapped team IDs, which is why stats must follow the person.
    (2024, 1, "Bens Bears", "b", 0, 1, 90.0, 140.5, 2, None),
    (2024, 2, "New Aces", "a", 1, 0, 140.5, 90.0, 1, None),
]

# season, id, period, weeks, tier, home, away, home_points, away_points, winner
MATCHUPS = [
    (2023, 1, 1, 1, "NONE", 1, 2, 120.0, 100.0, "HOME"),
    (2023, 2, 2, 1, "NONE", 3, 1, 115.0, 90.0, "HOME"),
    (2023, 3, 3, 1, "NONE", 2, 3, 125.0, 70.0, "HOME"),
    (2023, 4, 4, 1, "WINNERS_BRACKET", 2, 1, 130.0, 95.0, "HOME"),
    (2023, 5, 4, 1, "WINNERS_BRACKET", 3, None, 60.0, None, "HOME"),
    # Two weeks long, so this is not the highest score in one week.
    (2023, 6, 5, 2, "WINNERS_CONSOLATION_LADDER", 1, 3, 240.0, 200.0, "HOME"),
    (2024, 1, 1, 1, "NONE", 1, 2, 90.0, 140.5, "AWAY"),
    (2024, 2, 2, 1, "NONE", 1, 2, 0.0, 0.0, "UNDECIDED"),
]


@pytest.fixture
def league(tmp_path, monkeypatch):
    """A small invented league: 2023 is finished and 2024 is in progress."""
    path = tmp_path / "league.db"
    connection = sqlite3.connect(path)
    connection.executescript(files("askjulio").joinpath("schema.sql").read_text())
    with connection:
        connection.executemany(
            "INSERT INTO seasons VALUES (?, 'Test', ?, 3, ?, 0)", [(2023, 3, 4), (2024, 2, 1)]
        )
        connection.executemany("INSERT INTO members VALUES (?, ?, ?, NULL)", MEMBERS)
        connection.executemany("INSERT INTO teams VALUES (?,?,?,?,?,?,0,?,?,?,?)", TEAMS)
        connection.executemany("INSERT INTO matchups VALUES (?,?,?,?,?,?,?,?,?,?)", MATCHUPS)
    connection.close()
    monkeypatch.setattr(config, "DATABASE", path)
