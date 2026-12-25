"""Fail if files contain terms from a personal-data denylist.

The denylist is never stored in the repository. It is read from the
environment variable ``KLARFLUX_DENYLIST`` (one term per line) or, if that is
not set, from the git-ignored file ``.denylist`` in the repository root.

Locally the check is skipped with a notice if no denylist is configured;
CI sets ``KLARFLUX_REQUIRE_DENYLIST`` so that a missing list fails the build.

Findings report file and line only, never the matched term (P8).

Every tracked file is read, whatever its name or encoding, and its name is
checked too. Files that are no text are searched byte by byte.

Usage: ``python tools/check_personal_data.py [FILE ...]``
Without arguments, all files tracked by git are checked.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ENV_VAR = "KLARFLUX_DENYLIST"
REQUIRE_VAR = "KLARFLUX_REQUIRE_DENYLIST"
LOCAL_FILE = Path(".denylist")
SKIPPED_FILES = {"uv.lock"}


def load_terms() -> list[str]:
    raw = os.environ.get(ENV_VAR)
    if raw is None and LOCAL_FILE.is_file():
        raw = LOCAL_FILE.read_text(encoding="utf-8")
    if not raw:
        return []
    return [line.strip() for line in raw.splitlines() if line.strip() and not line.startswith("#")]


def build_pattern(terms: Iterable[str]) -> re.Pattern[str]:
    alternatives = "|".join(re.escape(term) for term in sorted(terms, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)", re.IGNORECASE)


def find_matches(text: str, pattern: re.Pattern[str]) -> list[int]:
    """Return 1-based line numbers that contain a denylisted term."""
    return [number for number, line in enumerate(text.splitlines(), 1) if pattern.search(line)]


def tracked_files() -> list[str]:
    """All tracked files; ``-z`` keeps names with umlauts or spaces as they are."""
    output = subprocess.run(["git", "ls-files", "-z"], check=True, capture_output=True).stdout
    return [os.fsdecode(name) for name in output.split(b"\0") if name]


def read_text(path: Path) -> str:
    """The content as text: UTF-16 with a byte order mark, UTF-8, else one character per byte."""
    data = path.read_bytes()
    encodings = ["utf-16"] if data.startswith((b"\xff\xfe", b"\xfe\xff")) else []
    for encoding in [*encodings, "utf-8"]:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def main(argv: list[str]) -> int:
    terms = load_terms()
    if not terms:
        print(f"No denylist configured ({ENV_VAR} or {LOCAL_FILE}).")
        return 1 if os.environ.get(REQUIRE_VAR) else 0
    pattern = build_pattern(terms)
    files = argv[1:] or tracked_files()
    findings = checked = 0
    for number, name in enumerate(files, 1):
        path = Path(name)
        if path.name in SKIPPED_FILES or not path.is_file():
            continue
        checked += 1
        if find_matches(name, pattern):
            findings += 1
            print(f"File {number} of {len(files)}: denylisted term in the file name")
            continue
        for line in find_matches(read_text(path), pattern):
            findings += 1
            print(f"{name}:{line}: denylisted term")
    print(f"Checked {checked} file(s), {findings} finding(s).")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
