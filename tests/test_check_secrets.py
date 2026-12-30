"""Fakes are assembled at run time so that this file passes the check itself."""

import pytest

from scripts.check_secrets import find_problems

FAKE_GUID = "-".join(["01234567", "89AB", "CDEF", "0123", "456789ABCDEF"])
FAKE_COOKIE = "AE" + "Bx9" * 30 + "%2B" + "q7" * 10


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('token="' + "hf_" + "a1B2" * 8 + '"', "Hugging Face token"),
        ("ANTHROPIC_API_KEY=" + "sk-ant-" + "x9" * 20, "Anthropic API key"),
        ('espn_s2 = "' + FAKE_COOKIE + '"', "ESPN espn_s2 cookie"),
        ('"espn_s2=\\"' + FAKE_COOKIE + '\\"\\n"', "ESPN espn_s2 cookie"),
        ('cookie = "' + FAKE_COOKIE + '"', "ESPN espn_s2 cookie"),
        ('swid = "{' + FAKE_GUID + '}"', "ESPN SWID or member ID"),
        ("SWID=%7B" + FAKE_GUID + "%7D", "ESPN SWID or member ID"),
    ],
)
def test_blocks_secrets(text, expected):
    assert find_problems("notes.py", text.encode()) == [expected]


@pytest.mark.parametrize(
    "path",
    ["2024_season_data.json", "data/private/league.db", ".env", "app/.env.local"],
)
def test_blocks_private_files(path):
    assert find_problems(path, b"") != []


@pytest.mark.parametrize(
    ("path", "text"),
    [
        (".env.example", "ESPN_S2=\nESPN_SWID=\nANTHROPIC_API_KEY=\n"),
        ("app.py", 'espn_s2 = os.environ["ESPN_S2"]'),
        ("README.md", "Copy the espn_s2 and SWID cookies from your browser."),
    ],
)
def test_allows_safe_files(path, text):
    assert find_problems(path, text.encode()) == []
