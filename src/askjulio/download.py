"""Download a league's seasons from ESPN as raw JSON files."""

import json
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

import requests

from askjulio.config import EspnSettings

BASE_URL = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons"
ACCOUNT_URL = "https://fan.api.espn.com/apis/v2/fans"
LEAGUE_VIEWS = ["mSettings", "mStatus", "mTeam", "mStandings", "mMatchupScore", "mDraftDetail"]
WEEK_VIEWS = ["mMatchup", "mMatchupScore"]
# ESPN serves older seasons from a different address in a different format.
FIRST_SEASON = 2018
PAUSE_SECONDS = 1.0
# ESPN corrects scores for a few days, so the newest weeks are downloaded again.
WEEKS_TO_REFRESH = 2


class EspnError(Exception):
    """ESPN did not return usable data."""


class EspnClient:
    def __init__(self, settings: EspnSettings, pause: float = PAUSE_SECONDS):
        self._league_id = settings.league_id
        self._pause = pause
        self._session = requests.Session()
        self._session.cookies.update({"espn_s2": settings.espn_s2, "SWID": settings.swid})

    def league(self, season: int) -> dict:
        return self._get(season, {"view": LEAGUE_VIEWS})

    def week(self, season: int, week: int) -> dict:
        return self._get(season, {"view": WEEK_VIEWS, "scoringPeriodId": week})

    def _get(self, season: int, params: dict) -> dict:
        url = f"{BASE_URL}/{season}/segments/0/leagues/{self._league_id}"
        response = self._session.get(url, params=params, timeout=30)
        if response.status_code in (401, 403):
            raise EspnError(
                "ESPN refused access. Run `askjulio login` again, or update .env if you use it."
            )
        if response.status_code == 404:
            raise EspnError(f"ESPN has no {season} season for this league ID.")
        if not response.ok:
            raise EspnError(f"ESPN returned status {response.status_code} for {season}.")
        try:
            data = response.json()
        except ValueError:
            raise EspnError(f"ESPN did not return JSON for {season}.") from None
        time.sleep(self._pause)
        return data


@dataclass(frozen=True)
class League:
    league_id: str
    name: str
    season: int


def account_leagues(swid: str) -> list[League]:
    """Football leagues of this account, newest season first, one row per league."""
    response = requests.get(
        f"{ACCOUNT_URL}/{quote(swid, safe='')}", params={"featureFlags": "fantasy"}, timeout=30
    )
    if not response.ok:
        raise EspnError(f"ESPN returned status {response.status_code} for your league list.")
    try:
        return parse_leagues(response.json())
    except ValueError:
        raise EspnError("ESPN did not return a readable league list.") from None


def parse_leagues(account: dict) -> list[League]:
    newest: dict[str, League] = {}
    for preference in account.get("preferences", []):
        entry = (preference.get("metaData") or {}).get("entry") or {}
        if str(entry.get("abbrev", "")).upper() != "FFL":
            continue
        season = int(entry.get("seasonId") or 0)
        for group in entry.get("groups", []):
            league_id = str(group["groupId"])
            if league_id not in newest or season > newest[league_id].season:
                newest[league_id] = League(league_id, group.get("groupName") or "", season)
    return sorted(newest.values(), key=lambda league: -league.season)


def league_seasons(league: dict) -> list[int]:
    """Every season of this league that can be downloaded, from its newest one."""
    seasons = {*league["status"].get("previousSeasons", []), league["seasonId"]}
    return sorted(season for season in seasons if season >= FIRST_SEASON)


def weeks_played(league: dict) -> int:
    """The last week that has started, up to the end of the fantasy season."""
    status = league["status"]
    latest = status.get("latestScoringPeriod") or 0
    return min(latest, status["finalScoringPeriod"])


def download_season(client: EspnClient, season: int, raw_dir: Path) -> int:
    """Save one season and return how many weeks it covers."""
    folder = raw_dir / str(season)
    league = client.league(season)
    save(folder / "league.json", league)

    last_week = weeks_played(league)
    season_over = league["status"].get("latestScoringPeriod", 0) > last_week
    for week in range(1, last_week + 1):
        path = folder / f"week_{week:02d}.json"
        recent = not season_over and week > last_week - WEEKS_TO_REFRESH
        if path.exists() and not recent:
            continue
        save(path, client.week(season, week))
    return last_week


def save(path: Path, data: dict) -> None:
    """Write through a temporary file so a stopped download leaves no half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data))
    temporary.replace(path)
