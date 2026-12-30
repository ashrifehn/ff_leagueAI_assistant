"""Block secrets and raw league data from being committed.

Usage:
    python scripts/check_secrets.py            # every tracked file
    python scripts/check_secrets.py --staged   # what is about to be committed
    python scripts/check_secrets.py --history  # every version of every file

Findings name the file and the rule, never the secret itself.
"""

import argparse
import re
import subprocess
import sys

GUID = rb"[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}"

RULES = {
    "Hugging Face token": re.compile(rb"\bhf_[A-Za-z0-9]{20,}"),
    "Anthropic API key": re.compile(rb"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    "ESPN espn_s2 cookie": re.compile(
        rb"espn_s2[^A-Za-z0-9\n]{1,8}[A-Za-z0-9%+/=]{40,}"
        rb"|\bAE[A-Za-z0-9%]{40,}%(?:2B|2F|3D)[A-Za-z0-9%]*",
        re.IGNORECASE,
    ),
    # ESPN uses the same format for the SWID cookie and for member IDs.
    "ESPN SWID or member ID": re.compile(rb"(?:\{|%7B)" + GUID, re.IGNORECASE),
}

# Raw ESPN downloads contain league members' real names.
BLOCKED_PATHS = {
    "raw season file": re.compile(r"_season_data\.json$"),
    "private data folder": re.compile(r"(^|/)data/private/"),
    "environment file": re.compile(r"(^|/)\.env(?!\.example$)(\.|$)"),
}


def find_problems(path: str, content: bytes) -> list[str]:
    """Return the name of every rule that this file breaks."""
    problems = [name for name, rule in BLOCKED_PATHS.items() if rule.search(path)]
    problems += [name for name, rule in RULES.items() if rule.search(content)]
    return problems


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def names(raw: bytes) -> list[str]:
    return [name.decode(errors="replace") for name in raw.split(b"\0") if name]


def tracked_files():
    for path in names(git("ls-files", "-z")):
        yield path, git("show", f":{path}")


def staged_files():
    changed = git("diff", "--cached", "--name-only", "--diff-filter=d", "-z")
    for path in names(changed):
        yield path, git("show", f":{path}")


def history_files():
    seen = set()
    for commit in git("rev-list", "--all").decode().split():
        for entry in names(git("ls-tree", "-r", "-z", commit)):
            meta, path = entry.split("\t", 1)
            _, kind, blob = meta.split()
            if kind == "blob" and (blob, path) not in seen:
                seen.add((blob, path))
                yield f"{commit[:7]}:{path}", git("cat-file", "blob", blob)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true")
    group.add_argument("--history", action="store_true")
    args = parser.parse_args()

    if args.staged:
        files = staged_files()
    elif args.history:
        files = history_files()
    else:
        files = tracked_files()

    failed = False
    for path, content in files:
        for problem in find_problems(path, content):
            print(f"BLOCKED {path}: {problem}")
            failed = True
    if failed:
        print("Remove these before committing. Put secrets in .env, which git ignores.")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
