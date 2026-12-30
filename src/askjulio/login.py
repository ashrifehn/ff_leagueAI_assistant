"""Sign in to ESPN in a real browser window and keep only the session cookies.

Chrome opens with a new, empty profile, so this never reads your everyday
browser. You type your password into ESPN's own page: this code never asks for
it. The temporary profile is deleted when the window closes.
"""

import json
import os
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from shutil import which

import websocket

SIGN_IN_PAGE = "https://www.espn.com/fantasy/football/"
WANTED = {"espn_s2", "SWID"}
CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    str(Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]


class SignInError(Exception):
    """The sign-in did not finish."""


def sign_in(timeout: float = 600, chrome_options: tuple[str, ...] = ()) -> dict[str, str]:
    """Open ESPN and return its two session cookies once the person signs in."""
    chrome = find_chrome()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        process = subprocess.Popen(
            [
                chrome,
                f"--user-data-dir={profile}",
                "--remote-debugging-port=0",  # a random port, on this computer only
                "--no-first-run",
                "--no-default-browser-check",
                *chrome_options,
                SIGN_IN_PAGE,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            address = browser_address(Path(profile), process)
            return wait_for_cookies(lambda: read_cookies(address), process, timeout)
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def find_chrome() -> str:
    for path in CHROME_PATHS:
        if os.path.exists(path):
            return path
    found = which("google-chrome") or which("chromium")
    if not found:
        raise SignInError("Install Google Chrome, or fill in .env by hand instead.")
    return found


def browser_address(profile: Path, process: subprocess.Popen, timeout: float = 30) -> str:
    """Chrome writes its random port and address into the new profile."""
    port_file = profile / "DevToolsActivePort"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and process.poll() is None:
        lines = port_file.read_text().splitlines() if port_file.exists() else []
        if len(lines) == 2:
            return f"ws://127.0.0.1:{lines[0]}{lines[1]}"
        time.sleep(0.2)
    raise SignInError("Chrome did not start.")


def read_cookies(address: str) -> list[dict]:
    connection = websocket.create_connection(address, timeout=10, suppress_origin=True)
    try:
        connection.send(json.dumps({"id": 1, "method": "Storage.getCookies"}))
        while True:
            message = json.loads(connection.recv())
            if message.get("id") == 1:
                return message["result"]["cookies"]
    finally:
        connection.close()


def wait_for_cookies(
    read: Callable[[], list[dict]], process: subprocess.Popen, timeout: float
) -> dict[str, str]:
    """Wait until both cookies exist and stay the same for two checks in a row.

    ESPN gives every visitor a SWID and may replace it during sign-in, so the
    first complete pair could be a mismatched one.
    """
    previous: dict[str, str] = {}
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SignInError("The window closed before the sign-in finished.")
        try:
            found = espn_cookies(read())
        except (OSError, websocket.WebSocketException):
            found = {}  # the window is closing: the next check says so
        if found.keys() == WANTED and found == previous:
            return found
        previous = found
        time.sleep(1)
    raise SignInError("Timed out waiting for the sign-in.")


def espn_cookies(cookies: list[dict]) -> dict[str, str]:
    """Keep ESPN's two session cookies and ignore every other one."""
    return {
        cookie["name"]: cookie["value"]
        for cookie in cookies
        if cookie["name"] in WANTED
        and cookie["domain"].lstrip(".") == "espn.com"
        and cookie["value"]
    }

