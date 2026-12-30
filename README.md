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
cp .env.example .env
pytest
```

## Load your league

1. Sign in to [ESPN Fantasy](https://fantasy.espn.com) in your browser. Open the
   developer tools, find the cookies for `espn.com`, and copy `espn_s2` and `SWID`
   into `.env`. Add your league ID, which is the `leagueId` number in your league's
   web address.
2. Run `askjulio download 2018 2026` with your own first and last season.
3. Run `askjulio build`.

Run both commands again to update. Finished weeks are not downloaded twice. The build
compares the result with ESPN's own standings and matchup scores and prints any
difference. ESPN has no official public API for this, so it can change without
notice; check that your use fits its terms.

## Keeping secrets and names out

`scripts/check_secrets.py` blocks API keys, ESPN cookies, ESPN member IDs and raw
season files. It runs before each commit once the hook above is on, and GitHub
Actions runs it over the full history on every push. Raw league data stays in
`data/private/`, which git ignores.
