"""The questions this league's database can answer.

Claude can call every function marked with @stat. It decides which one to use
from the name, the type hints and the docstring, so write those for a reader who
cannot see the code.
"""

from collections.abc import Callable

from askjulio.database import query

STATS: list[Callable] = []


def stat(function: Callable) -> Callable:
    """Let Claude call this function."""
    STATS.append(function)
    return function


@stat
def season_standings(season: int) -> list[dict]:
    """Regular-season record, points and final rank of every team in one season.

    Args:
        season: The year the season started, such as 2024.
    """
    return query(
        """
        SELECT TRIM(m.first_name || ' ' || m.last_name) AS manager, t.name AS team,
               t.wins, t.losses, t.ties, t.points_for, t.points_against,
               t.playoff_seed, t.final_rank
        FROM teams t JOIN members m USING (member_id)
        WHERE t.season = ?
        ORDER BY t.wins DESC, t.points_for DESC
        """,
        season,
    )


@stat
def champions() -> list[dict]:
    """The manager and team that won the league in each finished season.

    Returns the columns season, manager and team, oldest season first.
    """
    return query(
        """
        SELECT t.season, TRIM(m.first_name || ' ' || m.last_name) AS manager, t.name AS team
        FROM teams t JOIN members m USING (member_id)
        WHERE t.final_rank = 1
        ORDER BY t.season
        """
    )


# To finish a function below: replace the raise line, run its test, and put
# @stat above it once the test passes.


def highest_scores(limit: int = 10) -> list[dict]:
    """The highest scores by one team in a single week, across every season.

    Returns the columns season, matchup_period, manager, points and opponent,
    highest first. Playoff games count, but not games that cover two weeks,
    because their totals are not comparable.

    Args:
        limit: How many scores to return.
    """
    raise NotImplementedError


def head_to_head(manager: str, opponent: str) -> dict:
    """The all-time record of one manager against another, playoffs included.

    Returns wins, losses and ties from the first manager's side, plus points and
    opponent_points added up over all their games.

    Args:
        manager: Full name of the first manager.
        opponent: Full name of the other manager.
    """
    raise NotImplementedError
