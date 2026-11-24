"""Fail if commits carry tool attribution or non-anonymous e-mail addresses.

Checks every commit in a git revision range:

- the commit message must not contain attribution trailers or footers
  (e.g. ``Co-authored-by:``, ``Generated with``, session links);
- author and committer e-mail addresses must be GitHub noreply addresses.

Output contains commit hashes and rule names only, never message content (P8).

Usage: ``python tools/check_commit_hygiene.py <revision-range>``
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass

FORBIDDEN_MESSAGE_PATTERNS: dict[str, re.Pattern[str]] = {
    "co-author trailer": re.compile(r"^\s*co-authored-by:", re.IGNORECASE | re.MULTILINE),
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


def violations(commit: Commit) -> list[str]:
    """Return the names of all rules the commit violates."""
    found = [
        name
        for name, pattern in FORBIDDEN_MESSAGE_PATTERNS.items()
        if pattern.search(commit.message)
    ]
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


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: check_commit_hygiene.py <revision-range>", file=sys.stderr)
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
