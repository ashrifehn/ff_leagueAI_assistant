# AskJulio: fantasy football league assistant

Ask plain-English questions about an ESPN fantasy football league's history.

**Status:** under construction. The repository setup is in place; the database,
stats functions and assistant come next.

## Setup

Requires Python 3.11 or later.

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
git config core.hooksPath .githooks   # turns on the secret check
cp .env.example .env
pytest
```

## Keeping secrets and names out

`scripts/check_secrets.py` blocks API keys, ESPN cookies, ESPN member IDs and raw
season files. It runs before each commit once the hook above is on, and GitHub
Actions runs it over the full history on every push. Raw league data stays in
`data/private/`, which git ignores.
