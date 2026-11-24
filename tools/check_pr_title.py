"""Fail if a pull request title does not follow Conventional Commits.

The title becomes the squash commit on ``main``. It is read from the
environment variable ``PR_TITLE`` to avoid shell injection in CI.
"""

from __future__ import annotations

import os
import re
import sys

TYPES = ("feat", "fix", "docs", "test", "refactor", "chore", "ci", "build", "perf", "revert")
TITLE = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([a-z0-9-]+\))?!?: \S.*$")


def is_valid(title: str) -> bool:
    return bool(TITLE.match(title))


def main() -> int:
    title = os.environ.get("PR_TITLE", "")
    if is_valid(title):
        print("Pull request title follows Conventional Commits.")
        return 0
    print(f"Pull request title must start with one of: {', '.join(TYPES)} (e.g. 'feat: ...').")
    return 1


if __name__ == "__main__":
    sys.exit(main())
