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
  must-have check uses. A location that mentions remote work, or names no
  concrete place ("Deutschland (Hybrid)"), is never a conflict.
- **Place without a work model (#264).** Many listings name only a place, such
  as "Fernstadt, Land" or "Fernstadt". Remote postings name remote work in the
  listing almost always, so a concrete place without any marker counts as
  presence there, with unknown office days. A location that names only a
  country or a region ("Deutschland", "Europe", "verschiedene Arbeitsorte")
  stays unknown and never excludes (P9). Nor does a place whose posting text
  the must-have check has read and found clear: the text is better evidence
  than the listing, unless the text names no work model at all (#308).

- **Level and forward deployed roles (#308).** A technical role with a
  seniority marker in the title is sorted out; a forward deployed role whose
  text has not been checked waits for its text (``klarflux.level``).

The shortlist applies the exclusions only while the candidate's latest verdict
is not *keep*: a decision of the candidate always wins (P1).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from klarflux.level import LEVEL_REASON, WAITING_REASON, forward_deployed, senior_technical
from klarflux.models import CheckResult, MustHaveCheck, NoGo, NoGoType, Posting, SortedOutItem
from klarflux.must_have import NOT_STATED
from klarflux.must_have_facts import Facts, Nearby, WorkMode, compare


class Exclusion(StrEnum):
    MUST_HAVE = "must_have"
    LEVEL = "level"
    LOCATION = "location"
    ROLE_FIT = "role_fit"
    """Role fit is *does not fit*; listed so that the sample can check it (#308)."""
    WAITING_FOR_TEXT = "waiting_for_text"
    """Not sure enough to sort out: the posting waits for its text (behaviour 5)."""


LOCATION_REASON = "On-site or hybrid outside the home region, according to the listing."
PLACE_REASON = "Workplace outside the home region; the listing names no remote work."


@dataclass(frozen=True)
class Excluded:
    """Why a posting is excluded: the kind and a short reason without personal values."""

    kind: Exclusion
    reason: str


_REMOTE = re.compile(r"(?<!\w)(remote|home\s*office|homeoffice)(?!\w)", re.IGNORECASE)
_ON_SITE = re.compile(r"(?<!\w)(vor\s+ort|on[\s-]?site|in\s+office)(?!\w)", re.IGNORECASE)
_HYBRID = re.compile(r"(?<!\w)hybrid(?!\w)", re.IGNORECASE)
_MARKER = re.compile(r"\(\s*(vor\s+ort|on[\s-]?site|onsite|in\s+office|hybrid)\s*\)", re.IGNORECASE)


# Locations that name a country, a region or several places, not a workplace.
_AREAS = frozenset(
    {
        "deutschland",
        "germany",
        "schweiz",
        "switzerland",
        "österreich",
        "austria",
        "dach",
        "d-a-ch",
        "europa",
        "europe",
        "europäische union",
        "european union",
        "eu",
        "emea",
        "weltweit",
        "worldwide",
        "global",
        "anywhere",
        "bundesweit",
        "deutschlandweit",
        "nationwide",
        "verschiedene arbeitsorte",
        "remote",
        "hybrid",
        "vor ort",
        "on-site",
        "onsite",
        "mehrere standorte",
        "various locations",
        "multiple locations",
        "baden-württemberg",
        "bayern",
        "bavaria",
        "brandenburg",
        "hessen",
        "hesse",
        "mecklenburg-vorpommern",
        "niedersachsen",
        "lower saxony",
        "nordrhein-westfalen",
        "north rhine-westphalia",
        "rheinland-pfalz",
        "rhineland-palatinate",
        "saarland",
        "sachsen",
        "saxony",
        "sachsen-anhalt",
        "saxony-anhalt",
        "schleswig-holstein",
        "thüringen",
        "thuringia",
    }
)
_PARENTHESES = re.compile(r"\([^)]*\)")
_SPACE = re.compile(r"\s+")


def _segments(location: str) -> list[str]:
    plain = _PARENTHESES.sub(" ", location)
    parts = (_SPACE.sub(" ", part).strip(" .").casefold() for part in re.split(r"[,;]", plain))
    return [part for part in parts if part]


def names_place(location: str | None) -> bool:
    """Whether a location names a concrete place, not only countries or regions.

    Text in parentheses, such as a work model marker, is ignored. City-states
    (Berlin, Hamburg, Bremen) count as places.
    """
    return any(part not in _AREAS for part in _segments(location or ""))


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


def location_conflict(
    posting: Posting,
    no_gos: Sequence[NoGo],
    *,
    text_clear: bool = False,
    nearby: Nearby | None = None,
) -> str | None:
    """Why the listing's workplace conflicts with the ``presence`` no-go, or None.

    ``text_clear`` says that the must-have check read the posting text and
    found no conflict; then a place without a work model does not exclude.
    """
    presence = [n for n in no_gos if n.type is NoGoType.PRESENCE]
    location = posting.location
    if not presence or not location:
        return None
    mode = listing_work_mode(location)
    reason = LOCATION_REASON
    if mode is None and not text_clear and names_place(location):
        mode, reason = WorkMode.HYBRID, PLACE_REASON
    if mode not in (WorkMode.ON_SITE, WorkMode.HYBRID) or not names_place(location):
        return None
    facts = Facts(id=0, work_mode=mode, workplace=listing_place(location))
    found = compare(facts, presence, posting, nearby)
    return reason if found.result is CheckResult.CONFLICT else None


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
    nearby: Nearby | None = None,
) -> Mapping[str, Excluded]:
    """Postings with a must-have, level or workplace conflict, or waiting for text, by key."""
    latest = latest_checks(checks)
    found: dict[str, Excluded] = {}
    for posting in postings:
        check = latest.get(posting.posting_key)
        if check is not None and check.result is CheckResult.CONFLICT:
            reason = check.reason or "Conflict with a no-go."
            found[posting.posting_key] = Excluded(Exclusion.MUST_HAVE, reason)
        elif senior_technical(posting.title):
            found[posting.posting_key] = Excluded(Exclusion.LEVEL, LEVEL_REASON)
        elif why := location_conflict(
            posting,
            no_gos,
            text_clear=check is not None
            and check.result is CheckResult.CLEAR
            and check.work_mode != NOT_STATED,
            nearby=nearby,
        ):
            found[posting.posting_key] = Excluded(Exclusion.LOCATION, why)
        elif forward_deployed(posting.title) and (check is None or check.model is None):
            found[posting.posting_key] = Excluded(Exclusion.WAITING_FOR_TEXT, WAITING_REASON)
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


def workplaces(postings: Iterable[Posting]) -> list[str]:
    """Places named by listings that may mean presence, newest found first, once each."""
    found: dict[str, str] = {}
    for posting in sorted(postings, key=lambda p: (-p.found_on.toordinal(), p.posting_key)):
        location = posting.location
        if not location or listing_work_mode(location) is WorkMode.REMOTE:
            continue
        if not names_place(location):
            continue
        place = listing_place(location)
        if place:
            found.setdefault(place_key(place), place)
    return list(found.values())


def place_key(place: str) -> str:
    """The cache key of a place: without parentheses, spaces collapsed, case folded."""
    plain = listing_place(place) or place
    words = " ".join(plain.replace("(", " ").replace(")", " ").split())
    return words.strip(" ,;.").casefold()
