"""Build the SQLite database from raw ESPN files."""

import json
import sqlite3
from importlib.resources import files
from pathlib import Path

from askjulio.download import weeks_played

POSITIONS = {1: "QB", 2: "RB", 3: "WR", 4: "TE", 5: "K", 16: "D/ST"}
SLOTS = {
    0: "QB", 1: "TQB", 2: "RB", 3: "RB/WR", 4: "WR", 5: "WR/TE", 6: "TE", 7: "OP",
    16: "D/ST", 17: "K", 20: "Bench", 21: "IR", 23: "FLEX",
}  # fmt: skip
NOT_STARTED = {20, 21}
ACTUAL, PROJECTED = 0, 1


def build_database(raw_dir: Path, database: Path) -> list[int]:
    """Rebuild the database from every season in raw_dir and return the seasons."""
    seasons = {int(p.parent.name): p for p in raw_dir.glob("[0-9]*/league.json")}
    if not seasons:
        raise SystemExit(f"No seasons found in {raw_dir}.")

    database.parent.mkdir(parents=True, exist_ok=True)
    temporary = database.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    connection = sqlite3.connect(temporary)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(files("askjulio").joinpath("schema.sql").read_text())
        with connection:
            for season, path in sorted(seasons.items()):
                load_season(connection, season, path.parent)
    finally:
        connection.close()
    temporary.replace(database)
    return sorted(seasons)


def load_season(connection: sqlite3.Connection, season: int, folder: Path) -> None:
    league = json.loads((folder / "league.json").read_text())
    weeks = sorted(folder.glob("week_*.json"))
    settings = league["settings"]
    connection.execute(
        "INSERT INTO seasons VALUES (?, ?, ?, ?, ?, ?)",
        (
            season,
            settings.get("name"),
            len(league["teams"]),
            settings["scheduleSettings"]["matchupPeriodCount"],
            weeks_played(league),
            len(weeks),
        ),
    )
    load_members(connection, league)
    load_teams(connection, season, league)
    load_matchups(connection, season, league)
    load_draft(connection, season, league)
    for path in weeks:
        load_lineups(connection, season, int(path.stem[-2:]), json.loads(path.read_text()))


def load_members(connection, league: dict) -> None:
    # Seasons load oldest first, so the newest name for each person wins.
    connection.executemany(
        "INSERT INTO members VALUES (?, ?, ?, ?) ON CONFLICT (member_id) DO UPDATE SET"
        " first_name = excluded.first_name, last_name = excluded.last_name,"
        " display_name = excluded.display_name",
        [
            (m["id"], tidy(m.get("firstName")), tidy(m.get("lastName")), m.get("displayName"))
            for m in league["members"]
        ],
    )


def tidy(name: str | None) -> str:
    """Remove stray spaces, which would stop a name from matching."""
    return " ".join((name or "").split())


def load_teams(connection, season: int, league: dict) -> None:
    for team in league["teams"]:
        record = team["record"]["overall"]
        owner = team.get("primaryOwner") or next(iter(team.get("owners", [])), None)
        connection.execute(
            "INSERT INTO teams VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                season, team["id"], team["name"], owner,
                record["wins"], record["losses"], record["ties"],
                record["pointsFor"], record["pointsAgainst"],
                team.get("playoffSeed") or None,
                team.get("rankCalculatedFinal") or None,
            ),
        )  # fmt: skip


def load_matchups(connection, season: int, league: dict) -> None:
    periods = league["settings"]["scheduleSettings"].get("matchupPeriods", {})
    for matchup in league["schedule"]:
        home, away = matchup["home"], matchup.get("away") or {}
        connection.execute(
            "INSERT INTO matchups VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                season, matchup["id"], matchup["matchupPeriodId"],
                len(periods.get(str(matchup["matchupPeriodId"]), [None])),
                matchup.get("playoffTierType", "NONE"),
                home["teamId"], away.get("teamId"),
                home.get("totalPoints", 0), away.get("totalPoints"),
                matchup.get("winner", "UNDECIDED"),
            ),
        )  # fmt: skip


def load_draft(connection, season: int, league: dict) -> None:
    for pick in league.get("draftDetail", {}).get("picks", []):
        connection.execute(
            "INSERT INTO draft_picks VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                season, pick["overallPickNumber"], pick["roundId"], pick["teamId"],
                pick["playerId"], pick.get("bidAmount"), bool(pick.get("keeper")),
            ),
        )  # fmt: skip


def load_lineups(connection, season: int, week: int, data: dict) -> None:
    for team in data["teams"]:
        for entry in team.get("roster", {}).get("entries", []):
            player = entry["playerPoolEntry"]["player"]
            position = POSITIONS.get(player["defaultPositionId"], "Other")
            connection.execute(
                "INSERT INTO players VALUES (?, ?, ?) ON CONFLICT (player_id) DO UPDATE"
                " SET name = excluded.name, position = excluded.position",
                (player["id"], player["fullName"], position),
            )
            slot = entry["lineupSlotId"]
            connection.execute(
                "INSERT INTO lineups VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    season, week, team["id"], player["id"],
                    SLOTS.get(slot, f"Slot {slot}"), slot not in NOT_STARTED,
                    week_points(player, season, week, PROJECTED),
                    week_points(player, season, week, ACTUAL),
                ),
            )  # fmt: skip


def week_points(player: dict, season: int, week: int, source: int) -> float | None:
    for stat in player.get("stats", []):
        if (
            stat["scoringPeriodId"] == week
            and stat["statSourceId"] == source
            and stat.get("statSplitTypeId", 1) == 1  # one week, not a season total
            and stat.get("seasonId", season) == season
        ):
            return stat.get("appliedTotal")
    return None


def check_database(database: Path) -> list[str]:
    """Compare the loaded rows with ESPN's own totals and describe any difference."""
    connection = sqlite3.connect(database)
    try:
        standings = connection.execute(STANDINGS_CHECK).fetchall()
        lineups = connection.execute(LINEUP_CHECK).fetchall()
    finally:
        connection.close()
    return [
        f"{season} team {team}: matchups give {wins} wins and {points:.2f} points,"
        f" ESPN's standings say {espn_wins} and {espn_points:.2f}"
        for season, team, wins, points, espn_wins, espn_points in standings
    ] + [
        f"{season} week {week} team {team}: starters add up to {starters:.2f},"
        f" the matchup says {matchup:.2f}"
        for season, week, team, starters, matchup in lineups
    ]


SIDES = """
WITH sides AS (
    SELECT season, matchup_period, tier, home_team_id AS team_id,
           home_points AS points, winner = 'HOME' AS won, winner
    FROM matchups WHERE away_team_id IS NOT NULL
    UNION ALL
    SELECT season, matchup_period, tier, away_team_id, away_points, winner = 'AWAY', winner
    FROM matchups WHERE away_team_id IS NOT NULL
)
"""

STANDINGS_CHECK = SIDES + """
SELECT t.season, t.team_id, SUM(s.won), SUM(s.points), t.wins, t.points_for
FROM teams t JOIN sides s USING (season, team_id)
WHERE s.tier = 'NONE' AND s.winner != 'UNDECIDED'
GROUP BY t.season, t.team_id
HAVING SUM(s.won) != t.wins OR ABS(SUM(s.points) - t.points_for) > 0.1
"""

# In the regular season one matchup period is one NFL week.
LINEUP_CHECK = SIDES + """
SELECT l.season, l.week, l.team_id, SUM(COALESCE(l.points, 0)), s.points
FROM lineups l JOIN sides s
  ON s.season = l.season AND s.matchup_period = l.week AND s.team_id = l.team_id
WHERE l.started AND s.tier = 'NONE' AND s.winner != 'UNDECIDED'
GROUP BY l.season, l.week, l.team_id
HAVING ABS(SUM(COALESCE(l.points, 0)) - s.points) > 0.1
"""
