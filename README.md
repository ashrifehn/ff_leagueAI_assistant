# AskJulio: fantasy football league assistant

Ask plain-English questions about an ESPN fantasy football league's history.

**Status:** under construction. The database is in place; the stats functions
and the assistant come next.

## Setup

Requires Python 3.11 or later.

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
git config core.hooksPath .githooks   # turns on the secret check
pytest
```

## Load your league

```sh
askjulio login    # opens Chrome: sign in on ESPN's own page
askjulio update   # downloads every season since 2018 and builds the database
```

`login` opens Chrome with a temporary, empty profile. You type your password into
ESPN's page, and this code never asks for it or stores it. Once you are signed in, it
keeps two session cookies in your system keychain (Keychain on a Mac), finds your
league and deletes the temporary profile. `askjulio logout` removes the saved cookies.

If the window does not work for you, fill in the ESPN lines in `.env` by hand: the
`espn_s2` and `SWID` cookies for `espn.com` from your browser's developer tools, and
the `leagueId` number from your league's web address.

Run `askjulio update` again for new scores. Finished weeks are not downloaded twice. It
compares the result with ESPN's own standings and matchup scores and prints any
difference. ESPN has no official public API for this, so it can change without
notice; check that your use fits its terms.

## Keeping secrets and names out

`scripts/check_secrets.py` blocks API keys, ESPN cookies, ESPN member IDs and raw
season files. It runs before each commit once the hook above is on, and GitHub
Actions runs it over the full history on every push. Raw league data stays in
`data/private/`, which git ignores.
