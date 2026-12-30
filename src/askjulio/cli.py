"""Command line: askjulio download, askjulio import-saved, askjulio build."""

import argparse
import re
from pathlib import Path

from askjulio.config import DATABASE, RAW_DIR, espn_settings
from askjulio.download import EspnClient, EspnError, download_season
from askjulio.load import build_database, check_database


def download(args: argparse.Namespace) -> None:
    client = EspnClient(espn_settings())
    failed = []
    for season in range(args.first, args.last + 1):
        try:
            weeks = download_season(client, season, RAW_DIR)
            print(f"{season}: saved {weeks} weeks")
        except EspnError as error:
            print(f"{season}: {error}")
            failed.append(season)
    if failed:
        raise SystemExit(f"Not complete: {', '.join(map(str, failed))}. Run it again.")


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


def main() -> None:
    parser = argparse.ArgumentParser(prog="askjulio")
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("download", help="download seasons from ESPN")
    command.add_argument("first", type=int, help="first season, such as 2018")
    command.add_argument("last", type=int, help="last season, such as 2026")
    command.set_defaults(run=download)

    command = commands.add_parser("import-saved", help="use season files you already have")
    command.add_argument("folder", type=Path)
    command.set_defaults(run=import_saved)

    command = commands.add_parser("build", help="build the database")
    command.set_defaults(run=build)

    args = parser.parse_args()
    args.run(args)
