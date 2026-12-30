"""Where private settings and data live. Nothing in here is ever committed."""

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

import keyring
from dotenv import load_dotenv
from keyring.errors import KeyringError, PasswordDeleteError

RAW_DIR = Path("data/private/raw")
DATABASE = Path("data/private/league.db")
KEYCHAIN_ENTRY = ("askjulio", "espn")


@dataclass(frozen=True)
class EspnSettings:
    league_id: str
    # repr=False keeps the cookies out of logs and error messages.
    espn_s2: str = field(repr=False)
    swid: str = field(repr=False)


def espn_settings() -> EspnSettings:
    """Use a filled-in .env if there is one, else the saved ESPN sign-in."""
    load_dotenv(".env")
    names = ("ESPN_LEAGUE_ID", "ESPN_S2", "ESPN_SWID")
    values = [os.environ.get(name, "").strip() for name in names]
    if all(values):
        return EspnSettings(*values)
    try:
        saved = keyring.get_password(*KEYCHAIN_ENTRY)
    except KeyringError:
        saved = None
    if saved:
        return EspnSettings(**json.loads(saved))
    raise SystemExit("Run `askjulio login` first, or fill in every ESPN line in .env.")


def save_settings(settings: EspnSettings) -> None:
    """Save the sign-in in the system keychain (Keychain on a Mac)."""
    try:
        keyring.set_password(*KEYCHAIN_ENTRY, json.dumps(asdict(settings)))
    except KeyringError:
        raise SystemExit(
            "This computer has no keychain that Python can use. Fill in .env by hand instead."
        ) from None


def forget_settings() -> None:
    try:
        keyring.delete_password(*KEYCHAIN_ENTRY)
    except PasswordDeleteError:
        pass  # nothing was saved
