"""Postings the shortlist leaves out because of a no-go (#257, ADR-0032).

Two exclusions, both deterministic (P4):

- **Must-have conflict.** The must-have check left shadow mode once its
  validation showed no kept posting with ``conflict`` and the candidate
  approved (ADR-0032, decision 4). A posting whose latest check is
  ``conflict`` is excluded.
- **Workplace from the listing.** Many sources deliver no posting text, so the
  must-have check cannot see the workplace. The listing's location often names
  the work model, such as "Leipzig (Hybrid)" or "Berlin (Vor Ort)". Such a
  location is compared with the ``presence`` no-go by the same code the
  must-have check uses. Unknown never excludes (P9): a location without a work
  model marker, or one that mentions remote work, is never a conflict.

The shortlist applies the exclusions only while the candidate's latest verdict
is not *keep*: a decision of the candidate always wins (P1).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from klarflux.models import CheckResult, MustHaveCheck, NoGo, NoGoType, Posting, SortedOutItem
from klarflux.must_have_facts import Facts, WorkMode, compare


class Exclusion(StrEnum):
    MUST_HAVE = "must_have"
    LOCATION = "location"


LOCATION_REASON = "On-site or hybrid outside the home region, according to the listing."


@dataclass(frozen=True)
class Excluded:
    """Why a posting is excluded: the kind and a short reason without personal values."""

    kind: Exclusion
    reason: str


_REMOTE = re.compile(r"(?<!\w)(remote|home\s*office|homeoffice)(?!\w)", re.IGNORECASE)
_ON_SITE = re.compile(r"(?<!\w)(vor\s+ort|on[\s-]?site|in\s+office)(?!\w)", re.IGNORECASE)
_HYBRID = re.compile(r"(?<!\w)hybrid(?!\w)", re.IGNORECASE)
_MARKER = re.compile(r"\(\s*(vor\s+ort|on[\s-]?site|onsite|in\s+office|hybrid)\s*\)", re.IGNORECASE)


def listing_work_mode(location: str | None) -> WorkMode | None:
    """The work model a listing's location names, or None if it names none."""
    if not location:
        return None
    if _REMOTE.search(location):
        return WorkMode.REMOTE
    if _HYBRID.search(location):
        return WorkMode.HYBRID
    if _ON_SITE.search(location):
        return WorkMode.ON_SITE
    return None


def listing_place(location: str) -> str | None:
    """The location without its work model marker, or None if nothing is left."""
    place = _MARKER.sub(" ", location).strip(" ,;")
    return place or None


def location_conflict(posting: Posting, no_gos: Sequence[NoGo]) -> bool:
    """Whether the listing's workplace conflicts with the ``presence`` no-go."""
    presence = [n for n in no_gos if n.type is NoGoType.PRESENCE]
    mode = listing_work_mode(posting.location)
    if not presence or mode not in (WorkMode.ON_SITE, WorkMode.HYBRID) or not posting.location:
        return False
    facts = Facts(id=0, work_mode=mode, workplace=listing_place(posting.location))
    return compare(facts, presence, posting).result is CheckResult.CONFLICT


def latest_checks(checks: Iterable[MustHaveCheck]) -> dict[str, MustHaveCheck]:
    """The latest must-have check per posting; later rows win ties."""
    latest: dict[str, MustHaveCheck] = {}
    for check in checks:
        current = latest.get(check.posting_key)
        if current is None or check.checked_on >= current.checked_on:
            latest[check.posting_key] = check
    return latest


def excluded(
    postings: Iterable[Posting],
    checks: Iterable[MustHaveCheck],
    no_gos: Sequence[NoGo],
) -> Mapping[str, Excluded]:
    """Postings with a must-have conflict or a workplace conflict, by posting key."""
    latest = latest_checks(checks)
    found: dict[str, Excluded] = {}
    for posting in postings:
        check = latest.get(posting.posting_key)
        if check is not None and check.result is CheckResult.CONFLICT:
            reason = check.reason or "Conflict with a no-go."
            found[posting.posting_key] = Excluded(Exclusion.MUST_HAVE, reason)
        elif location_conflict(posting, no_gos):
            found[posting.posting_key] = Excluded(Exclusion.LOCATION, LOCATION_REASON)
    return found


def sorted_out(entries: Iterable[tuple[Posting, Excluded]]) -> list[SortedOutItem]:
    """Rows of the tab ``sorted_out``, newest found first (#257)."""
    items = [
        SortedOutItem(
            title=posting.title,
            employer=posting.employer,
            location=posting.location,
            reason=why.reason,
            url=posting.url,
            found_on=posting.found_on,
            posting_key=posting.posting_key,
            exclusion=why.kind.value,
        )
        for posting, why in entries
    ]
    return sorted(items, key=lambda i: (-i.found_on.toordinal(), i.posting_key))
