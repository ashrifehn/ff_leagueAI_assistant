"""Command line for AskJulio. Run `askjulio --help` for the list."""

import argparse
import re
from collections.abc import Iterable
from datetime import date
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from askjulio.assistant import ask
from askjulio.config import (
    DATABASE,
    RAW_DIR,
    EspnSettings,
    espn_settings,
    forget_settings,
    save_settings,
)
from askjulio.download import (
    EspnClient,
    EspnError,
    account_leagues,
    download_season,
    league_seasons,
)
from askjulio.load import build_database, check_database
from askjulio.login import SignInError, sign_in


def login(args: argparse.Namespace) -> None:
    print("Sign in to ESPN in the Chrome window that opens. It closes by itself.")
    try:
        cookies = sign_in()
    except SignInError as error:
        raise SystemExit(str(error)) from None
    league_id = args.league or choose_league(cookies["SWID"])
    settings = EspnSettings(league_id, cookies["espn_s2"], cookies["SWID"])
    try:
        league = newest_season(EspnClient(settings))
    except EspnError as error:
        raise SystemExit(f"Signed in, but the league did not open. {error}") from None
    save_settings(settings)
    print(f"Signed in to {league['settings'].get('name')}. Next, run: askjulio update")


def logout(args: argparse.Namespace) -> None:
    forget_settings()
    print("Removed your saved ESPN sign-in from this computer.")


def choose_league(swid: str) -> str:
    try:
        leagues = account_leagues(swid)
    except EspnError as error:
        print(error)
        leagues = []
    if len(leagues) == 1:
        return leagues[0].league_id
    for number, league in enumerate(leagues, start=1):
        print(f"{number}. {league.name or 'League ' + league.league_id} ({league.season})")
    while leagues:
        answer = input("Which league? Type its number: ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(leagues):
            return leagues[int(answer) - 1].league_id
    print("Could not find your league. Its ID is the leagueId number in its web address.")
    return input("League ID: ").strip()


def newest_season(client: EspnClient) -> dict:
    """A league is renewed some time during the year, so try last year's too."""
    this_year = date.today().year
    try:
        return client.league(this_year)
    except EspnError:
        return client.league(this_year - 1)


def update(args: argparse.Namespace) -> None:
    client = EspnClient(espn_settings())
    try:
        seasons = league_seasons(newest_season(client))
    except EspnError as error:
        raise SystemExit(str(error)) from None
    failed = download_seasons(client, seasons)
    build(args)
    if failed:
        raise SystemExit(f"Not complete: {', '.join(map(str, failed))}. Run it again.")


def download(args: argparse.Namespace) -> None:
    client = EspnClient(espn_settings())
    failed = download_seasons(client, range(args.first, args.last + 1))
    if failed:
        raise SystemExit(f"Not complete: {', '.join(map(str, failed))}. Run it again.")


def download_seasons(client: EspnClient, seasons: Iterable[int]) -> list[int]:
    """Download each season and return the ones that failed."""
    failed = []
    for season in seasons:
        try:
            weeks = download_season(client, season, RAW_DIR)
            print(f"{season}: saved {weeks} weeks")
        except EspnError as error:
            print(f"{season}: {error}")
            failed.append(season)
    return failed


def import_saved(args: argparse.Namespace) -> None:
    """Copy older <year>_season_data.json files without replacing a download."""
    for path in sorted(args.folder.glob("*_season_data.json")):
        season = re.match(r"\d{4}", path.name)
        if not season:
            continue
        target = RAW_DIR / season[0] / "league.json"
        if target.exists():
            print(f"{season[0]}: kept the season you already have")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
        print(f"{season[0]}: imported")


def build(args: argparse.Namespace) -> None:
    seasons = build_database(RAW_DIR, DATABASE)
    print(f"Built {DATABASE} with seasons {', '.join(map(str, seasons))}")
    problems = check_database(DATABASE)
    for problem in problems:
        print(f"CHECK {problem}")
    if not problems:
        print("Matches ESPN's standings and matchup scores.")


def ask_question(args: argparse.Namespace) -> None:
    load_dotenv(".env")
    client = anthropic.Anthropic()
    try:
        answer = ask(" ".join(args.question), client)
    except (TypeError, anthropic.AuthenticationError) as error:
        # The SDK raises a plain TypeError when it finds no credentials at all.
        if isinstance(error, TypeError) and "authentication" not in str(error):
            raise
        raise SystemExit("Sign in to the Claude API first. The README says how.") from None
    except anthropic.APIStatusError as error:
        raise SystemExit(f"Claude could not answer: {error.message}") from None
    except anthropic.APIConnectionError:
        raise SystemExit("Could not reach Claude. Check your internet connection.") from None
    for lookup in answer.lookups:
        print(f"Looked up {lookup}")
    print(f"\n{answer.text}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="askjulio")
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("login", help="sign in to ESPN in a browser window")
    command.add_argument("--league", help="league ID, if you already know it")
    command.set_defaults(run=login)

    command = commands.add_parser("logout", help="forget the saved ESPN sign-in")
    command.set_defaults(run=logout)

    command = commands.add_parser("update", help="download every season and build the database")
    command.set_defaults(run=update)

    command = commands.add_parser("download", help="download chosen seasons only")
    command.add_argument("first", type=int, help="first season, such as 2018")
    command.add_argument("last", type=int, help="last season, such as 2026")
    command.set_defaults(run=download)

    command = commands.add_parser("import-saved", help="use season files you already have")
    command.add_argument("folder", type=Path)
    command.set_defaults(run=import_saved)

    command = commands.add_parser("build", help="build the database")
    command.set_defaults(run=build)

    command = commands.add_parser("ask", help="ask Claude about your league")
    command.add_argument("question", nargs="+")
    command.set_defaults(run=ask_question)

    args = parser.parse_args()
    args.run(args)
