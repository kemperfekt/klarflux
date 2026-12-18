"""Fail if a Markdown file links to a repository file that does not exist.

Checks every relative link ``[text](target)`` in the Markdown files of the
repository. External links (``https:``, ``mailto:`` and the like) and links to
an anchor in the same file are skipped; anchors are not checked.

Also checks that ``docs/README.md``, the documentation map, reaches every
document under ``docs/``, directly or through a folder index (#319).

Usage: ``python tools/check_doc_links.py``
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCLUDED_DIRS = {".git", ".venv", "node_modules", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
DOCS_MAP = Path("docs/README.md")
LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s*(```|~~~)")
EXTERNAL = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def markdown_files(root: Path = ROOT) -> list[Path]:
    return sorted(
        path.relative_to(root)
        for path in root.rglob("*.md")
        if not EXCLUDED_DIRS.intersection(path.relative_to(root).parts)
    )


def link_targets(text: str) -> list[tuple[int, str]]:
    """Return (line number, target) for each relative link outside code fences."""
    targets: list[tuple[int, str]] = []
    in_fence = False
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in LINK.finditer(line):
            target = match.group(1).split("#", 1)[0]
            if target and not EXTERNAL.match(target):
                targets.append((number, target))
    return targets


def broken_links(root: Path = ROOT) -> list[str]:
    findings: list[str] = []
    for name in markdown_files(root):
        text = (root / name).read_text(encoding="utf-8")
        for number, target in link_targets(text):
            base = root if target.startswith("/") else (root / name).parent
            if not (base / target.lstrip("/")).exists():
                findings.append(f"{name}:{number}: broken link to {target}")
    return findings


def _linked_from(document: Path) -> set[Path]:
    text = document.read_text(encoding="utf-8")
    return {(document.parent / target).resolve() for _, target in link_targets(text)}


def unmapped_documents(root: Path = ROOT) -> list[str]:
    """Return documents under docs/ that the documentation map does not reach.

    A document is reached when the map links it, or when a folder index
    (``README.md``) linked from the map links it.
    """
    docs_map = root / DOCS_MAP
    if not docs_map.is_file():
        return [f"{DOCS_MAP} is missing"]
    linked = _linked_from(docs_map)
    for index in [p for p in linked if p.name == "README.md" and p.is_file()]:
        linked |= _linked_from(index)
    return [
        f"{name} is not linked from {DOCS_MAP}"
        for name in markdown_files(root)
        if name.parts[0] == "docs" and name != DOCS_MAP and (root / name).resolve() not in linked
    ]


def main() -> int:
    findings = broken_links() + unmapped_documents()
    for finding in findings:
        print(finding)
    print(f"Checked {len(markdown_files())} Markdown file(s), {len(findings)} finding(s).")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
