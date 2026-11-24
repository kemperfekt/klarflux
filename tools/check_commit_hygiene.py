"""Fail if commits carry tool attribution or non-anonymous e-mail addresses.

Checks every commit in a git revision range:

- the commit message must not contain attribution trailers or footers
  (e.g. ``Co-authored-by:``, ``Generated with``, session links);
- author and committer e-mail addresses must be GitHub noreply addresses.

Output contains commit hashes and rule names only, never message content (P8).

Usage: ``python tools/check_commit_hygiene.py <revision-range>``
or, as commit-msg hook: ``python tools/check_commit_hygiene.py --message-file <path>``
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass

CO_AUTHOR = re.compile(r"^\s*co-authored-by:(.*)$", re.IGNORECASE | re.MULTILINE)
ALLOWED_CO_AUTHORS = ("dependabot[bot]", "github-actions[bot]")

FORBIDDEN_MESSAGE_PATTERNS: dict[str, re.Pattern[str]] = {
    "generated-with footer": re.compile(r"^\W*generated with\b", re.IGNORECASE | re.MULTILINE),
    "session link": re.compile(r"claude\.ai/code|claude-session:", re.IGNORECASE),
}

ALLOWED_EMAIL = re.compile(
    r"(^noreply@github\.com$)|(@users\.noreply\.github\.com$)", re.IGNORECASE
)

FIELD_SEPARATOR = "\x1f"
RECORD_SEPARATOR = "\x1e"


@dataclass(frozen=True)
class Commit:
    sha: str
    author_email: str
    committer_email: str
    message: str


def message_violations(message: str) -> list[str]:
    """Return the names of all message rules the text violates."""
    found = [
        name for name, pattern in FORBIDDEN_MESSAGE_PATTERNS.items() if pattern.search(message)
    ]
    for co_author in CO_AUTHOR.findall(message):
        if not co_author.strip().startswith(ALLOWED_CO_AUTHORS):
            found.append("co-author trailer")
            break
    return found


def violations(commit: Commit) -> list[str]:
    """Return the names of all rules the commit violates."""
    found = message_violations(commit.message)
    if not ALLOWED_EMAIL.search(commit.author_email):
        found.append("non-anonymous author e-mail")
    if not ALLOWED_EMAIL.search(commit.committer_email):
        found.append("non-anonymous committer e-mail")
    return found


def parse_log(output: str) -> list[Commit]:
    """Parse the output of ``git log`` with the format used in :func:`read_commits`."""
    commits = []
    for record in output.split(RECORD_SEPARATOR):
        record = record.strip("\n")
        if not record:
            continue
        sha, author_email, committer_email, message = record.split(FIELD_SEPARATOR, 3)
        commits.append(Commit(sha, author_email, committer_email, message))
    return commits


def read_commits(revision_range: str) -> list[Commit]:
    fmt = FIELD_SEPARATOR.join(["%H", "%ae", "%ce", "%B"]) + RECORD_SEPARATOR
    output = subprocess.run(
        ["git", "log", f"--format={fmt}", revision_range],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return parse_log(output)


def identity_email(variable: str) -> str:
    ident = subprocess.run(
        ["git", "var", variable], check=True, capture_output=True, text=True
    ).stdout
    return ident.split("<", 1)[1].split(">", 1)[0]


def check_message_file(path: str) -> int:
    """Check a commit message before the commit is created (commit-msg hook)."""
    with open(path, encoding="utf-8") as handle:
        message = handle.read()
    commit = Commit(
        "pending",
        identity_email("GIT_AUTHOR_IDENT"),
        identity_email("GIT_COMMITTER_IDENT"),
        message,
    )
    rules = violations(commit)
    if rules:
        print(f"Commit rejected: {', '.join(rules)}")
        return 1
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--message-file":
        return check_message_file(argv[2])
    if len(argv) != 2:
        print("usage: check_commit_hygiene.py <revision-range> | --message-file <path>")
        return 2
    commits = read_commits(argv[1])
    failed = 0
    for commit in commits:
        rules = violations(commit)
        if rules:
            failed += 1
            print(f"{commit.sha[:12]}: {', '.join(rules)}")
    print(f"Checked {len(commits)} commit(s), {failed} with violations.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
