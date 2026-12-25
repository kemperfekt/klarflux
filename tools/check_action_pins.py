"""Fail if a workflow references a third-party GitHub Action without a commit SHA.

Third-party actions must be pinned to a full 40-character commit SHA with the
version as a comment, e.g. ``actions/checkout@<sha> # v7.0.1`` (ADR-0016).
Local actions (``./...``) and Docker references are not checked.

Usage: tools/check_action_pins.py [workflow files]  (default: .github/workflows/*.yml)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# YAML also accepts the key in quotes and with spaces before the colon.
KEY = r"""(?:uses|"uses"|'uses')\s*:(?=\s|$)"""
USES = re.compile(rf"^\s*(?:-\s+)*{KEY}(?P<value>.*)$")
VALUE = re.compile(r"^\s*(?P<ref>[^\s#]+)\s*(?:#\s*(?P<comment>\S.*))?$")
INLINE = re.compile(rf"^\s*(?:-\s+)*\{{(?:.*,)?\s*{KEY}")
PINNED = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def violations(text: str) -> list[str]:
    """Return a message for every unpinned third-party action in a workflow text."""
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        if INLINE.match(line):
            found.append(f"line {number}: write uses: on a line of its own")
            continue
        uses = USES.match(line)
        if not uses:
            continue
        match = VALUE.match(uses.group("value"))
        if not match:
            found.append(f"line {number}: the action must follow uses: on the same line")
            continue
        ref = match.group("ref").strip("'\"")
        if ref.startswith(("./", "docker://")):
            continue
        if not PINNED.match(ref):
            found.append(f"line {number}: {ref} is not pinned to a full commit SHA")
        elif not match.group("comment"):
            found.append(f"line {number}: {ref} has no version comment")
    return found


def main(argv: list[str]) -> int:
    files = [Path(p) for p in argv] or sorted(Path(".github/workflows").glob("*.y*ml"))
    failed = False
    for path in files:
        for message in violations(path.read_text(encoding="utf-8")):
            print(f"{path}: {message}")
            failed = True
    if failed:
        return 1
    print(f"All third-party actions in {len(files)} workflow(s) are pinned to commit SHAs.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
