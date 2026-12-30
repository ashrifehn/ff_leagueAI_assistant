"""Where private settings and data live. Nothing in here is ever committed."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

RAW_DIR = Path("data/private/raw")
DATABASE = Path("data/private/league.db")


@dataclass(frozen=True)
class EspnSettings:
    league_id: str
    # repr=False keeps the cookies out of logs and error messages.
    espn_s2: str = field(repr=False)
    swid: str = field(repr=False)


def espn_settings() -> EspnSettings:
    """Read the ESPN league ID and cookies from .env."""
    load_dotenv(".env")
    names = ("ESPN_LEAGUE_ID", "ESPN_S2", "ESPN_SWID")
    values = {name: os.environ.get(name, "").strip() for name in names}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise SystemExit(f"Fill in {', '.join(missing)} in your .env file first.")
    return EspnSettings(
        league_id=values["ESPN_LEAGUE_ID"],
        espn_s2=values["ESPN_S2"],
        swid=values["ESPN_SWID"],
    )
