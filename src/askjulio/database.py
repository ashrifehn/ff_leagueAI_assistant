"""Read-only access to the league database."""

import sqlite3
from contextlib import closing

from askjulio import config


def query(sql: str, *values) -> list[dict]:
    """Run one SELECT and return its rows as dictionaries.

    Put a ? in the SQL for each value and pass the values after it. Never build
    SQL out of text from a question.
    """
    if not config.DATABASE.exists():
        raise SystemExit("There is no league database yet. Run: askjulio update")
    address = f"{config.DATABASE.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(address, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(sql, values)]
