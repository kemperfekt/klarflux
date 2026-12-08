"""Copies of a dismissed posting (#249, #182).

The same job may be stored more than once: found through another source, or
under a new link. A dismissal applies to every copy, so the candidate never
judges the same job twice. A copy is a posting with the same link as a
dismissed posting, or with the same employer and the same normalised title.
A posting's own latest verdict always counts before a copy's.

Open copies are listed once (#182): :func:`groups` joins postings that are
copies of each other, directly or through a third copy.

Deterministic code, no model call (P4).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from klarflux.models import Posting, PostingVerdict, Verdict

GENDER_MARKER = re.compile(
    r"\(\s*(?:[mwfdxi]\s*/\s*){1,3}[mwfdxi]\s*\)|\(\s*all\s+genders?\s*\)",
    re.IGNORECASE,
)
LEGAL_FORMS = frozenset(
    {"gmbh", "ag", "se", "kg", "co", "kgaa", "ug", "mbh", "inc", "ltd", "llc", "plc", "bv", "sa"}
)
WORD = re.compile(r"\w+")


def normalised_title(title: str) -> str:
    """Case, punctuation and gender markers such as "(m/w/d)" removed."""
    return " ".join(WORD.findall(GENDER_MARKER.sub(" ", title).casefold()))


def normalised_employer(employer: str) -> str:
    """Case, punctuation and legal forms such as "GmbH" removed."""
    words = [w for w in WORD.findall(employer.casefold()) if w not in LEGAL_FORMS]
    return " ".join(words)


def title_key(posting: Posting) -> tuple[str, str]:
    return (normalised_employer(posting.employer), normalised_title(posting.title))


class CopyMatch(StrEnum):
    LINK = "link"
    TITLE = "title"
    """Same employer and normalised title."""


@dataclass(frozen=True)
class Dismissed:
    """Links and employer-title pairs of postings whose latest verdict is *dismiss*."""

    links: frozenset[str]
    titles: frozenset[tuple[str, str]]

    def match(self, posting: Posting) -> CopyMatch | None:
        if posting.url and posting.url in self.links:
            return CopyMatch.LINK
        key = title_key(posting)
        if all(key) and key in self.titles:
            return CopyMatch.TITLE
        return None


def dismissed(postings: Sequence[Posting], latest: Mapping[str, PostingVerdict]) -> Dismissed:
    gone = [
        p
        for p in postings
        if p.posting_key in latest and latest[p.posting_key].verdict is Verdict.DISMISS
    ]
    return copies_of(gone)


def copies_of(gone: Sequence[Posting]) -> Dismissed:
    """Links and employer-title pairs of the given postings, to find their copies."""
    return Dismissed(
        links=frozenset(p.url for p in gone if p.url),
        titles=frozenset(k for k in map(title_key, gone) if all(k)),
    )


def groups(
    postings: Sequence[Posting], preference: Callable[[Posting], tuple[object, ...]]
) -> list[tuple[Posting, int]]:
    """Each group of copies once: its preferred posting and how many other copies it has.

    The preferred posting is the one with the smallest ``preference``; groups keep
    the order of their preferred postings in ``postings``.
    """
    parent = list(range(len(postings)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first: dict[object, int] = {}
    for i, posting in enumerate(postings):
        key = title_key(posting)
        for mark in (("link", posting.url), ("title", key) if all(key) else None):
            if mark is None or not mark[1]:
                continue
            if mark in first:
                parent[root(i)] = root(first[mark])
            else:
                first[mark] = i
    members: dict[int, list[Posting]] = {}
    for i, posting in enumerate(postings):
        members.setdefault(root(i), []).append(posting)
    chosen = {id(min(group, key=preference)): len(group) - 1 for group in members.values()}
    return [(p, chosen[id(p)]) for p in postings if id(p) in chosen]
