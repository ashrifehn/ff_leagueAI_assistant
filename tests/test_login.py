import json
import os
from pathlib import Path

import keyring
import pytest
from keyring.backend import KeyringBackend

from askjulio import cli, login
from askjulio.config import EspnSettings, espn_settings, forget_settings, save_settings
from askjulio.download import EspnError, League, league_seasons, parse_leagues

COOKIES = {"espn_s2": "fake-session", "SWID": "fake-id"}


def cookie(name, value, domain=".espn.com"):
    return {"name": name, "value": value, "domain": domain}


SIGNED_IN = [cookie("espn_s2", "fake-session"), cookie("SWID", "fake-id")]


class Window:
    """Stands in for the Chrome process."""

    def __init__(self, open_=True):
        self._open = open_

    def poll(self):
        return None if self._open else 0


class MemoryKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        self.saved = {}

    def get_password(self, service, username):
        return self.saved.get((service, username))

    def set_password(self, service, username, password):
        self.saved[service, username] = password

    def delete_password(self, service, username):
        if (service, username) not in self.saved:
            raise keyring.errors.PasswordDeleteError
        del self.saved[service, username]


@pytest.fixture(autouse=True)
def private_computer(monkeypatch, tmp_path):
    """No test touches a real keychain, .env file or clock."""
    old = keyring.get_keyring()
    keyring.set_keyring(MemoryKeyring())
    monkeypatch.chdir(tmp_path)
    for name in ("ESPN_LEAGUE_ID", "ESPN_S2", "ESPN_SWID"):
        monkeypatch.delenv(name, raising=False)
    yield
    keyring.set_keyring(old)


def test_waits_for_a_stable_pair_of_cookies(monkeypatch):
    monkeypatch.setattr(login.time, "sleep", lambda seconds: None)
    visitor = [cookie("SWID", "visitor")]
    mixed = [cookie("espn_s2", "fake-session"), cookie("SWID", "visitor")]
    reads = iter([visitor, visitor, mixed, SIGNED_IN, SIGNED_IN])
    assert login.wait_for_cookies(lambda: next(reads), Window(), 10) == COOKIES


def test_closing_the_window_stops_the_wait():
    with pytest.raises(login.SignInError, match="closed"):
        login.wait_for_cookies(lambda: [], Window(open_=False), 10)


def test_ignores_every_other_cookie():
    others = [cookie("SWID", "x", ".example.com"), cookie("other", "x"), cookie("espn_s2", "")]
    assert login.espn_cookies(others) == {}


def test_sign_in_is_saved_and_forgotten():
    settings = EspnSettings("42", "fake-session", "fake-id")
    save_settings(settings)
    assert espn_settings() == settings
    forget_settings()
    forget_settings()  # a second time is harmless
    with pytest.raises(SystemExit, match="askjulio login"):
        espn_settings()


def account(*entries):
    return {"preferences": [{"metaData": {"entry": entry}} for entry in entries] + [{}]}


def entry(season, league_id, abbrev="FFL"):
    group = {"groupId": league_id, "groupName": f"League {league_id}"}
    return {"abbrev": abbrev, "seasonId": season, "groups": [group]}


def test_finds_football_leagues_once_each():
    found = parse_leagues(account(entry(2025, 7), entry(2026, 7), entry(2024, 8), entry(2026, 9, "FBA")))
    assert found == [League("7", "League 7", 2026), League("8", "League 8", 2024)]


def test_seasons_come_from_the_league_itself():
    league = {"seasonId": 2026, "status": {"previousSeasons": [2017, 2018, 2025]}}
    assert league_seasons(league) == [2018, 2025, 2026]


def test_asks_for_the_league_when_espn_does_not_list_it(monkeypatch):
    def fail(swid):
        raise EspnError("unavailable")

    monkeypatch.setattr(cli, "account_leagues", fail)
    monkeypatch.setattr("builtins.input", lambda prompt: " 42 ")
    assert cli.choose_league("fake-id") == "42"


@pytest.mark.skipif(
    not os.environ.get("ASKJULIO_TEST_CHROME"), reason="set ASKJULIO_TEST_CHROME=1 to open Chrome"
)
def test_reads_cookies_from_a_real_chrome(monkeypatch):
    """Plant fake cookies in a real Chrome window, then read them back."""
    folders = []
    read = login.read_cookies

    def plant_then_read(address):
        if not folders:
            import websocket

            connection = websocket.create_connection(address, suppress_origin=True)
            cookies = [{**c, "path": "/", "secure": True} for c in SIGNED_IN]
            request = {"id": 1, "method": "Storage.setCookies", "params": {"cookies": cookies}}
            connection.send(json.dumps(request))
            connection.recv()
            connection.close()
            folders.append(True)
        return read(address)

    profiles = []
    find_address = login.browser_address

    def remember_profile(profile, process):
        profiles.append(profile)
        return find_address(profile, process)

    monkeypatch.setattr(login, "read_cookies", plant_then_read)
    monkeypatch.setattr(login, "browser_address", remember_profile)
    monkeypatch.setattr(login, "SIGN_IN_PAGE", "about:blank")
    options = ("--headless=new", "--no-sandbox")
    assert login.sign_in(timeout=30, chrome_options=options) == COOKIES
    assert not Path(profiles[0]).exists()
